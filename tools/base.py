#!/usr/bin/env python3
"""Собирает исходник рилса (22 с, без звука) из четырёх фото в src/<id>/.

Файлы:
  src/<id>/hero.jpg  wear.jpg  style.jpg  live.jpg   — 1080x1920 (или любой 9:16)
  src/<id>/labels.json  — [[x, y, "left"|"right"], ...] точки на hero, где взят каждый цвет палитры
                          (по порядку HEX из first_comment); сторона — где стоит плашка с названием

Таймлайн (как у первых рилсов, его дальше режет tools/hook.py):
  0–8    герой, медленный зум; 4.4–6.4 появляются подписи палитры
  8–11   Wear it   11–14 Style it   14–17 Live in it   (переходы 0.4 с)
  17–22  карточка «Natural colour palette»

Использование: python3 tools/base.py <id> out.mp4
"""
import json, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_R = "/usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf"
FONT_I = "/usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf"
W, H, FPS, DUR = 1080, 1920, 30, 22.0
CREAM, INK, GREY = (246, 241, 232), (38, 33, 28), (110, 104, 98)
SEG = [("hero", 0.0, 8.0), ("wear", 8.0, 11.0), ("style", 11.0, 14.0), ("live", 14.0, 17.0)]
XF = 0.4
LABEL_T0, LABEL_DT = 4.4, 0.5


def font(path, size, weight):
    f = ImageFont.truetype(path, size)
    f.set_variation_by_axes([weight])
    return f


def hexc(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def palette(vid_id):
    e = {x["id"]: x for x in json.load(open(os.path.join(ROOT, "queue.json")))}[vid_id]
    fc = e["first_comment"]
    items = re.findall(r"^(.+?)\s+—\s+(#[0-9A-Fa-f]{6})\s*$", fc, re.M)
    m = re.search(r"🎨\s*(?:a |an |the )?(.+?) palette", fc)
    return items, (m.group(1).strip() if m else vid_id)


def fit(im):
    im = im.convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def zoom(im, k):
    """k>=1: центральный кроп с увеличением."""
    w, h = W / k, H / k
    x, y = (W - w) / 2, (H - h) / 2
    return im.transform((W, H), Image.EXTENT, (x, y, x + w, y + h), Image.BICUBIC)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def label_layer(name, hx, x, y, side):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fn, fh = font(FONT_R, 38, 650), font(FONT_R, 29, 400)
    r, ring = 33, 6
    # тень
    sh = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(sh)
    tw = max(fn.getlength(name), fh.getlength(hx)) + 48
    th = 104
    tx = x - r - 22 - tw if side == "left" else x + r + 22
    ty = y - th / 2
    d.ellipse((x - r - ring, y - r - ring + 5, x + r + ring, y + r + ring + 5), fill=110)
    d.rounded_rectangle((tx, ty + 5, tx + tw, ty + th + 5), 24, fill=110)
    shl = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    shl.putalpha(sh.filter(ImageFilter.GaussianBlur(9)))
    lay.alpha_composite(shl)
    d = ImageDraw.Draw(lay)
    d.ellipse((x - r - ring, y - r - ring, x + r + ring, y + r + ring), fill=(255, 255, 255, 255))
    d.ellipse((x - r, y - r, x + r, y + r), fill=hexc(hx) + (255,))
    d.rounded_rectangle((tx, ty, tx + tw, ty + th), 24, fill=(255, 255, 255, 245))
    d.text((tx + 24, ty + 48), name, font=fn, fill=INK + (255,), anchor="ls")
    d.text((tx + 24, ty + 86), hx.upper(), font=fh, fill=GREY + (255,), anchor="ls")
    return lay


def chip_layer(text, cols):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    f = font(FONT_I, 72, 700)
    r, gap = 22, 12
    tw = f.getlength(text)
    w = 56 + tw + 26 + len(cols) * (2 * r) + (len(cols) - 1) * gap + 44
    h, cy = 120, 1440
    x0 = (W - w) / 2
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle((x0, cy - h / 2 + 6, x0 + w, cy + h / 2 + 6), h / 2, fill=90)
    shl = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    shl.putalpha(sh.filter(ImageFilter.GaussianBlur(12)))
    lay.alpha_composite(shl)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((x0, cy - h / 2, x0 + w, cy + h / 2), h / 2, fill=CREAM + (242,))
    d.text((x0 + 56, cy + 24), text, font=f, fill=INK + (255,), anchor="ls")
    x = x0 + 56 + tw + 26 + r
    for c in cols:
        d.ellipse((x - r - 2, cy - r - 2, x + r + 2, cy + r + 2), fill=(150, 140, 130, 255))
        d.ellipse((x - r, cy - r, x + r, cy + r), fill=hexc(c) + (255,))
        x += 2 * r + gap
    return lay


def card(hero, items, name):
    c = Image.new("RGB", (W, H), CREAM)
    box = (56, 140, 1024, 910)
    bw, bh = box[2] - box[0], box[3] - box[1]
    s = max(bw / hero.width, bh / hero.height)
    im = hero.resize((round(hero.width * s), round(hero.height * s)), Image.LANCZOS)
    oy = int((im.height - bh) * 0.35)
    ox = (im.width - bw) // 2
    im = im.crop((ox, oy, ox + bw, oy + bh))
    m = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, bw - 1, bh - 1), 36, fill=255)
    c.paste(im, box[:2], m)
    d = ImageDraw.Draw(c)
    ft, fi = font(FONT_R, 70, 500), font(FONT_I, 70, 500)
    parts = [("Natural ", ft, INK), ("colour", fi, hexc(items[0][1])), (" palette", ft, INK)]
    total = sum(f.getlength(t) for t, f, _ in parts)
    x = (W - total) / 2
    for t, f, col in parts:
        d.text((x, 1020), t, font=f, fill=col, anchor="ls")
        x += f.getlength(t)
    d.text((W / 2, 1088), f"Inspired by the {name}", font=font(FONT_I, 36, 400), fill=GREY, anchor="ms")
    n = len(items)
    rows = [items[:3], items[3:]] if n > 3 else [items]
    fn, fh = font(FONT_R, 32, 650), font(FONT_R, 27, 400)
    for ri, row in enumerate(rows):
        cy = 1190 + ri * 238
        xs = [W / 2 + (i - (len(row) - 1) / 2) * 322 for i in range(len(row))]
        for (nm, hx), cx in zip(row, xs):
            d.ellipse((cx - 66, cy - 66, cx + 66, cy + 66), fill=hexc(hx))
            d.text((cx, cy + 112), nm, font=fn, fill=INK, anchor="ms")
            d.text((cx, cy + 146), hx.upper(), font=fh, fill=GREY, anchor="ms")
    d.text((W / 2, 1738), "Save it for your next project", font=font(FONT_I, 42, 600), fill=INK, anchor="ms")
    d.text((W / 2, 1790), "@dplemur", font=font(FONT_R, 28, 400), fill=GREY, anchor="ms")
    return c


def build(vid_id, out):
    d = os.path.join(ROOT, "src", vid_id)
    items, name = palette(vid_id)
    cols = [hx for _, hx in items]
    imgs = {k: fit(Image.open(os.path.join(d, f"{k}.jpg"))) for k, _, _ in SEG}
    pts = json.load(open(os.path.join(d, "labels.json")))
    labels = [label_layer(nm, hx, x, y, side) for (nm, hx), (x, y, side) in zip(items, pts)]
    chip_cols = [cols[0], cols[-1], cols[2 if len(cols) > 2 else 1]]
    chips = {k: chip_layer(t, chip_cols) for k, t in [("wear", "Wear it"), ("style", "Style it"), ("live", "Live in it")]}
    crd = card(imgs["hero"], items, name)

    def seg_frame(k, t0, t1, t):
        z = 1.0 + 0.07 * (t - t0) / (t1 - t0 + XF)
        fr = zoom(imgs[k], z).convert("RGBA")
        if k == "hero":
            for j, lay in enumerate(labels):
                a = ease((t - LABEL_T0 - j * LABEL_DT) / 0.25)
                if a > 0:
                    L = lay if a >= 1 else Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 0)), lay, a)
                    fr.alpha_composite(L)
        else:
            fr.alpha_composite(chips[k])
        return fr.convert("RGB")

    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16", "-preset", "medium",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    ends = [(k, t0, t1) for k, t0, t1 in SEG] + [("card", 17.0, DUR)]
    for i in range(int(DUR * FPS)):
        t = i / FPS
        cur = next(j for j, (_, t0, t1) in enumerate(ends) if t < t1 or j == len(ends) - 1)
        k, t0, t1 = ends[cur]
        fr = crd if k == "card" else seg_frame(k, t0, t1, t)
        if cur > 0 and t < t0 + XF:  # переход из предыдущего сегмента
            pk, p0, p1 = ends[cur - 1]
            prev = seg_frame(pk, p0, p1, t)
            fr = Image.blend(prev, fr, ease((t - t0) / XF))
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    p.wait()
    return out


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2]))

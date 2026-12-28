"""Draws PocketPhone's plugin icon procedurally (no source art).

Usage: python tools/make_icon.py [out_dir]   (default: PocketPhone/images)
Writes icon.png (512x512) and icon_64.png (64x64).
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

SS = 4            # supersampling factor
N = 512 * SS      # working size


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def vertical_gradient(size, top, bottom):
    w, h = size
    g = Image.new("RGBA", size)
    px = ImageDraw.Draw(g)
    for y in range(h):
        px.line([(0, y), (w, y)], fill=lerp(top, bottom, y / max(1, h - 1)))
    return g


def rounded_mask(size, box, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle(box, radius=radius, fill=255)
    return m


def glow(size, center, radius, color, strength):
    """Soft radial glow as its own RGBA layer."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = center
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=color + (int(255 * strength),))
    return layer.filter(ImageFilter.GaussianBlur(radius * 0.45))


def sparkle(draw, cx, cy, r, color):
    """Four-point aether sparkle."""
    pts = []
    for i in range(8):
        ang = i * math.pi / 4 - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.22
        pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
    draw.polygon(pts, fill=color)


def make(out_dir):
    size = (N, N)
    img = Image.new("RGBA", size, (0, 0, 0, 0))

    # Background tile: deep night gradient with a rim, so it reads on light and dark.
    tile_box = [int(N * 0.02), int(N * 0.02), int(N * 0.98), int(N * 0.98)]
    tile_r = int(N * 0.22)
    bg = vertical_gradient(size, (44, 30, 92, 255), (12, 14, 34, 255))
    img.paste(bg, (0, 0), rounded_mask(size, tile_box, tile_r))
    halo = glow(size, (N * 0.5, N * 0.46), N * 0.36, (140, 110, 255), 0.55)
    img = Image.alpha_composite(img, Image.composite(halo, Image.new("RGBA", size), rounded_mask(size, tile_box, tile_r)))
    ImageDraw.Draw(img).rounded_rectangle(tile_box, radius=tile_r, outline=(255, 255, 255, 40), width=int(N * 0.008))

    # Phone body, slightly tilted for life.
    phone = Image.new("RGBA", size, (0, 0, 0, 0))
    pw, ph = N * 0.42, N * 0.74
    px0, py0 = (N - pw) / 2, (N - ph) / 2
    body = [px0, py0, px0 + pw, py0 + ph]
    body_r = int(pw * 0.2)
    pd = ImageDraw.Draw(phone)
    pd.rounded_rectangle(body, radius=body_r, fill=(18, 18, 22, 255), outline=(120, 122, 140, 255), width=int(N * 0.01))

    # Screen: Dusk wallpaper gradient + glows.
    inset = pw * 0.065
    screen = [body[0] + inset, body[1] + inset, body[2] - inset, body[3] - inset]
    screen_i = [int(v) for v in screen]
    screen_r = int(body_r - inset)
    scr = vertical_gradient(size, (70, 44, 128, 255), (16, 18, 44, 255))
    for (fx, fy, fr, col, a) in [(0.25, 0.30, 0.55, (255, 120, 170), 0.55),
                                 (0.85, 0.60, 0.50, (120, 110, 255), 0.6),
                                 (0.40, 0.90, 0.45, (255, 190, 110), 0.5)]:
        c = (screen[0] + (screen[2] - screen[0]) * fx, screen[1] + (screen[3] - screen[1]) * fy)
        scr = Image.alpha_composite(scr, glow(size, c, (screen[2] - screen[0]) * fr, col, a))
    phone.paste(scr, (0, 0), rounded_mask(size, screen_i, screen_r))

    pd = ImageDraw.Draw(phone)
    sw = screen[2] - screen[0]
    # Notch pill.
    nw, nh = sw * 0.36, sw * 0.09
    ncx, ncy = (screen[0] + screen[2]) / 2, screen[1] + sw * 0.1
    pd.rounded_rectangle([ncx - nw / 2, ncy - nh / 2, ncx + nw / 2, ncy + nh / 2], radius=int(nh / 2), fill=(0, 0, 0, 255))
    # Crystal sparkle on the screen, with a small companion.
    sparkle(pd, ncx, screen[1] + (screen[3] - screen[1]) * 0.45, sw * 0.3, (255, 255, 255, 245))
    sparkle(pd, ncx + sw * 0.26, screen[1] + (screen[3] - screen[1]) * 0.3, sw * 0.09, (255, 225, 170, 230))
    # Row of app dots and the home bar.
    dot_y = screen[1] + (screen[3] - screen[1]) * 0.74
    dr = sw * 0.075
    for i, col in enumerate([(245, 160, 60), (250, 205, 70), (80, 200, 120), (220, 100, 240)]):
        cx = screen[0] + sw * (0.2 + i * 0.2)
        pd.rounded_rectangle([cx - dr, dot_y - dr, cx + dr, dot_y + dr], radius=int(dr * 0.5), fill=col + (255,))
    hb_w, hb_h = sw * 0.38, sw * 0.03
    hb_y = screen[3] - sw * 0.08
    pd.rounded_rectangle([ncx - hb_w / 2, hb_y - hb_h / 2, ncx + hb_w / 2, hb_y + hb_h / 2], radius=int(hb_h / 2), fill=(255, 255, 255, 220))
    # Side power button.
    pd.rounded_rectangle([body[2] - N * 0.004, body[1] + ph * 0.24, body[2] + N * 0.012, body[1] + ph * 0.34], radius=int(N * 0.006), fill=(120, 122, 140, 255))

    # Drop shadow, tilt, composite.
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([body[0] + N * 0.015, body[1] + N * 0.03, body[2] + N * 0.015, body[3] + N * 0.03], radius=body_r, fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(N * 0.02))
    angle = -8
    shadow = shadow.rotate(angle, resample=Image.BICUBIC, center=(N / 2, N / 2))
    phone = phone.rotate(angle, resample=Image.BICUBIC, center=(N / 2, N / 2))
    img = Image.alpha_composite(img, shadow)
    img = Image.alpha_composite(img, phone)

    os.makedirs(out_dir, exist_ok=True)
    big = img.resize((512, 512), Image.LANCZOS)
    big.save(os.path.join(out_dir, "icon.png"))
    big.resize((64, 64), Image.LANCZOS).save(os.path.join(out_dir, "icon_64.png"))
    print("wrote", os.path.join(out_dir, "icon.png"), "and icon_64.png")


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    make(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "PocketPhone", "images"))

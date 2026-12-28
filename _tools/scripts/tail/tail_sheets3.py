"""Compose labelled preview sheets for the custom tail v3.
Usage: python tail_sheets3.py <preview_dir> <tag>"""
import sys
from PIL import Image, ImageDraw, ImageFont
P = sys.argv[1].rstrip("/") + "/"; TAG = sys.argv[2]
f = ImageFont.truetype("arial.ttf", 34)

def sheet(items, cols, out, crop=(90, 90, 990, 720), scale=1.0):
    w, h = crop[2] - crop[0], crop[3] - crop[1]
    rows = (len(items) + cols - 1) // cols
    s = Image.new("RGB", (cols * w, rows * (h + 52)), (40, 42, 46)); d = ImageDraw.Draw(s)
    for k, (fn, lab) in enumerate(items):
        im = Image.open(P + fn).convert("RGB").crop(crop); x = (k % cols) * w; y = (k // cols) * (h + 52)
        s.paste(im, (x, y + 52)); d.text((x + 14, y + 8), lab, fill=(235, 235, 235), font=f)
    if scale != 1.0: s = s.resize((int(s.width * scale), int(s.height * scale)), Image.LANCZOS)
    s.save(out); print(out, s.size)

sheet([("furrine_fluffy.png", "Furrine: Fluffy"), ("furrine_thin.png", "Furrine: Thin"), ("furrine_bigtip.png", "Furrine: Big tip"),
       ("shape_fluffy.png", "Ours: Fluffy"), ("shape_slim.png", "Ours: Slim"), ("shape_bigtip.png", "Ours: Big tip"),
       ("shape_puff.png", "Ours: Puff")], 3, P + f"tails_{TAG}_lineup.png", scale=0.8)
pats = ["solid", "tipped", "ringed", "tiger", "leopard", "tabby", "calico", "starry", "socks"]
labs = ["Solid", "Tipped", "Ringed", "Tiger", "Leopard", "Tabby", "Calico", "Starry", "Fox belly"]
sheet([(f"pattern_{p}.png", f"{i + 1} {l}") for i, (p, l) in enumerate(zip(pats, labs))], 3, P + f"tails_{TAG}_patterns.png", scale=0.8)
sheet([(f"colour_{s}.png", l) for s, l in [("black_white", "Black + white"), ("ginger_cream", "Ginger + cream"),
                                           ("grey_blue", "Grey + blue"), ("pink_white", "Pink + white")]], 2, P + f"tails_{TAG}_colours.png", scale=0.8)

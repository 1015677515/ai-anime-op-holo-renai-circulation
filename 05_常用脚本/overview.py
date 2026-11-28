# -*- coding: utf-8 -*-
"""7 个镜头的代表帧总览"""
import os
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(ROOT, "frames")

picks = [
    ( 8, "S1 f8"), (40, "S2 f40"), (60, "S2 f60"), (95, "S3 f95"),
    (150,"S4 f150"), (180, "S5 f180"), (200, "S6 f200"), (222, "S7 f222"),
]
cols, cw, ch = 4, 480, 270
rows = 2
sheet = Image.new("RGB", (cols * cw, rows * ch), (25, 25, 25))
dr = ImageDraw.Draw(sheet)
for k, (fi, label) in enumerate(picks):
    im = Image.open(os.path.join(FD, f"f{fi:03d}.png")).convert("RGB").resize((cw, ch), Image.LANCZOS)
    cx, cy = (k % cols) * cw, (k // cols) * ch
    sheet.paste(im, (cx, cy))
    dr.rectangle([cx, cy, cx + 110, cy + 18], fill=(0, 0, 0))
    dr.text((cx + 4, cy + 4), f"{label}  {fi/24.0:.2f}s", fill=(255, 230, 0))
sheet.save(os.path.join(ROOT, "overview_7shots.png"))
print("saved overview_7shots.png", sheet.size)

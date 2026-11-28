#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""准备风格锚点素材：从原片抽一帧存为风格参考图
   用 PyAV/PIL 直接裁剪，不依赖 ffmpeg 写 input 目录
"""
import os
import numpy as np
from PIL import Image

SRC = r"A:\大肥鱼工作区\生成视频测试\原片逐帧_1080p"
DST = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input"

# 候选锚点帧：g100/g110 是 S3（平涂度最高），f60 是回头微笑（姿态接近赫萝）
CANDIDATES = [
    ("style_ref_flat_f100.png", 100, "S3段，边缘强度最低 1.24"),
    ("style_ref_flat_f110.png", 110, "S3段，构图简单"),
    ("style_ref_face_f68.png",  68,  "S2段回头，姿态接近赫萝"),
]

print("=== 风格锚点候选 ===")
for name, fi, note in CANDIDATES:
    p = os.path.join(SRC, "f%03d.jpg" % fi)
    if not os.path.exists(p):
        print("  !! 源帧不存在 f%d" % fi)
        continue
    im = Image.open(p).convert("RGB")
    out = os.path.join(DST, name)
    im.save(out, "PNG", optimize=True)
    sz = os.path.getsize(out)
    a = np.array(im, dtype=np.float32)
    g = np.asarray(im.convert("L"), dtype=np.float32)
    edge = (np.abs(np.diff(g, axis=1)).mean() + np.abs(np.diff(g, axis=0)).mean()) / 2
    print("  %-26s ← f%-3d  %dx%d  %.0f KB  边缘强度 %.2f   %s"
          % (name, fi, im.width, im.height, sz / 1024, edge, note))

print("\n=== 同时给这几个候选做缩略总览，便于挑选 ===")
OUTD = r"A:\大肥鱼工作区\生成视频测试\_analysis\out\style"
os.makedirs(OUTD, exist_ok=True)
try:
    from PIL import ImageDraw, ImageFont
    def get_font(sz):
        for fp in ("C:\\Windows\\Fonts\\msyh.ttc", "C:\\Windows\\Fonts\\simhei.ttf"):
            try:
                return ImageFont.truetype(fp, sz)
            except Exception:
                pass
        return ImageFont.load_default()
    F = get_font(16)
    FR = get_font(13)
    # 参考图 5 张 + 原片候选 3 帧
    tiles = []
    for p in sorted(os.listdir(DST)):
        if p.startswith("horo_ref_0") and p.endswith(".png"):
            tiles.append((p, Image.open(os.path.join(DST, p)).convert("RGB")))
    for name, fi, note in CANDIDATES:
        pp = os.path.join(SRC, "f%03d.jpg" % fi)
        if os.path.exists(pp):
            tiles.append(("原片f%d" % fi, Image.open(pp).convert("RGB")))
    TW, TH = 260, 416
    PAD = 5
    W = PAD + len(tiles) * (TW + PAD)
    H = 32 + TH + 24 + PAD
    s = Image.new("RGB", (W, H), (14, 14, 18))
    d = ImageDraw.Draw(s)
    d.text((6, 6), "风格锚点候选：左5张参考图 / 右3帧原片", fill=(255, 255, 255), font=F)
    for i, (label, im) in enumerate(tiles):
        x = PAD + i * (TW + PAD)
        s.paste(im.resize((TW, TH), Image.LANCZOS), (x, 32))
        g2 = np.asarray(im.convert("L").resize((TW, TH)), dtype=np.float32)
        e = (np.abs(np.diff(g2, axis=1)).mean() + np.abs(np.diff(g2, axis=0)).mean()) / 2
        d.text((x + 3, 32 + TH + 4), "%s" % label[:16], fill=(255, 220, 120), font=FR)
        d.text((x + 3, 32 + TH + 4 + 14), "边缘 %.2f" % e, fill=(150, 220, 255), font=FR)
    out = os.path.join(OUTD, "style_candidates.png")
    s.save(out)
    print("  -> %s (%dx%d)" % (out, s.width, s.height))
except Exception as e:
    print("  缩略图生成失败:", e)
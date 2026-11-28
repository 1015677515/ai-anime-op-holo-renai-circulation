# -*- coding: utf-8 -*-
"""把 male_silhouette_green.png 的绿色改成原片剪影的深灰褐色
   方法：RGB->HSV，H 从 130.7° 转到 6°，S 缩放 0.70，V 不变（保留明暗层次）
   目标：中位 RGB ≈ 186 168 166（原片 f1450 剪影实测）
"""
import sys
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from PIL import Image

SRC = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input\male_silhouette_green.png"
DST = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input\male_silhouette_brown.png"

im = Image.open(SRC).convert("RGB")
a = np.array(im).astype(np.float32) / 255.0
H, W, _ = a.shape
r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
mx = a.max(axis=2)
mn = a.min(axis=2)
d = mx - mn
V = mx
S = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0.0)

# H 计算
h = np.zeros_like(mx)
m = (mx == r) & (d > 0)
h[m] = (60 * ((g[m] - b[m]) / d[m]) % 360)
m = (mx == g) & (d > 0)
h[m] = 60 * ((b[m] - r[m]) / d[m] + 2)
m = (mx == b) & (d > 0)
h[m] = 60 * ((r[m] - g[m]) / d[m] + 4)

# 只对非白像素做映射
mask = (mn < 0.98)
S_new = np.where(mask, S * 0.70, S)
h_new = np.where(mask, 6.0, h)

# HSV -> RGB
C = V * S_new
X = C * (1 - np.abs(((h_new / 60.0) % 2) - 1))
m0 = V - C
rr = np.zeros_like(V)
gg = np.zeros_like(V)
bb = np.zeros_like(V)
Z = np.zeros_like(V)
seg = (h_new // 60).astype(int) % 6
for k, (rv, gv, bv) in enumerate([(C, X, Z), (X, C, Z), (Z, C, X), (Z, X, C), (X, Z, C), (C, Z, X)]):
    sel = seg == k
    rr[sel], gg[sel], bb[sel] = rv[sel], gv[sel], bv[sel]
out = np.stack([rr + m0, gg + m0, bb + m0], axis=2)
out = np.clip(out * 255, 0, 255).astype(np.uint8)

Image.fromarray(out).save(DST)
print("已生成 ->", DST)

# 校验
o = np.array(Image.open(DST).convert("RGB"))
om = o.min(axis=2) < 250
print("剪影像素数 %d" % om.sum())
print("  中位 RGB %s   （目标 186 168 166）" % np.median(o[om], axis=0).astype(int).tolist())
print("  均值 RGB %s" % np.round(o[om].mean(axis=0), 0).astype(int).tolist())
print("  亮度范围 %.0f–%.0f" % (o[om].mean(axis=1).min(), o[om].mean(axis=1).max()))
print("  白底保持: %s" % (np.all(o[~om] > 250)))
r_, g_, b_ = np.median(o[om], axis=0).astype(int)
print("  色相判断 R>G>B: %s（灰褐）" % (r_ > g_ >= b_))
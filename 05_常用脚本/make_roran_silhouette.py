# -*- coding: utf-8 -*-
"""把彩色罗伦斯设定图转成深灰褐剪影（保留轮廓与明暗，去掉所有彩色）
   目标：中位 RGB ≈ 183 165 163（与 male_silhouette_brown.png / 原片剪影一致）
   做法：
     1) 转灰度，取亮度 L
     2) 把亮度线性映射到 [120, 210] 区间（剪影的明暗范围）
     3) 用目标色 183 165 163 作为基色，按亮度比例缩放 → 单一色相
     4) 白底保持纯白
"""
import sys
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from PIL import Image

SRC = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input\horo_male_roran.png"
DST = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input\horo_male_roran_sil.png"
BASE = np.array([183.0, 165.0, 163.0])   # 目标剪影基色

im = Image.open(SRC).convert("RGB")
a = np.array(im).astype(np.float32)
H, W, _ = a.shape
print("原图 %dx%d" % (W, H))

# 白底掩膜（近白视为背景）
near_white = (a.min(axis=2) > 243)
print("背景像素占比 %.1f%%" % (100 * near_white.mean()))

# 亮度
lum = a.mean(axis=2)
# 人物区域的亮度范围
pl = lum[~near_white]
lo, hi = np.percentile(pl, 2), np.percentile(pl, 98)
print("人物亮度范围 P2=%.0f P98=%.0f" % (lo, hi))

# 线性映射到 [120, 205]（剪影明暗区间，比原剪影略宽以保留细节）
TLO, THI = 120.0, 205.0
norm = np.clip((lum - lo) / max(hi - lo, 1e-6), 0, 1)
target_lum = TLO + norm * (THI - TLO)

# 基色按亮度缩放：target = BASE * (target_lum / BASE_lum)
base_lum = BASE.mean()
out = BASE[None, None, :] * (target_lum[:, :, None] / base_lum)
out = np.clip(out, 0, 255)

# 白底还原
out[near_white] = 255.0

Image.fromarray(out.astype(np.uint8)).save(DST)
print("已生成 ->", DST)

# 校验
o = np.array(Image.open(DST).convert("RGB"))
m = o.min(axis=2) < 250
px = o[m]
print("人物像素 %d" % m.sum())
print("  中位 RGB %s  （目标 183 165 163）" % np.median(px, axis=0).astype(int).tolist())
print("  亮度范围 %.0f–%.0f" % (px.mean(axis=1).min(), px.mean(axis=1).max()))
# 色相一致性：R>G>=B 且通道差很小
r_, g_, b_ = np.median(px, axis=0)
print("  R>G>=B: %s   R-B=%.0f（剪影应为单一色相）" % (r_ > g_ >= b_, r_ - b_))
# 彩色残留检测：最大通道差
mx = px.max(axis=1).astype(int); mn = px.min(axis=1).astype(int)
print("  通道最大差 中位 %.0f  95分位 %.0f  （<40 说明基本无彩色）"
      % (np.median(mx - mn), np.percentile(mx - mn, 95)))
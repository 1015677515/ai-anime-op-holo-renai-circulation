# -*- coding: utf-8 -*-
"""赫萝绿色剪影风格立绘
用已验证的 赫萝_03_粉衣_前倾 做色彩重映射，保证形态准确。
调色板取自原片 S15 实测：
  线条 (111,147,143) / 中调 (147,192,185) / 亮调 (176,222,219) / 最亮 (226,251,247)
输出两个版本：
  A 平滑映射（保留原图渐变层次）
  B 4 档 posterize（平涂硬边，更接近原片）
"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from PIL import Image, ImageFilter

SRC = r"A:\大肥鱼工作区\生成视频测试\赫萝参考图\赫萝_03_粉衣_前倾.png"
OUT = r"A:\大肥鱼工作区\生成视频测试\赫萝参考图"
INPUT = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input"
os.makedirs(OUT, exist_ok=True)

# 原片实测调色板
P_DARK = np.array([96, 132, 128], np.float32)     # 描边（比实测略深，强化轮廓）
P_MID = np.array([147, 192, 185], np.float32)     # 中调
P_LIGHT = np.array([176, 222, 219], np.float32)   # 亮调
P_WHITE = np.array([226, 251, 247], np.float32)   # 最亮

src = Image.open(SRC).convert("RGBA")
a = np.array(src)
rgb = a[:, :, :3].astype(np.float32)
alpha = a[:, :, 3]
h, w = alpha.shape
print("源图 %dx%d  不透明像素 %.1f%%" % (w, h, (alpha > 128).mean() * 100))

lum = rgb.mean(axis=2)
ln = lum / 255.0

# ---------- A 平滑映射 ----------
stops = [(0.00, P_DARK), (0.30, P_MID), (0.62, P_LIGHT), (1.00, P_WHITE)]
outA = np.zeros_like(rgb)
for i in range(len(stops) - 1):
    t0, c0 = stops[i]
    t1, c1 = stops[i + 1]
    m = (ln >= t0) & (ln <= t1)
    if m.any():
        f = ((ln[m] - t0) / max(t1 - t0, 1e-6))[:, None]
        outA[m] = c0 * (1 - f) + c1 * f
outA[ln < stops[0][0]] = P_DARK
outA[ln > stops[-1][0]] = P_WHITE
resA = np.dstack([outA.clip(0, 255).astype(np.uint8), alpha])
pA = os.path.join(OUT, "赫萝_S15绿剪影_平滑.png")
Image.fromarray(resA, "RGBA").save(pA)
print("A 平滑 ->", pA)

# ---------- B 4 档 posterize + 描边 ----------
thr = [0.22, 0.50, 0.80]
outB = np.zeros_like(rgb)
outB[ln < thr[0]] = P_DARK
outB[(ln >= thr[0]) & (ln < thr[1])] = P_MID
outB[(ln >= thr[1]) & (ln < thr[2])] = P_LIGHT
outB[ln >= thr[2]] = P_WHITE
# 给色块交界补描边：对 alpha 内部做边缘检测
rgbflat = outB.astype(np.uint8)
edge_img = Image.fromarray(rgbflat).filter(ImageFilter.FIND_EDGES)
edge = np.array(edge_img).mean(axis=2) > 12
edge &= (alpha > 128)
outB[edge] = P_DARK
resB = np.dstack([outB.clip(0, 255).astype(np.uint8), alpha])
pB = os.path.join(OUT, "赫萝_S15绿剪影_平涂.png")
Image.fromarray(resB, "RGBA").save(pB)
print("B 平涂 ->", pB)

# ---------- 预览：粉底合成 + 并排 ----------
def composited(path, bg=(251, 226, 229)):
    im = Image.open(path).convert("RGBA")
    canvas = Image.new("RGB", im.size, bg)
    canvas.paste(im, (0, 0), im)
    return canvas


orig = Image.open(SRC).convert("RGBA")
c0 = Image.new("RGB", orig.size, (251, 226, 229))
c0.paste(orig, (0, 0), orig)

H = 900
imgs = [c0, composited(pA), composited(pB)]
scaled = [im.resize((int(im.width * H / im.height), H), Image.LANCZOS) for im in imgs]
total_w = sum(i.width for i in scaled)
sheet = Image.new("RGB", (total_w, H), (255, 255, 255))
x = 0
for im in scaled:
    sheet.paste(im, (x, 0))
    x += im.width
pv = os.path.join(OUT, "赫萝_S15绿剪影_对比.png")
sheet.save(pv)
print("预览对比 ->", pv, sheet.size, "（左 原图 / 中 平滑 / 右 平涂）")

# 拷进 ComfyUI input
for s_, n_ in ((pA, "horo_s15_green_smooth.png"), (pB, "horo_s15_green_flat.png")):
    Image.open(s_).save(os.path.join(INPUT, n_))
    print("  ->", n_)
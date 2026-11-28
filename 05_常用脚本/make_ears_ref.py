# -*- coding: utf-8 -*-
"""从 horo_pink.png 裁出耳朵特写 -> ComfyUI/input/horo_pink_ears.png（放大 2×）
用途：S10a v10 的 <Picture 3>，只提供"耳朵长什么样"的参考
只读原图，只新增一张图，不改任何既有文件。
"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from PIL import Image

SRC = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input\horo_pink.png"
DST = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input\horo_pink_ears.png"
OUT = r"A:\大肥鱼工作区\生成视频测试\_analysis\out\compare\S10a-v10"
BOX = (130, 0, 570, 190)   # 只留两耳 + 头顶，切掉脸
SCALE = 2.5

im = Image.open(SRC).convert("RGB")
print("原图 %dx%d" % im.size)
crop = im.crop(BOX)
print("裁框 %s -> %dx%d" % (BOX, crop.size[0], crop.size[1]))
big = crop.resize((int(crop.width * SCALE), int(crop.height * SCALE)), Image.LANCZOS)
big.save(DST, optimize=True)
print("输出 %s  %dx%d  %.1f KB" % (DST, big.width, big.height, os.path.getsize(DST) / 1024))

os.makedirs(OUT, exist_ok=True)
prev = os.path.join(OUT, "horo_pink_ears_preview.png")
big.save(prev)
print("预览 %s" % prev)

a = np.array(crop).astype(np.int16)
r, g, b = a[..., 0], a[..., 1], a[..., 2]

def share(m, tag):
    print("  %-22s %5.2f%%  (%d px)" % (tag, m.mean() * 100, int(m.sum())))

print("裁区内色值分布：")
inner_light = (np.abs(r - 238) < 14) & (np.abs(g - 216) < 14) & (np.abs(b - 198) < 14)
ear_brown = (np.abs(r - 178) < 22) & (np.abs(g - 130) < 22) & (np.abs(b - 85) < 22)
white_bg = (r > 240) & (g > 240) & (b > 240)
hair = (r > 150) & (r < 215) & (g > 100) & (g < 170) & (b < 130)
share(ear_brown, "外耳栗棕 178/130/85")
share(inner_light, "内耳浅米 238/216/198")
share(hair, "头发棕")
share(white_bg, "白背景")
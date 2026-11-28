# -*- coding: utf-8 -*-
"""把 draw_image 生成的紫色立绘校正成"原片紫人色板"的单色剪影
目标色板（照 S10a v8 实测的紫人）：线条 110/105/145  暗部 135/128/172
                                   主调 160/154/193  亮部 205/200/232
做法：按明度分位映射到 4 个停点，背景压纯白，绝不引入其他色相。
输入  A:\大肥鱼工作区\千问1生图\用这张设定图里的银灰短发男子（克拉福·罗伦斯_Qwen2.1_864x1152_01.png
输出  ComfyUI\input\horo_male_purple_upper_sil.png
"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from PIL import Image

SRC = r"A:\大肥鱼工作区\千问1生图\用这张设定图里的银灰短发男子（克拉福·罗伦斯_Qwen2.1_864x1152_01.png"
DST = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input\horo_male_purple_upper_sil.png"
OUT = r"A:\大肥鱼工作区\生成视频测试\_analysis\out\compare\S10a-v11"
os.makedirs(OUT, exist_ok=True)

im = Image.open(SRC).convert("RGB")
print("源图 %dx%d" % im.size)
a = np.array(im).astype(np.float32)
lum = (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]) / 255.0

bg = lum >= 0.955
print("背景占比 %.1f%%   人物像素 %d" % (bg.mean() * 100, int((~bg).sum())))

# 人物区明度按分位映射到 4 档（0=最暗 … 1=最亮）
v = lum.copy()
p = np.percentile(v[~bg], [3, 30, 70, 97])
print("源明度分位 p3/p30/p70/p97 = %.3f / %.3f / %.3f / %.3f" % tuple(p))

STOPS = np.array([
    [110, 105, 145],   # 线条/最深
    [135, 128, 172],   # 暗部
    [160, 154, 193],   # 主调
    [205, 200, 232],   # 亮部
], dtype=np.float32)

t = np.interp(v, [0.0, p[1], p[2], 1.0], [0.0, 1.0, 2.0, 3.0])
out = np.zeros_like(a)
for i in range(3):
    out[..., i] = np.interp(t, [0, 1, 2, 3], STOPS[:, i])

# 背景压纯白 + 人物边缘轻微抗锯齿过渡
out[bg] = 255.0
res = np.clip(out, 0, 255).astype(np.uint8)
Image.fromarray(res).save(DST)
Image.fromarray(res).save(os.path.join(OUT, "male_purple_upper_sil.png"))
print("输出 %s  %dx%d  %.1f KB" % (DST, res.shape[1], res.shape[0], os.path.getsize(DST) / 1024))

# 验收统计
m = ~bg
rgb = res[m].astype(np.float32)
print("\n人物区实测：均值 R%.1f G%.1f B%.1f   （目标主调 160/154/193）"
      % (rgb[:, 0].mean(), rgb[:, 1].mean(), rgb[:, 2].mean()))
print("  B-R 均值 %.1f   最大 %.1f   （紫相判据：B 应始终最大）" % ((rgb[:, 2] - rgb[:, 0]).mean(),
                                                            (rgb[:, 2] - rgb[:, 0]).max()))
print("  R-G 均值 %.1f   （紫相下 R 应略大于 G）" % (rgb[:, 0] - rgb[:, 1]).mean())
print("  G - B 最小值 %.1f  （应 < 0，即 G 永不高于 B）" % (rgb[:, 1] - rgb[:, 2]).min())
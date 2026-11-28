# -*- coding: utf-8 -*-
"""检查 S22 / S21 是否有 S20 那样的横向拉丝

方法
  1) 计算每帧的「横向条纹强度」：对图像做 FFT，统计垂直方向（ky 轴）的低频能量
     —— 横向拉丝会让垂直方向出现规律性条纹，表现为 ky 轴特定频率的尖峰
  2) 更直接的指标：相邻行差分的方差（横向条纹 = 行间差异小、行内渐变）
  3) 输出关键帧的可视化裁切图，供人眼确认

对比基准
  S20 (σ0.70, 4块) 有拉丝
  S16 (σ0.70, 8块) 无拉丝
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")

FF = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffmpeg.exe"
WAIT = r"A:\大肥鱼工作区\生成视频测试\二采待验收"
OUT = r"A:\大肥鱼工作区\生成视频测试\_analysis\_tmp_bit"
W, H = 1920, 1088

SEGS = [
    ("S20", "S20_f1423-f1572_150帧_1920x1088_crf16.mp4", "σ0.70 / 4块"),
    ("S16", "S16_f1181-f1331_151帧_1920x1088_crf16.mp4", "σ0.70 / 8块 ⭐已验收"),
    ("S21", "S21_f1573-f1751_179帧_1920x1088_crf16.mp4", "σ0.70 / 4块"),
    ("S22", "S22_f1752-f1941_190帧_1920x1088_crf16.mp4", "σ0.70 / 4块"),
]


def frame(p, idx):
    r = subprocess.run([FF, "-v", "error", "-i", p, "-vf",
                        "select=eq(n\\,%d)" % idx, "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    raw = r.stdout
    if len(raw) < W * H * 3:
        return None
    return np.frombuffer(raw[:W * H * 3], np.uint8).reshape(H, W, 3)


def stripe_metric(a):
    """横向条纹强度
    横向拉丝 → 每一行内部平滑、行与行之间差异大，且差异呈周期性
    指标 = 行均值的二阶差分能量 / 行内水平梯度的均值
    """
    g = a.mean(axis=2).astype(np.float32)
    row_mean = g.mean(axis=1)                       # 每行平均亮度
    d2 = np.diff(row_mean, 2)                       # 行均值的二阶差分
    horiz = np.abs(np.diff(g, axis=1)).mean()       # 行内水平梯度
    if horiz < 1e-6:
        return 0.0
    return float((d2 ** 2).mean() ** 0.5 / horiz * 1000)


print("%-6s %-16s %8s %8s %8s %8s" % ("段", "配置", "帧0", "帧40", "帧100", "均值"))
print("-" * 62)
results = {}
for seg, fn, cfg in SEGS:
    p = os.path.join(WAIT, seg, fn)
    if not os.path.isfile(p):
        print("%-6s 缺文件" % seg)
        continue
    vals = []
    for idx in (0, 40, 100):
        a = frame(p, idx)
        if a is not None:
            vals.append(stripe_metric(a))
    if not vals:
        continue
    mean = sum(vals) / len(vals)
    results[seg] = mean
    print("%-6s %-16s %8.2f %8.2f %8.2f %8.2f"
          % (seg, cfg, vals[0], vals[1] if len(vals) > 1 else 0,
             vals[2] if len(vals) > 2 else 0, mean))

print()
print("=== 判定 ===")
if "S16" in results:
    base = results["S16"]
    for seg, v in results.items():
        if seg == "S16":
            continue
        ratio = v / base if base else 0
        flag = "⚠ 偏高" if ratio > 1.5 else ("✓ 正常" if ratio < 1.2 else "· 略高")
        print("  %-5s %.2f  相对 S16(%.2f) 为 %.2f 倍  %s" % (seg, v, base, ratio, flag))

# ── 出对比图：男主/人物面部区域 ──
print()
print("=== 生成对比图（右上区域 300x300，人物面部所在）===")
tiles = []
for seg, fn, cfg in SEGS:
    p = os.path.join(WAIT, seg, fn)
    if not os.path.isfile(p):
        continue
    a = frame(p, 40)
    if a is None:
        continue
    # 右侧人物面部：x 1400-1700, y 100-400
    crop = a[100:400, 1400:1700]
    im = Image.fromarray(crop).resize((300, 300), Image.LANCZOS)
    tiles.append((seg, im))

if tiles:
    sh = Image.new("RGB", (300 * len(tiles) + 8 * (len(tiles) + 1), 340), (18, 18, 18))
    from PIL import ImageDraw, ImageFont
    try:
        ft = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 20)
    except Exception:
        ft = ImageFont.load_default()
    dr = ImageDraw.Draw(sh)
    for i, (seg, im) in enumerate(tiles):
        x = 8 + i * (300 + 8)
        sh.paste(im, (x, 32))
        dr.text((x + 4, 6), seg, fill=(255, 240, 120), font=ft)
    out = os.path.join(OUT, "拉丝对比_面部.png")
    sh.save(out)
    print("  ->", out, "%dx%d" % (sh.width, sh.height))
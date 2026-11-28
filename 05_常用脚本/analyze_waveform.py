# -*- coding: utf-8 -*-
"""B 站原曲波形分析：找前奏长度、第一个明显鼓点、人声起点
   输出：精确时间戳 + 波形图，供决定对齐位置
"""
import os, sys, subprocess
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FF = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffmpeg.exe"
AUD = r"A:\大肥鱼工作区\生成视频测试\_analysis\out\audio\renai_bilibili_p2.m4a"
OUTD = r"A:\大肥鱼工作区\生成视频测试\_analysis\out\audio"
SR = 48000

# 解码为单声道
r = subprocess.run([FF, "-v", "error", "-i", AUD, "-map", "0:a:0",
                    "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1",
                    "-ar", str(SR), "-"], capture_output=True)
a = np.frombuffer(r.stdout, dtype=np.float32)
DUR = len(a) / SR
print("音频时长 %.4f 秒（%d 采样）" % (DUR, len(a)))

# 10ms 窗口 RMS
W = int(0.01 * SR)
n = len(a) // W
env = np.sqrt(np.mean(a[:n * W].reshape(n, W) ** 2, axis=1))
t = np.arange(n) * 0.01
print("RMS 包络 %d 点（10ms 分辨率）" % n)

print("\n" + "=" * 70)
print("=== ① 声音起始（首个超过静音阈值的点）===")
for thr in (0.005, 0.01, 0.02, 0.05):
    idx = np.where(env > thr)[0]
    if len(idx):
        print("  阈值 %.3f  →  首个有声点 %.3f 秒" % (thr, idx[0] * 0.01))

print("\n=== ② 能量最大的 15 个峰值（鼓点候选）===")
# 局部极大
pk = []
for i in range(2, n - 2):
    if env[i] >= env[i - 1] and env[i] >= env[i + 1] and env[i] > 0.10:
        pk.append(i)
pk = sorted(pk, key=lambda k: -env[k])[:15]
pk.sort()
for k in pk:
    print("  %7.3f 秒   RMS %.4f" % (k * 0.01, env[k]))

print("\n=== ③ 前 8 秒每秒最大 RMS（找前奏结束点）===")
for s in range(9):
    seg = env[s * 100:(s + 1) * 100]
    if len(seg):
        print("  %d-%d 秒   最大 %.4f   均值 %.4f"
              % (s, s + 1, seg.max(), seg.mean()))

print("\n=== ④ 高频能量（区分鼓点/人声：鼓点低频重、人声中频）===")
# 简单频带能量：用 FFT 分帧
import numpy as np
def band_energy(a, t0, t1):
    i0, i1 = int(t0 * SR), int(t1 * SR)
    seg = a[i0:i1]
    if len(seg) < 1024:
        return 0, 0
    S = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f = np.fft.rfftfreq(len(seg), 1 / SR)
    low = S[(f > 40) & (f < 200)].sum()      # 低频（底鼓/贝斯）
    mid = S[(f > 300) & (f < 3000)].sum()    # 中频（人声/军鼓）
    return low, mid

print("  %-12s %-14s %-14s %s" % ("时间窗", "低频40-200Hz", "中频300-3kHz", "判定"))
for s in range(0, 12):
    lo, mi = band_energy(a, s, s + 0.5)
    tot = lo + mi + 1e-9
    tag = "低频突出(鼓)" if lo / tot > 0.6 else ("中频突出(人声)" if mi / tot > 0.7 else "混合")
    print("  %d.0-%d.5s   %12.0f %12.0f   %s" % (s, s, lo, mi, tag))

# 波形图
W_IMG, H = 1600, 420
im = Image.new("RGB", (W_IMG, H), (255, 255, 255))
d = ImageDraw.Draw(im)
fp = None
for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
    if os.path.exists(p):
        try:
            fp = ImageFont.truetype(p, 15); break
        except Exception:
            pass
if fp is None:
    fp = ImageFont.load_default()

LEFT, RIGHT, TOP, BOT = 60, W_IMG - 20, 40, H - 40
SHOW = 15.0     # 显示前 15 秒
m = int(SHOW * 100)
seg = env[:m]
mx = seg.max()
pts = []
for i, v in enumerate(seg):
    x = LEFT + (RIGHT - LEFT) * i / m
    y = BOT - (BOT - TOP) * (v / mx)
    pts.append((x, y))
d.line(pts, fill=(30, 90, 160), width=1)
# 网格与刻度
for s in range(0, int(SHOW) + 1):
    x = LEFT + (RIGHT - LEFT) * s / SHOW
    d.line([(x, TOP), (x, BOT)], fill=(230, 230, 230))
    d.text((x - 10, BOT + 6), "%ds" % s, font=fp, fill=(80, 80, 80))
d.text((LEFT, 10), "B站原曲 RMS 包络（前 15 秒）  峰值 %.4f" % mx, font=fp, fill=(0, 0, 0))
d.line([(LEFT, BOT), (RIGHT, BOT)], fill=(0, 0, 0))
im.save(os.path.join(OUTD, "waveform_first15s.png"))
print("\n波形图 -> waveform_first15s.png")
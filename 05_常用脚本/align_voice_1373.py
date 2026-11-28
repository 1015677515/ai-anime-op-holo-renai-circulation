# -*- coding: utf-8 -*-
"""找原曲里所有人声/乐句的起始点，算出对齐到第 1373 帧（57.1667s）需要的偏移
   判据：中频(300-3kHz)能量突然抬升的位置 = 人声或主旋律进入
"""
import os, sys, subprocess
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np

FF = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffmpeg.exe"
AUD = r"A:\大肥鱼工作区\生成视频测试\_analysis\out\audio\renai_bilibili_p2.m4a"
SR = 48000
TARGET = 1372 / 24.0      # 0-based f1372 = 57.1667 秒

r = subprocess.run([FF, "-v", "error", "-i", AUD, "-map", "0:a:0",
                    "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1",
                    "-ar", str(SR), "-"], capture_output=True)
a = np.frombuffer(r.stdout, dtype=np.float32)
print("音频 %.3f 秒   目标帧时刻 %.4f 秒（第 1373 帧，0-based f1372）"
      % (len(a) / SR, TARGET))

# 每 0.1 秒算中频能量
HOP = int(0.1 * SR)
NFFT = 4096


def mid_energy(t0):
    i = int(t0 * SR)
    seg = a[i:i + NFFT]
    if len(seg) < NFFT:
        return 0.0
    S = np.abs(np.fft.rfft(seg * np.hanning(NFFT)))
    f = np.fft.rfftfreq(NFFT, 1 / SR)
    return float(S[(f > 300) & (f < 3000)].sum())


n = int(len(a) / HOP) - 1
mid = np.array([mid_energy(k * 0.1) for k in range(n)])
tt = np.arange(n) * 0.1
print("中频能量序列 %d 点（0.1 秒步长）" % n)

# 找能量突增（上升沿）：当前点比前 3 点均值高 1.6 倍以上
rises = []
for k in range(4, n):
    base = mid[k - 3:k].mean()
    if base > 0 and mid[k] > base * 1.6 and mid[k] > mid[:200].max() * 0.15:
        if not rises or tt[k] - rises[-1] > 0.35:
            rises.append(float(tt[k]))

print("\n=== 检测到 %d 个能量突增点（人声/乐句进入）===" % len(rises))
for x in rises:
    # 对应需要的偏移
    off = x - TARGET
    mark = ""
    if 0.5 <= off <= 3.0:
        mark = "  ← 偏移在合理范围"
    print("  原曲 %7.2f 秒  →  需偏移 %+8.3f 秒%s" % (x, off, mark))

print("\n=== 直接回答：想让第 1373 帧对上某个人声 ===")
print("  需要的偏移量 = 人声原始时刻 − 57.1667")
print("  偏移为正 = 音频要前移（裁掉开头）")
print()
# 列出最可能的答案
cands = [x for x in rises if 55 <= x <= 62]
print("  原曲 55-62 秒区间内的人声起始点：")
for x in cands:
    print("    %.2f 秒  →  偏移 %.3f 秒" % (x, x - TARGET))

print("\n=== 若偏移 0.83 秒（切掉静音），第 1373 帧听到什么 ===")
for off in (0.83, 1.2, 1.825, 2.0, 2.17, 2.5):
    src_t = TARGET + off
    print("  偏移 %.3f 秒 → 该帧对应原曲 %.2f 秒" % (off, src_t))
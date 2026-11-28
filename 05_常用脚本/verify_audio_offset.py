# -*- coding: utf-8 -*-
"""验证三个版本的音轨偏移是否真的不同
   方法：解码每版的音频 PCM，找第一个能量超过阈值的采样点（音乐真正起点）
        偏移多少，这个起点就应该前移多少
   同时做互相关：把 1.2s 版与 1.825s 版对齐比较，看实际差多少秒
"""
import os, sys, subprocess
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np

FF = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffmpeg.exe"
OUTD = r"A:\大肥鱼工作区\生成视频测试\_analysis\out"
FILES = [
    ("0.7s",  os.path.join(OUTD, "恋爱循环_全片_音频提前0.7s.mp4")),
    ("1.2s",  os.path.join(OUTD, "恋爱循环_全片_音频提前1.2s.mp4")),
    ("1.825s", os.path.join(OUTD, "恋爱循环_全片_音频提前1.825s.mp4")),
]
SR = 48000

def pcm(path):
    """解码为单声道 float32（取左声道）"""
    cmd = [FF, "-v", "error", "-i", path, "-map", "0:a:0",
           "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(SR), "-"]
    r = subprocess.run(cmd, capture_output=True)
    a = np.frombuffer(r.stdout, dtype=np.float32)
    return a

data = {}
for tag, p in FILES:
    if not os.path.exists(p):
        print("缺 %s" % p); continue
    a = pcm(p)
    data[tag] = a
    print("%-8s 解码 %d 采样 = %.3f 秒" % (tag, len(a), len(a) / SR))

print("\n=== 找音乐起点（首个超过阈值的采样）===")
thr = 0.02
onsets = {}
for tag, a in data.items():
    # 用 20ms 窗口的 RMS 找起音
    win = int(0.02 * SR)
    n = len(a) // win
    rms = np.sqrt(np.mean(a[:n * win].reshape(n, win) ** 2, axis=1))
    idx = np.where(rms > thr)[0]
    if len(idx):
        onset = idx[0] * win / SR
        onsets[tag] = onset
        print("  %-8s 起点 %.4f 秒   （前 %d 个窗口 RMS 最大 %.4f）"
              % (tag, onset, idx[0], rms[:idx[0] + 1].max() if idx[0] > 0 else rms[0]))
    else:
        print("  %-8s 未检测到起音" % tag)

print("\n=== 起点差值（应该等于偏移差）===")
tags = list(data.keys())
for i in range(len(tags) - 1):
    a_tag, b_tag = tags[i], tags[i + 1]
    if a_tag in onsets and b_tag in onsets:
        d = onsets[a_tag] - onsets[b_tag]
        expect = {"0.7s": 0.7, "1.2s": 1.2, "1.825s": 1.825}
        exp = expect[b_tag] - expect[a_tag]
        print("  %s → %s : 实测前移 %.4f 秒   期望 %.3f 秒   %s"
              % (a_tag, b_tag, d, exp, "OK" if abs(d - exp) < 0.05 else "**异常**"))

print("\n=== 互相关：实测 1.2s 与 1.825s 的真实差距 ===")
if "1.2s" in data and "1.825s" in data:
    a = data["1.2s"][:SR * 20]
    b = data["1.825s"][:SR * 20]
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    # FFT 互相关
    A = np.fft.rfft(a)
    B = np.fft.rfft(b)
    xc = np.fft.irfft(A * np.conj(B), n=2 * n)
    lag = np.argmax(xc[:n])
    if lag > n // 2:
        lag -= n
    print("  最佳对齐 lag = %d 采样 = %.4f 秒" % (lag, lag / SR))
    print("  期望差值 = 1.825 - 1.2 = 0.625 秒")
    print("  判定：%s" % ("一致" if abs(abs(lag / SR) - 0.625) < 0.05 else "**不一致，说明偏移没生效**"))
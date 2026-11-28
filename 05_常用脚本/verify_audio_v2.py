# -*- coding: utf-8 -*-
"""用 RMS 能量包络验证音频偏移（比 FFT 互相关可靠）
   方法：
     ① 解码每版音频为单声道 PCM
     ② 计算 10ms 窗口的 RMS 包络
     ③ 找包络的显著峰值（鼓点）位置序列
     ④ 对比不同版本同一批峰值的位移量 = 真实偏移
"""
import os, sys, subprocess
sys.stdout.reconfigure(encoding="utf-8")
import numpy as np

FF = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffmpeg.exe"
SR = 48000
OUTD = r"A:\大肥鱼工作区\生成视频测试\_analysis\out"

FILES = [
    ("原始未偏移", None),                      # 直接从 m4a 读
    ("0.7s", "恋爱循环_全片_音频提前0.7s.mp4"),
    ("1.2s", "恋爱循环_全片_音频提前1.2s.mp4"),
    ("1.825s_FIX", "恋爱循环_全片_音频提前1.825s_FIX.mp4"),
    ("1.825s_旧", "恋爱循环_全片_音频提前1.825s.mp4"),
]


def pcm_from(path):
    cmd = [FF, "-v", "error", "-i", path, "-map", "0:a:0",
           "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(SR), "-"]
    r = subprocess.run(cmd, capture_output=True)
    return np.frombuffer(r.stdout, dtype=np.float32)


def envelope(a, win=0.01):
    w = int(win * SR)
    n = len(a) // w
    return np.sqrt(np.mean(a[:n * w].reshape(n, w) ** 2, axis=1)), w


def peaks(env, w, top=12, min_gap=0.15):
    """找显著的 RMS 峰值（局部极大 + 高于中位数）"""
    med = np.median(env)
    thr = med * 1.8
    idx = []
    i = 1
    gap = int(min_gap / 0.01)
    while i < len(env) - 1:
        if env[i] > thr and env[i] >= env[i - 1] and env[i] > env[i + 1]:
            idx.append(i)
            i += gap
        else:
            i += 1
    idx = sorted(idx, key=lambda k: -env[k])[:top]
    return sorted([(k * w / SR, env[k]) for k in idx])


dat = {}
print("=== 解码 ===")
for tag, fn in FILES:
    p = os.path.join(r"A:\大肥鱼工作区\生成视频测试\_analysis\out\audio\renai_bilibili_p2.m4a") \
        if fn is None else os.path.join(OUTD, fn)
    if not os.path.exists(p):
        print("  缺 %s" % fn); continue
    a = pcm_from(p)
    dat[tag] = a
    print("  %-12s %.3f 秒" % (tag, len(a) / SR))

print("\n=== 各版 RMS 包络的前 8 个显著峰值（秒）===")
pk = {}
for tag, a in dat.items():
    env, w = envelope(a)
    p = peaks(env, w)[:8]
    pk[tag] = p
    print("  %-12s %s" % (tag, " ".join("%.3f" % t for t, _ in p)))

print("\n=== 与原始版的位移量（逐一配对）===")
if "原始未偏移" in pk:
    base = [t for t, _ in pk["原始未偏移"]]
    for tag in ("0.7s", "1.2s", "1.825s_FIX", "1.825s_旧"):
        if tag not in pk:
            continue
        cur = pk[tag]
        # 用前 4 个峰，逐个匹配最近的基准峰
        shifts = []
        for t, _ in cur[:4]:
            nearest = min(base, key=lambda x: abs(x - t))
            shifts.append(nearest - t)
        s = np.array(shifts)
        print("  %-12s 位移 均值 %.4f 秒  各峰 %s"
              % (tag, s.mean(), " ".join("%+.3f" % x for x in s)))

print("\n=== 关键判定 ===")
for tag, expect in (("0.7s", 0.7), ("1.2s", 1.2), ("1.825s_FIX", 1.825), ("1.825s_旧", 1.825)):
    if tag not in pk or "原始未偏移" not in pk:
        continue
    base = [t for t, _ in pk["原始未偏移"]]
    cur = pk[tag]
    shifts = [min(base, key=lambda x: abs(x - t)) - t for t, _ in cur[:4]]
    m = float(np.mean(shifts))
    ok = abs(m - expect) < 0.08
    print("  %-12s 期望前移 %.3f  实测 %.4f  %s"
          % (tag, expect, m, "✓ 生效" if ok else "✗ 未生效"))
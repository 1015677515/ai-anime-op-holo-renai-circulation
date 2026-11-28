# -*- coding: utf-8 -*-
"""核对成品镜头：文件名声明帧数 vs 实际帧数，并检查多出来的帧是不是尾巴填充
   对不上的一律列出，附带首末帧与原片的对应关系
"""
import os, re, sys, glob
sys.stdout.reconfigure(encoding="utf-8")
import av, numpy as np
from PIL import Image

DIR = r"A:\大肥鱼工作区\生成视频测试\成品镜头"
SRC = r"A:\大肥鱼工作区\生成视频测试\原片逐帧_1080p\f4_%04d.jpg"


def count(p):
    c = av.open(p)
    n = sum(1 for _ in c.decode(video=0))
    c.close()
    return n


def first_last(p):
    c = av.open(p)
    fr = [f.to_ndarray(format="rgb24") for f in c.decode(video=0)]
    c.close()
    return fr[0], fr[-1], len(fr)


def mad(a, b):
    aa = np.array(Image.fromarray(a).resize((336, 192), Image.LANCZOS))
    bb = np.array(Image.fromarray(b).resize((336, 192), Image.LANCZOS))
    return float(np.abs(aa.astype(np.int16) - bb.astype(np.int16)).mean())


rows = []
for p in sorted(glob.glob(os.path.join(DIR, "S*.mp4"))):
    name = os.path.basename(p)
    m = re.match(r"^(S\w+?)_f(\d+)-f(\d+)_(\d+)帧", name)
    if not m:
        continue
    tag, f0, f1, declared = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    actual = count(p)
    expect = f1 - f0 + 1
    rows.append((tag, f0, f1, declared, expect, actual, p))

print("%-8s %-14s %8s %8s %8s  %s" % ("镜头", "区间", "名声明", "区间长", "实际", "判定"))
print("-" * 78)
bad = []
for tag, f0, f1, declared, expect, actual, p in rows:
    flags = []
    if declared != expect:
        flags.append("名与区间矛盾")
    if actual != expect:
        flags.append("实际≠区间长")
    verdict = "OK" if not flags else " / ".join(flags)
    if flags:
        bad.append((tag, f0, f1, declared, expect, actual, p))
    print("%-8s f%d-f%d  %6d %8d %8d  %s" % (tag, f0, f1, declared, expect, actual, verdict))

print("\n=== 不一致的文件逐帧定位 ===")
for tag, f0, f1, declared, expect, actual, p in bad:
    a, b, n = first_last(p)
    print("\n%s  %s" % (tag, os.path.basename(p)))
    print("  名声明 %d 帧   区间长 %d 帧   实际 %d 帧   多出 %d 帧"
          % (declared, expect, n, n - expect))
    # 首帧 vs 原片 f0
    if os.path.exists(SRC % f0):
        s0 = np.array(Image.open(SRC % f0).convert("RGB"))
        print("  首帧 vs 原片 f%d      MAD %5.2f" % (f0, mad(a, s0)))
    # 末帧 vs 原片 f1
    if os.path.exists(SRC % f1):
        s1 = np.array(Image.open(SRC % f1).convert("RGB"))
        print("  末帧 vs 原片 f%d      MAD %5.2f" % (f1, mad(b, s1)))
    # 末帧 vs 倒数第(多出+1)帧，看是否是尾部填充
    c = av.open(p)
    fr = [f.to_ndarray(format="rgb24") for f in c.decode(video=0)]
    c.close()
    idx = f1 - f0  # 期望的最后一帧位置（0-based）
    print("  第 %d 帧(期望末帧) vs 实际末帧  MAD %5.2f  ← 差值小说明尾部是填充"
          % (idx, mad(fr[idx], fr[-1])))
    # 检查尾部是否连续相同
    tail = fr[idx:]
    diffs = [mad(tail[i], tail[i + 1]) for i in range(len(tail) - 1)]
    if diffs:
        print("  尾部 %d 帧之间最大 MAD %.2f（≈0 说明是复制填充）" % (len(tail), max(diffs)))

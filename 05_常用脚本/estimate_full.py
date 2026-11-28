#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""全片生成耗时估算：对比三种分段策略
   账本模型：total = 82.7 + 步数 × 20.53 × (length/22)^1.770
   注意：指数 1.770 是在 22/39/73 帧上拟合的，外推到 150+ 帧不可靠，
        但方向正确——长片段代价急剧上升。
"""
import sys, math
sys.stdout.reconfigure(encoding="utf-8")

INTER, K22, EXP = 82.7, 20.53, 1.770
STEPS = 20

def est(length, steps=STEPS):
    k = K22 * (length / 22.0) ** EXP
    return INTER + steps * k

def legal(count):
    """最小的 17k+5 合法 length"""
    for k in range(0, 400):
        v = 17 * k + 5
        if v >= count:
            return v
    return None

# 用户标记的镜头边界（已含修正：f1180→f1181，f1800，f1844；f1991 待定用 f1996）
MARKS = [28, 75, 122, 175, 191, 214, 231, 601, 661, 742, 791, 813, 845,
         991, 1180, 1331, 1372, 1392, 1422, 1572, 1751, 1800, 1844, 1900,
         1941, 1996, 2039, 2156]

shots = []
prev = -1
for e in MARKS:
    s = prev + 1
    shots.append((s, e, e - s + 1))
    prev = e

print("=" * 96)
print("单帧成本随 length 的变化（这是关键）")
print("=" * 96)
print("%-8s %10s %12s %12s" % ("length", "总耗时s", "总耗时h", "每帧s"))
for L in (22, 39, 56, 73, 90, 107, 124, 158, 192):
    t = est(L)
    print("%-8d %10.0f %12.2f %12.1f" % (L, t, t / 3600, t / L))

print("\n" + "=" * 96)
print("方案 A：每镜头单段（不切分）—— 现状")
print("=" * 96)
print("%-4s %-14s %6s %8s %10s %10s" % ("#", "帧区间", "帧数", "length", "耗时h", "每帧s"))
totalA = 0
for n, (s, e, cnt) in enumerate(shots, 1):
    L = legal(cnt)
    t = est(L)
    totalA += t
    flag = "  <<< 超长" if L > 124 else ""
    print("%-4d f%-5d-f%-5d %6d %8d %10.2f %10.1f%s"
          % (n, s, e, cnt, L, t / 3600, t / cnt, flag))
print("\n  合计 %.1f 小时（%.1f 天）" % (totalA / 3600, totalA / 86400))

print("\n" + "=" * 96)
print("方案 B：长镜头内部切分，每段目标 ≤56 length（约 47 真实帧）")
print("=" * 96)
CAP_REAL = 47
totalB = 0
nseg = 0
for n, (s, e, cnt) in enumerate(shots, 1):
    if cnt <= CAP_REAL:
        L = legal(cnt)
        t = est(L)
        totalB += t
        nseg += 1
        print("%-4d f%-5d-f%-5d %6d  %2d段  L%-4d %.2fh"
              % (n, s, e, cnt, 1, L, t / 3600))
    else:
        parts = math.ceil(cnt / CAP_REAL)
        base = cnt // parts
        rem = cnt % parts
        ts = 0
        detail = []
        for k in range(parts):
            c = base + (1 if k < rem else 0)
            L = legal(c)
            t = est(L)
            ts += t
            detail.append("L%d" % L)
        nseg += parts
        totalB += ts
        print("%-4d f%-5d-f%-5d %6d  %2d段  %-12s %.2fh"
              % (n, s, e, cnt, parts, "/".join(detail), ts / 3600))
print("\n  合计 %.1f 小时（%.1f 天）  总段数 %d" % (totalB / 3600, totalB / 86400, nseg))

print("\n" + "=" * 96)
print("方案 C：按 39 length（约 39 真实帧）统一切分 —— 最快但接缝最多")
print("=" * 96)
CAP_REAL_C = 39
totalC = 0
nsegC = 0
for n, (s, e, cnt) in enumerate(shots, 1):
    parts = max(1, math.ceil(cnt / CAP_REAL_C))
    base = cnt // parts
    rem = cnt % parts
    ts = 0
    for k in range(parts):
        c = base + (1 if k < rem else 0)
        ts += est(legal(c))
    nsegC += parts
    totalC += ts
print("  合计 %.1f 小时（%.1f 天）  总段数 %d 段" % (totalC / 3600, totalC / 86400, nsegC))

print("\n" + "=" * 96)
print("对比")
print("=" * 96)
print("  方案 A 不切分     %6.1f 小时   %3d 段   长片段多，风险高" % (totalA / 3600, len(shots)))
print("  方案 B ≤56        %6.1f 小时   %3d 段   平衡" % (totalB / 3600, nseg))
print("  方案 C ≤39        %6.1f 小时   %3d 段   最快但接缝最多" % (totalC / 3600, nsegC))
print()
print("  参考：已完成的 S1+S2 用了 2 段，约 1.0 小时")
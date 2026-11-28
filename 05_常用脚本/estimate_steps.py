#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""按「长镜头内部切分」+ 不同步数，重算全片耗时
   步数候选：8 / 12 / 16 / 20
   步数对耗时的影响：账本拟合显示 s/步 与步数近似线性（固定开销不变）
       总耗时 = 82.7 + 步数 × k(length)
   质量参考（22帧 22/39 实测）：
       4步  163s  锐度138
       8步  223s  锐度232（T6，效率最优）
       12步 337s  锐度253（T2b，锐度最高但无腮红）
       20步 490s  锐度194（T3，用户判定画质第一，有腮红）
       32步 875s  B5 转身段，用户认可
"""
import sys, math
sys.stdout.reconfigure(encoding="utf-8")

INTER, K22, EXP = 82.7, 20.53, 1.770
CAP_REAL = 47      # 每段最多 47 真实帧 → length 56

def legal(count):
    for k in range(0, 500):
        v = 17 * k + 5
        if v >= count:
            return v
    return None

def est(length, steps):
    k = K22 * (length / 22.0) ** EXP
    return INTER + steps * k

MARKS = [28, 75, 122, 175, 191, 214, 231, 601, 661, 742, 791, 813, 845,
         991, 1180, 1331, 1372, 1392, 1422, 1572, 1751, 1800, 1844, 1900,
         1941, 1996, 2039, 2156]

shots = []
prev = -1
for e in MARKS:
    s = prev + 1
    shots.append((s, e, e - s + 1))
    prev = e

# 切分方案 B：每段 ≤47 真实帧
plan = []   # [(镜头号, 起始, 结束, 真实帧数, length)]
for n, (s, e, cnt) in enumerate(shots, 1):
    parts = max(1, math.ceil(cnt / CAP_REAL))
    base = cnt // parts
    rem = cnt % parts
    cur = s
    for k in range(parts):
        c = base + (1 if k < rem else 0)
        plan.append((n, cur, cur + c - 1, c, legal(c)))
        cur += c

print("=" * 100)
print("切分方案：长镜头内部切分，每段 ≤47 真实帧（length ≤56）")
print("=" * 100)
print("  总段数 %d" % len(plan))
from collections import Counter
lc = Counter(p[4] for p in plan)
print("  length 分布：%s" % dict(sorted(lc.items())))

print("\n" + "=" * 100)
print("各步数下的全片总耗时")
print("=" * 100)
print("%-8s %14s %12s %10s %14s" % ("步数", "总耗时(小时)", "总耗时(天)", "单帧均s", "vs 20步"))
base20 = sum(est(p[4], 20) for p in plan)
rows = []
for steps in (8, 10, 12, 14, 16, 20):
    tot = sum(est(p[4], steps) for p in plan)
    rows.append((steps, tot))
    print("%-8d %14.1f %12.2f %10.1f %13.0f%%"
          % (steps, tot / 3600, tot / 86400, tot / 2157, (1 - tot / base20) * 100))

print("\n" + "=" * 100)
print("按质量候选对照")
print("=" * 100)
REF = {
    8:  "T6 效率最优（锐度232）",
    12: "T2b 锐度最高但无腮红（253）",
    20: "T3 用户判定画质第一，有腮红（194）",
}
for steps, tot in rows:
    if steps in REF:
        print("  %2d 步  %6.1f 小时   %s" % (steps, tot / 3600, REF[steps]))

print("\n" + "=" * 100)
print("分段明细（20 步 vs 8 步）")
print("=" * 100)
print("%-4s %-14s %6s %7s %10s %10s" % ("镜头", "帧区间", "帧数", "length", "20步h", "8步h"))
for n, s, e, c, L in plan:
    print("%-4d f%-5d-f%-5d %6d %7d %10.2f %10.2f"
          % (n, s, e, c, L, est(L, 20) / 3600, est(L, 8) / 3600))

print("\n" + "=" * 100)
print("结论")
print("=" * 100)
t8 = sum(est(p[4], 8) for p in plan)
t12 = sum(est(p[4], 12) for p in plan)
t20 = sum(est(p[4], 20) for p in plan)
print("  8 步：  %.1f 小时（%.1f 天）  ← 最快" % (t8 / 3600, t8 / 86400))
print("  12 步： %.1f 小时（%.1f 天）" % (t12 / 3600, t12 / 86400))
print("  20 步： %.1f 小时（%.1f 天）  ← 当前" % (t20 / 3600, t20 / 86400))
print()
print("  8 步比 20 步省 %.1f 小时（%.0f%%）" % ((t20 - t8) / 3600, (1 - t8 / t20) * 100))
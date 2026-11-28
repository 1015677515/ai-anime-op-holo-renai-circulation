# -*- coding: utf-8 -*-
"""8 步 + 8step LoRA @1.0 + fp16 VAE 的全片耗时估算
   数据依据：T6（22帧/8步/8step LoRA@1.0/int8 VAE = 223s）
   与 LoRA 0.0 + 20 步的对比
"""
import sys, math
sys.stdout.reconfigure(encoding="utf-8")

INTER, K22, EXP = 82.7, 20.53, 1.770
CAP_REAL = 47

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

plan = []
for n, (s, e, cnt) in enumerate(shots, 1):
    parts = max(1, math.ceil(cnt / CAP_REAL))
    base = cnt // parts
    rem = cnt % parts
    cur = s
    for k in range(parts):
        c = base + (1 if k < rem else 0)
        plan.append((n, cur, cur + c - 1, c, legal(c)))
        cur += c

print("=" * 92)
print("配置对比：8步 + LoRA@1.0  vs  20步 + LoRA@0.0")
print("=" * 92)
print("%-28s %10s %10s %12s" % ("配置", "步数", "22帧实测s", "锐度(22帧)"))
print("%-28s %10d %10d %12s" % ("T6  8step LoRA@1.0 + int8", 8, 223, "232.14"))
print("%-28s %10d %10d %12s" % ("T2b 8step LoRA@1.0 + int8", 12, 337, "253.26"))
print("%-28s %10d %10d %12s" % ("T3  无LoRA + int8", 20, 490, "194.45"))
print("%-28s %10d %10s %12s" % ("B5  LoRA@0.0 + fp16", 32, 875, "你认可"))
print()
print("注意：T6/T2b/T3 用的是 int8 VAE，fp16 VAE 实测 ×1.009（可忽略）")

print("\n" + "=" * 92)
print("全片耗时（60 段，每段 ≤47 真实帧）")
print("=" * 92)
configs = [
    ("8步  + LoRA@1.0", 8),
    ("12步 + LoRA@1.0", 12),
    ("20步 + LoRA@0.0（当前）", 20),
]
base = None
for label, steps in configs:
    tot = sum(est(p[4], steps) for p in plan)
    if base is None:
        base = tot
    print("%-24s %8.1f 小时  %6.2f 天   单帧 %5.1f s   节省 %5.0f%%"
          % (label, tot / 3600, tot / 86400, tot / 2157, (1 - tot / base) * 100))

t8 = sum(est(p[4], 8) for p in plan)
print("\n  8步 vs 20步：省 %.1f 小时" % ((sum(est(p[4], 20) for p in plan) - t8) / 3600))

# 分段明细
print("\n" + "=" * 92)
print("8 步配置的分段明细（前 20 段）")
print("=" * 92)
print("%-4s %-16s %6s %7s %10s" % ("镜头", "帧区间", "帧数", "length", "8步预估s"))
for i, (n, s, e, c, L) in enumerate(plan[:20], 1):
    print("%-4d f%-5d-f%-5d %6d %7d %10.0f" % (n, s, e, c, L, est(L, 8)))

print("\n" + "=" * 92)
print("质量风险提示")
print("=" * 92)
print("""
  T6（8步 + LoRA@1.0）在 22 帧 22 步参数扫描里：
    锐度 232.14 —— 六组里第 3
    耗时 223s    —— 最快
    但当时你判定：T3（无LoRA 20步）画质更好，理由是「有腮红」

  T6 缺的是「腮红」这类低对比度柔和层次。
  如果全片用 8 步，风险是：
    · 皮肤层次变平，腮红可能消失
    · 细节（头发渐变、睫毛）不如 20 步
  但换来的是 10.9 小时 vs 25.1 小时。

  关键点：T6 的 8 步是「LoRA@1.0」，LoRA 专门为 8 步蒸馏过。
  所以 8 步 + LoRA@1.0 是有效组合，不是硬压步数。
""")
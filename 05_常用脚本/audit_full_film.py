# -*- coding: utf-8 -*-
"""全片完整性核查：按镜头号排序，检查帧区间是否连续、有无缺口/重叠
   规则：镜头名为 S<编号>_f<起>-f<止>_<帧数>帧
        只取主片（排除 a/b 分片与旧版目录）
"""
import os, re, sys, glob
sys.stdout.reconfigure(encoding="utf-8")
import av

DIR = r"A:\大肥鱼工作区\生成视频测试\成品镜头"

# 手工排除：分片（S10a/S14a/S15a/S16a/S20a/S21a/S22a）、参考源、旧版
SKIP_PAT = re.compile(r"^(S\d+[a-z]|\u604b\u7231\u5faa\u73af)")

items = []
for p in sorted(glob.glob(os.path.join(DIR, "*.mp4"))):
    name = os.path.basename(p)
    if SKIP_PAT.match(name):
        continue
    m = re.match(r"^S(\d+(?:b\d+)?)_f(\d+)-f(\d+)_(\d+)", name)
    if not m:
        print("[跳过 无法解析] %s" % name)
        continue
    tag = m.group(1)
    f0, f1, declared = int(m.group(2)), int(m.group(3)), int(m.group(4))
    items.append([tag, f0, f1, declared, p])


def count_frames(p):
    c = av.open(p)
    n = sum(1 for _ in c.decode(video=0))
    c.close()
    return n


def sort_key(x):
    t = x[0]
    m = re.match(r"(\d+)(?:b(\d+))?", t)
    return (int(m.group(1)), int(m.group(2) or 0))


items.sort(key=sort_key)

print("=" * 96)
print("%-6s %-13s %6s %6s %6s  %s" % ("镜头", "区间", "名声明", "区间长", "实际", "判定"))
print("-" * 96)
bad = []
total = 0
for tag, f0, f1, declared, p in items:
    actual = count_frames(p)
    span = f1 - f0 + 1
    flags = []
    if declared != span:
        flags.append("名≠区间")
    if actual != span:
        flags.append("实际≠区间")
    verdict = "OK" if not flags else " / ".join(flags)
    if flags:
        bad.append((tag, f0, f1, declared, span, actual, os.path.basename(p)))
    print("%-6s f%-5d-f%-5d %6d %6d %6d  %s"
          % ("S" + tag, f0, f1, declared, span, actual, verdict))
    total += span

print("-" * 96)
print("镜头数 %d   区间总长 %d 帧（%.2f 秒 @24fps）" % (len(items), total, total / 24))

# 连续性检查
print("\n=== 区间连续性 ===")
gaps = []
prev_end = -1
prev_tag = None
for tag, f0, f1, declared, p in items:
    if prev_end >= 0:
        if f0 != prev_end + 1:
            gaps.append((prev_tag, prev_end, tag, f0))
    prev_end = f1
    prev_tag = tag
if gaps:
    for a_tag, a_end, b_tag, b_start in gaps:
        delta = b_start - a_end - 1
        kind = "缺口 %d 帧" % delta if delta > 0 else "重叠 %d 帧" % (-delta)
        print("  [问题] S%s 结束于 f%d → S%s 起于 f%d   %s" % (a_tag, a_end, b_tag, b_start, kind))
else:
    print("  全部连续，无缺口无重叠 ✓")

print("\n=== 帧数不符明细 ===")
if not bad:
    print("  无")
for tag, f0, f1, declared, span, actual, name in bad:
    print("  S%-6s 名声明 %d  区间长 %d  实际 %d   多出 %d" %
          (tag, declared, span, actual, actual - span))
    print("         %s" % name)

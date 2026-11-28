# -*- coding: utf-8 -*-
"""二采 v3 提示词 vs 一采定稿：逐项比对

检查维度
  1) 结构：六段式是否齐全、段序是否正确
  2) 二采语境：replaced by / is not / partially_preserved 原角色残留
  3) 否定语：no / not / without / never / none（cfg=1.0 会被反向强化）
  4) 内容一致性：时间码清单、RGB 值清单、阶段数
  5) 参考图与段名映射
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
PD = r"A:\大肥鱼工作区\生成视频测试\_analysis\prompts"
AD = r"A:\大肥鱼工作区\生成视频测试\_analysis"

# 二采 v3 文件  →  一采定稿文件
PAIRS = [
    ("S9_v3.txt",     "prompt_S9.txt"),          # 记录里的全文，另存
    ("S10a_v3.txt",   "prompt_S10a_v12.txt"),
    ("S10b_v3.txt",   None),
    ("S11_v3.txt",    "prompt_S11_v3.txt"),
    ("S12_v3.txt",    None),
    ("S13_v3.txt",    "prompt_S13_v2.txt"),
    ("S14a_v3.txt",   "prompt_S14a.txt"),
    ("S14b_v3.txt",   "prompt_S14b.txt"),
    ("S15_v3.txt",    "prompt_S15a_v16.txt"),
    ("S16_v3.txt",    "prompt_S16b7_replaced.txt"),
    ("S17_v3.txt",    "prompt_S17b.txt"),
    ("S18_v3.txt",    "prompt_S18c.txt"),
    ("S19_v3.txt",    "prompt_S19.txt"),
    ("S20_v3.txt",    "prompt_S20e.txt"),
    ("S21_v3.txt",    "prompt_S21b.txt"),
    ("S22_v3.txt",    "prompt_S22d.txt"),
    ("S23_v3.txt",    "prompt_S23.txt"),
    ("S24_v3.txt",    "prompt_S24d.txt"),
    ("S25a_v3.txt",   "prompt_S25a3.txt"),
    ("S25b2_v3.txt",  "prompt_S25b2.txt"),
]

SECTIONS = ["subject_definitions", "summary", "retention_analysis",
            "detailed_description", "overall_soundscape", "non_diegetic_music"]

NEG = re.compile(r"\b(no|not|without|never|none)\b", re.I)
TC = re.compile(r"\d{2}:\d{2}\.\d{3}")
RGB = re.compile(r"RGB\s+(\d{1,3})\s+(\d{1,3})\s+(\d{1,3})")


def load(p):
    return io.open(p, encoding="utf-8").read() if os.path.isfile(p) else None


def sections_ok(s):
    idx = []
    for name in SECTIONS:
        m = re.search(r"^%s:" % name, s, re.M)
        idx.append(m.start() if m else -1)
    present = [i >= 0 for i in idx]
    ordered = all(idx[i] < idx[i + 1] for i in range(len(idx) - 1)
                  if idx[i] >= 0 and idx[i + 1] >= 0)
    return sum(present), present, ordered


print("=" * 104)
print("%-14s %6s %6s %5s %5s %6s %6s %6s" %
      ("提示词", "字符", "段数", "否定", "替换", "一采TC", "二采TC", "TC一致"))
print("=" * 104)

issues = []
for v3, ref in PAIRS:
    p = os.path.join(PD, v3)
    s = load(p)
    if s is None:
        print("%-14s 文件缺失" % v3)
        issues.append((v3, "文件缺失"))
        continue
    nsec, present, ordered = sections_ok(s)
    negs = NEG.findall(s)
    repl = len(re.findall(r"replaced\s+by", s, re.I))
    partial = len(re.findall(r"partially_preserved", s, re.I))
    tc = TC.findall(s)
    tc_uniq = sorted(set(tc))

    r = load(os.path.join(AD, ref)) if ref else None
    r_tc = sorted(set(TC.findall(r))) if r else []
    tc_same = (tc_uniq == r_tc) if (r and tc_uniq) else None

    print("%-14s %6d %6d %5d %5d %6d %6d %6s" %
          (v3.replace("_v3.txt", ""), len(s), nsec, len(negs), repl,
           len(r_tc), len(tc_uniq),
           "—" if tc_same is None else ("✓" if tc_same else "✗")))

    if nsec != 6:
        issues.append((v3, "六段式不全 %d/6 %s" % (nsec, present)))
    if not ordered:
        issues.append((v3, "段落顺序错乱"))
    if negs:
        issues.append((v3, "否定语 %d: %s" % (len(negs), set(negs))))
    if repl:
        issues.append((v3, "残留 replaced by ×%d" % repl))
    if partial:
        issues.append((v3, "残留 partially_preserved ×%d" % partial))
    if tc_same is False:
        issues.append((v3, "时间码与一采不一致 一采%d处/二采%d处"
                       % (len(r_tc), len(tc_uniq))))

print("=" * 104)
print()

# 逐段详细差异
print("【逐段细查】")
for v3, ref in PAIRS:
    s = load(os.path.join(PD, v3))
    if s is None:
        continue
    r = load(os.path.join(AD, ref)) if ref else None
    name = v3.replace("_v3.txt", "")
    note = []
    if r:
        # RGB 对比
        a = set(tuple(map(int, m)) for m in RGB.findall(s))
        b = set(tuple(map(int, m)) for m in RGB.findall(r))
        lost = b - a
        added = a - b
        if lost:
            note.append("丢失一采RGB %d 组: %s" % (len(lost), sorted(lost)[:4]))
        if added:
            note.append("新增RGB %d 组" % len(added))
        # Picture 引用
        pv = sorted(set(re.findall(r"<Picture\s+(\d)>", s)))
        pr = sorted(set(re.findall(r"<Picture\s+(\d)>", r)))
        if pv != pr:
            note.append("Picture 一采%s → 二采%s" % (pr or "无", pv or "无"))
        # 关键短语保留率（粗查）
        words = re.findall(r"[a-z]{5,}", r.lower())
        if words:
            hit = sum(1 for w in set(words) if w in s.lower())
            rate = hit / len(set(words)) * 100
            note.append("词汇覆盖 %.0f%%" % rate)
    print("  %-7s %s" % (name, "；".join(note) if note else "（无对比）"))

print()
print("=" * 104)
if issues:
    print("【发现 %d 个问题】" % len(issues))
    for v, why in issues:
        print("  %-14s %s" % (v, why))
else:
    print("【未发现结构性问题】")
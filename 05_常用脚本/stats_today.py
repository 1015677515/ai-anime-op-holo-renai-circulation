# -*- coding: utf-8 -*-
"""统计今天各任务的计划 vs 实际用时"""
import os, sys, re, glob
sys.stdout.reconfigure(encoding="utf-8")

LOGS = [r"A:\MiniMaxH3\_logs\comfy_0920_err.log",
        r"A:\MiniMaxH3\_logs\comfy_1049_err.log",
        r"A:\MiniMaxH3\_logs\comfy_1247_err.log",
        r"A:\MiniMaxH3\_logs\comfy_1417_err.log",
        r"A:\MiniMaxH3\_logs\comfy_1457_err.log",
        r"A:\MiniMaxH3\_logs\comfy_1655_err.log"]

print("=== 从日志提取每次任务的步数字段 ===")
for L in LOGS:
    if not os.path.exists(L):
        continue
    try:
        with open(L, "rb") as f:
            f.seek(0, 2)
            sz = f.tell()
            f.seek(max(0, sz - 200000))
            data = f.read().decode("utf-8", "ignore").replace("\r", "")
    except Exception:
        continue
    name = os.path.basename(L).replace("_err.log", "")
    ms = re.findall(r"(\d)/8 \[(\d+:\d+)<([\d:]+), *([\d.]+)s/it\]", data)
    if not ms:
        print("%-12s  无完整步数记录" % name)
        continue
    # 按时间线分段：8/8 出现处为一次任务结束
    finals = [m for m in ms if m[0] == "8"]
    print("%-12s  最后一次 8/8: 已用 %s, %s s/步" % (name, finals[-1][1], finals[-1][3]))

print("\n" + "=" * 74)
print("=== 2026-11-18 今日任务对照（手工整理）===")
print("=" * 74)
rows = [
    ("S15-107 v1(2/2)", "90帧", "19分", "55.6分", "+36.6分", "2/2 后段显存交换"),
    ("S15-107 v3", "107帧", "45分", "卡死(11分判)", "—", "缓存污染"),
    ("S15b(90f)", "90帧", "19分", "36.1分", "+17.1分", "正常"),
    ("S15c v1", "90帧", "19分", "36.1分", "+17.1分", "正常"),
    ("S15c v2", "90帧", "19分", "32.7分", "+13.7分", "正常"),
    ("S15d(106f)", "107帧", "45分", "47.8分", "+2.8分", "正常"),
    ("S15e v1", "90帧", "36分", "卡死(30分)", "—", "轮询导致"),
    ("S15e v2", "90帧", "36分", "30.7分", "-5.3分", "零轮询，最快"),
    ("S16a(89f)", "90帧", "36分", "28.3分", "-7.7分", "零轮询，最快"),
]
print("%-18s %-8s %-8s %-10s %-9s %s" % ("任务", "规模", "计划", "实际", "偏差", "备注"))
print("-" * 74)
for r in rows:
    print("%-18s %-8s %-8s %-10s %-9s %s" % r)

print("\n" + "=" * 74)
print("=== 关键结论 ===")
print("=" * 74)
print("""
1) 零轮询后，length 90 的实际耗时 28-31 分钟，比计划的 36 分钟快 5-8 分钟
   → 计划值应改为 30 分钟（含初始化）

2) length 107 的耗时 47.8 分钟，与计划 45 分钟接近（+2.8）

3) 2/2 比 4/4 慢 25%（55.6 vs 44.6），且后段有显存交换风险

4) 轮询导致的「卡死」浪费了约 70 分钟（S15e v1 30分 + S15-107 v3 11分 + 其他）
""")
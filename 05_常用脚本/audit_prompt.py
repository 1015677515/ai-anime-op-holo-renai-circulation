# -*- coding: utf-8 -*-
"""prompt 通用自审（S14a）"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")

BASE = r"A:\大肥鱼工作区\生成视频测试\_analysis"
F = os.path.join(BASE, sys.argv[1] if len(sys.argv) > 1 else "prompt_S14a.txt")
s = io.open(F, encoding="utf-8").read()
low = s.lower()
ok = True


def chk(cond, msg):
    global ok
    print(("  [OK]   " if cond else "  [FAIL] ") + msg)
    if not cond:
        ok = False


print("=== 1. 结构 ===")
for fld in ["subject_definitions:", "summary:", "retention_analysis:", "detailed_description:",
            "overall_soundscape: N/A", "non_diegetic_music: N/A"]:
    chk(fld in s, "存在 %s" % fld)

print("\n=== 2. retention 标记 ===")
marks = re.findall(r":\s*(fully_preserved|partially_preserved|attribute_transfer|weak_reference)", s)
print("  标记:", marks)
chk(len(marks) >= 3, "至少 3 条")

print("\n=== 3. 否定词 ===")
BAD = ["no sky", "no moon", "no text", "no kana", "no pink", "not green",
       "no books", "no window", "no bands", "without text"]
bad = [x for x in BAD if x in low]
print("  画面元素类否定:", bad if bad else "无")
chk(not bad, "无画面元素类否定词")
for x in ["no motion blur", "no trailing smear"]:
    chk(x in low, "收口句含 %s" % x)

print("\n=== 4. 时间码 ===")
tc = sorted(set(re.findall(r"00:0\d\.\d{3}", s)))
print("  出现:", tc)
chk("00:03.708" in s, "89/24 = 3.708（按真帧算）")
chk("00:03.750" not in s, "没有误用 90/24")

print("\n=== 5. 关键元素 ===")
for kw, why in [("pale yellow desk", "书桌"),
                ("pink desk lamp", "台灯"),
                ("pale pink curtains", "窗帘"),
                ("pale mint green", "绿色带"),
                ("static distant wide shot", "远景固定"),
                ("drift", "色条飘动")]:
    chk(kw in low, "%s —— %s" % (kw, why))

print("\n=== 6. 相机表态 ===")
for x in ["does not pan", "does not tilt", "does not zoom", "does not roll"]:
    chk(x in low, x)

print("\n=== 7. 词数 ===")
m = re.search(r"detailed_description:\s*(.*?)\n\s*overall_soundscape:", s, re.S)
dd = m.group(1)
print("  dd 词数:", len(dd.split()), " 全文:", len(s.split()))

print("\n结论:", "全部通过" if ok else "有未通过项")
sys.exit(0 if ok else 1)
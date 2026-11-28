# -*- coding: utf-8 -*-
"""全片拼接：按原片帧区间精确裁切，拼成 2157 帧完整片
   覆盖方案：
     S1   f0-f28      29    S2  f29-f75     47    S3  f76-f122   47
     S4   f123-f175   53    S5  f176-f191   16    S6  f192-f214  23
     S7   f215-f231   17    S8W f232-f601  370    S9  f602-f661  60
     S10a f662-f717   56    S10b f718-f742  25    S11 f743-f791  49
     S12  f792-f813   22    S13 f814-f845   32    S14a f846-f934 89
     S14b f935-f991   57    S15 f992-f1180 189    S16 f1181-f1331 151
     S17  f1332-f1372 41    S18 f1373-f1392 20    S19 f1393-f1422 30
     S20  f1423-f1572 150   S21 f1573-f1751 179   S22 f1752-f1941 190
     S23  f1942-f1991 50    S24 f1992-f2039 48    S25a f2040-f2084 45
     S25b2 f2085-f2156 72
   注意：S22a/S23/S24/S25a 实际帧数多于区间，按区间裁切尾部填充
"""
import os, sys, subprocess, json
sys.stdout.reconfigure(encoding="utf-8")
import av, numpy as np
from PIL import Image

DIR = r"A:\大肥鱼工作区\生成视频测试\成品镜头"
OUT = r"A:\大肥鱼工作区\生成视频测试\_analysis\out\恋爱循环_全片_2157帧_1344x768.mp4"
REPORT = r"A:\大肥鱼工作区\生成视频测试\_analysis\out\全片拼接报告.txt"

# (显示名, 文件名, f0, f1)
SEGMENTS = [
    ("S1",    "S1_f000-f028_29帧_1344x768.mp4",       0,    28),
    ("S2",    "S2_f029-f075_47帧_1344x768.mp4",       29,   75),
    ("S3",    "S3_f076-f122_47帧_1344x768.mp4",       76,   122),
    ("S4",    "S4_f123-f175_53帧_1344x768.mp4",       123,  175),
    ("S5",    "S5_f176-f191_16帧_1344x768.mp4",       176,  191),
    ("S6",    "S6_f192-f214_23帧_1344x768.mp4",       192,  214),
    ("S7",    "S7_f215-f231_17帧_1344x768.mp4",       215,  231),
    ("S8W",   "S8W_f232-f601_370帧_1344x768.mp4",     232,  601),
    ("S9",    "S9_f602-f661_60帧_1344x768.mp4",       602,  661),
    ("S10a",  "S10a_f662-f717_56帧_1344x768.mp4",     662,  717),
    ("S10b",  "S10b_f718-f742_25帧_1344x768.mp4",     718,  742),
    ("S11",   "S11_f743-f791_49帧_1344x768.mp4",      743,  791),
    ("S12",   "S12_f792-f813_22帧_1344x768.mp4",      792,  813),
    ("S13",   "S13_f814-f845_32帧_1344x768.mp4",      814,  845),
    ("S14a",  "S14a_f846-f934_89帧_1344x768.mp4",     846,  934),
    ("S14b",  "S14b_f935-f991_57帧_1344x768.mp4",     935,  991),
    ("S15",   "S15_f992-f1180_189帧_1344x768.mp4",    992,  1180),
    ("S16",   "S16_f1181-f1331_151帧_1344x768.mp4",   1181, 1331),
    ("S17",   "S17_f1332-f1372_41帧_1344x768.mp4",    1332, 1372),
    ("S18",   "S18_f1373-f1392_20帧_1344x768.mp4",    1373, 1392),
    ("S19",   "S19_f1393-f1422_30帧_1344x768.mp4",    1393, 1422),
    ("S20",   "S20_f1423-f1572_150帧_1344x768.mp4",   1423, 1572),
    ("S21",   "S21_f1573-f1751_179帧_1344x768.mp4",   1573, 1751),
    ("S22",   "S22_f1752-f1941_190帧_1344x768.mp4",   1752, 1941),
    ("S23",   "S23_f1942-f1991_50帧_1344x768.mp4",    1942, 1991),
    ("S24",   "S24_f1992-f2039_48帧_1344x768.mp4",    1992, 2039),
    ("S25a",  "S25a_f2040-f2084_45帧_1344x768.mp4",   2040, 2084),
    ("S25b2", "S25b2_f2085-f2156_72帧_1344x768.mp4",  2085, 2156),
]

TOTAL = 2157
log = []


def rd(p):
    c = av.open(p)
    fr = [f.to_ndarray(format="rgb24") for f in c.decode(video=0)]
    c.close()
    return fr


def mad(a, b):
    aa = np.array(Image.fromarray(a).resize((336, 192), Image.LANCZOS))
    bb = np.array(Image.fromarray(b).resize((336, 192), Image.LANCZOS))
    return float(np.abs(aa.astype(np.int16) - bb.astype(np.int16)).mean())


all_frames = []
seam_stats = []
prev_last = None
prev_tag = None

for tag, name, f0, f1 in SEGMENTS:
    p = os.path.join(DIR, name)
    if not os.path.exists(p):
        print("!! 缺文件 %s" % name)
        sys.exit(1)
    fr = rd(p)
    need = f1 - f0 + 1
    if len(fr) < need:
        print("!! %s 帧数不足：实际 %d，需要 %d" % (tag, len(fr), need))
        sys.exit(1)
    cut = fr[:need]                     # 尾部多余帧（填充）裁掉
    trimmed = len(fr) - need
    all_frames.extend(cut)
    line = "%-6s f%04d-f%04d  需 %3d  实际 %3d  裁掉 %2d" % (tag, f0, f1, need, len(fr), trimmed)
    print(line)
    log.append(line)

    if prev_last is not None:
        m = mad(prev_last, cut[0])
        seam_stats.append((prev_tag, tag, m))
        log.append("        接缝 %s→%s  MAD %.2f" % (prev_tag, tag, m))
    prev_last = cut[-1]
    prev_tag = tag

print("\n合计 %d 帧（应为 %d）%s" % (len(all_frames), TOTAL,
                                "✓" if len(all_frames) == TOTAL else "✗"))

c = av.open(OUT, mode="w")
s = c.add_stream("libx264", rate=24)
s.width, s.height = 1344, 768
s.pix_fmt = "yuv420p"
s.options = {"crf": "16", "preset": "medium"}
for k, a in enumerate(all_frames):
    f = av.VideoFrame.from_ndarray(a, format="rgb24")
    f.pts = k
    for pkt in s.encode(f):
        c.mux(pkt)
for pkt in s.encode():
    c.mux(pkt)
c.close()

FP = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffprobe.exe"
r = subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-count_frames",
                    "-show_entries", "stream=width,height,nb_read_frames,r_frame_rate",
                    "-of", "csv=p=0", OUT], capture_output=True, text=True)
size = os.path.getsize(OUT) / 1024 / 1024
print("\n成片 %s" % OUT)
print("     %s   %.1f MB" % (r.stdout.strip(), size))

print("\n=== 接缝 MAD（%d 个）===" % len(seam_stats))
ms = [m for _, _, m in seam_stats]
print("  均值 %.2f  中位 %.2f  最大 %.2f  最小 %.2f"
      % (np.mean(ms), np.median(ms), max(ms), min(ms)))
print("\n  按 MAD 从大到小：")
for a, b, m in sorted(seam_stats, key=lambda x: -x[2])[:10]:
    flag = "硬切" if m > 30 else ("注意" if m > 20 else "平滑")
    print("    %-6s → %-6s  MAD %5.2f   %s" % (a, b, m, flag))

with open(REPORT, "w", encoding="utf-8-sig", newline="\n") as f:
    f.write("全片拼接报告\n")
    f.write("成片：%s\n" % OUT)
    f.write("帧数：%d  规格：%s\n\n" % (len(all_frames), r.stdout.strip()))
    f.write("=== 分段 ===\n")
    for ln in log:
        f.write(ln + "\n")
    f.write("\n=== 接缝统计 ===\n")
    f.write("均值 %.2f  中位 %.2f  最大 %.2f  最小 %.2f\n"
            % (np.mean(ms), np.median(ms), max(ms), min(ms)))
    for a, b, m in seam_stats:
        f.write("%-6s → %-6s  MAD %5.2f  %s\n"
                % (a, b, m, "硬切" if m > 30 else ("注意" if m > 20 else "平滑")))
print("\n报告 %s" % REPORT)

# -*- coding: utf-8 -*-
"""路线 A 补帧：把成品镜头补到 17k+5 网格，供二采
   规则：向上取最近的 17k+5，末尾复制末帧填充
   输出到 _二采输入\，原文件不动
   同时生成映射表 _二采输入\_mesh_map.csv（原帧数 / 补齐后 / 需裁回量）
"""
import os, sys, re, glob, csv
sys.stdout.reconfigure(encoding="utf-8")
import av, numpy as np
from PIL import Image

SRC = r"A:\大肥鱼工作区\生成视频测试\成品镜头"
DST = r"A:\大肥鱼工作区\生成视频测试\_二采输入"
os.makedirs(DST, exist_ok=True)

# 排除分片（S16a/S20a/S22a 等，它们的区间被主片覆盖）
PICK = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8W", "S9", "S10a", "S10b",
        "S11", "S12", "S13", "S14a", "S14b", "S15", "S16", "S17", "S18", "S19",
        "S20", "S21", "S22", "S23", "S24", "S25a", "S25b2"]


def rd(p):
    c = av.open(p)
    fr = [f.to_ndarray(format="rgb24") for f in c.decode(video=0)]
    c.close()
    return fr


def wr(frames, path):
    c = av.open(path, mode="w")
    s = c.add_stream("libx264", rate=24)
    s.width, s.height = 1344, 768
    s.pix_fmt = "yuv420p"
    s.options = {"crf": "16", "preset": "medium"}
    for k, a in enumerate(frames):
        f = av.VideoFrame.from_ndarray(a, format="rgb24")
        f.pts = k
        for pkt in s.encode(f):
            c.mux(pkt)
    for pkt in s.encode():
        c.mux(pkt)
    c.close()


def grid_up(n):
    """向上取最近的 17k+5"""
    k = 1
    while 17 * k + 5 < n:
        k += 1
    return 17 * k + 5


rows = []
for tag in PICK:
    hits = [p for p in glob.glob(os.path.join(SRC, tag + "_f*.mp4"))
            if not re.search(r"_v\d+_|_保底版|_原始", os.path.basename(p))]
    if not hits:
        print("!! 找不到 %s" % tag); continue
    p = hits[0]
    name = os.path.basename(p)
    fr = rd(p)
    n = len(fr)
    g = grid_up(n)
    pad = g - n
    if pad == 0:
        out = fr
        print("%-8s %3d 帧  已在网格  直接复制" % (tag, n))
    else:
        out = fr + [fr[-1]] * pad
        print("%-8s %3d → %3d 帧  补 %2d 帧（复制末帧）" % (tag, n, g, pad))
    assert len(out) == g
    dst = os.path.join(DST, "%s_mesh%d.mp4" % (tag, g))
    wr(out, dst)
    rows.append((tag, name, n, g, pad, os.path.basename(dst)))

print("\n=== 汇总 ===")
tot_orig = sum(r[2] for r in rows)
tot_mesh = sum(r[3] for r in rows)
tot_pad = sum(r[4] for r in rows)
print("段数 %d   原总帧 %d   补齐后 %d   共补 %d 帧"
      % (len(rows), tot_orig, tot_mesh, tot_pad))

# CSV
csvp = os.path.join(DST, "_mesh_map.csv")
with open(csvp, "w", encoding="utf-8-sig", newline="\n") as f:
    w = csv.writer(f)
    w.writerow(["镜头", "原文件", "原帧数", "网格帧数", "补帧数", "二采输入文件"])
    for r in rows:
        w.writerow(r)
    w.writerow([])
    w.writerow(["合计", "", tot_orig, tot_mesh, tot_pad, ""])
print("映射表 -> %s" % csvp)

print("\n=== 需裁回的段（pad>0）===")
for tag, name, n, g, pad, dst in rows:
    if pad:
        print("  %-8s 二采输出 %3d 帧 → 裁掉尾部 %2d 帧 → %3d 帧" % (tag, g, pad, n))
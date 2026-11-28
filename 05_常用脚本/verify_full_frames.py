#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""验证全片抽帧 f4_0000 起与现有 231 帧 f000-f230 是否内容一致
   抽样比对：首、中、尾各取若干帧，算 MAD"""
import os
import numpy as np
from PIL import Image

DST = r"A:\大肥鱼工作区\生成视频测试\原片逐帧_1080p"
SMALL = (480, 270)

def load(name):
    p = os.path.join(DST, name)
    if not os.path.exists(p):
        return None
    return np.asarray(Image.open(p).convert("L").resize(SMALL), dtype=np.float32)

print("=" * 78)
print("一致性验证：f4_XXXX（全片） vs fXXX（现有 231 帧）")
print("=" * 78)
print("%-14s %-14s %10s" % ("现有帧", "全片帧", "MAD"))
bad = 0
for i in (0, 1, 2, 5, 10, 28, 29, 50, 75, 76, 100, 122, 150, 175, 191, 200, 213, 215, 230):
    a = load("f%03d.jpg" % i)
    b = load("f4_%04d.jpg" % i)
    if a is None or b is None:
        print("  f%-3d  %s" % (i, "缺失"))
        continue
    m = float(np.abs(a - b).mean())
    flag = "" if m < 3 else "  <<< 不一致"
    if m >= 3:
        bad += 1
    print("  f%-3d.jpg      f4_%04d.jpg   %10.3f%s" % (i, i, m, flag))

print("\n判定：%s" % ("全部一致，全片帧序与现有素材对齐" if bad == 0 else "有 %d 处不一致，需排查" % bad))

# 顺便确认全片帧数
alla = sorted(x for x in os.listdir(DST) if x.startswith("f4_"))
print("\n全片帧总数: %d" % len(alla))
print("首帧: %s   末帧: %s" % (alla[0], alla[-1]))
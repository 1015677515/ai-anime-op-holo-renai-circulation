# -*- coding: utf-8 -*-
"""全片拼接 + 音轨合成（28 段 → 2157 帧）

方案（依据交接手册 §9.5 与 §8.3）
  ① concat -c copy 拼接 28 段（零重编码，前提是规格一致）
  ② ffmpeg 贴音轨，音频提前 0.7 秒（用户定稿值）
     必须用 atrim + asetpts + apad，不能用 -itsoffset + -shortest
     —— 后者会把视频末尾截掉（实测 2157 → 2149 帧）

输入
  二采归档\<段>\<段>_*_1920x1088_crf16.mp4（28 段，均已 1920×1088/yuv420p/24fps）
  音频 _analysis\out\audio\renai_bilibili_p2.m4a

输出
  _analysis\out\恋爱循环_二采全片_1920x1088_2157帧.mp4        无音
  _analysis\out\恋爱循环_二采全片_1920x1088_2157帧_音频0.7s.mp4  含音
"""
import glob
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

FF = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffmpeg.exe"
FP = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffprobe.exe"
ROOT = r"A:\大肥鱼工作区\生成视频测试"
ARCH = os.path.join(ROOT, "二采归档")
OUT = os.path.join(ROOT, "_analysis", "out")
AUDIO = os.path.join(OUT, "audio", "renai_bilibili_p2.m4a")
TMP = os.path.join(OUT, "_join_tmp")

ORDER = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8W", "S9",
         "S10a", "S10b", "S11", "S12", "S13", "S14a", "S14b",
         "S15", "S16", "S17", "S18", "S19", "S20",
         "S21", "S22", "S23", "S24", "S25a", "S25b2"]

EXPECT_FRAMES = 2157
OFFSET = 0.7

OUT_VIDEO = os.path.join(OUT, "恋爱循环_二采全片_1920x1088_2157帧.mp4")
OUT_FINAL = os.path.join(OUT, "恋爱循环_二采全片_1920x1088_2157帧_音频0.7s.mp4")


def probe(p):
    r = subprocess.run([FP, "-v", "error", "-count_frames", "-select_streams", "v:0",
                        "-show_entries", "stream=nb_read_frames,width,height,pix_fmt,r_frame_rate",
                        "-of", "default=nw=1", p], capture_output=True, text=True)
    d = {}
    for l in r.stdout.splitlines():
        if "=" in l:
            k, v = l.split("=", 1)
            d[k] = v
    return d


# ── ① 核对 28 段 ──
print("=" * 70)
print("① 核对 28 段")
print("=" * 70)
files = []
total = 0
missing = []
for seg in ORDER:
    fs = [f for f in glob.glob(os.path.join(ARCH, seg, "*_1920x1088_crf16*.mp4"))
          if "原始直出" not in os.path.basename(f)]
    if not fs:
        missing.append(seg)
        print("  %-7s ❌ 缺" % seg)
        continue
    p = fs[0]
    d = probe(p)
    n = int(d.get("nb_read_frames", 0))
    spec = "%sx%s/%s/%s" % (d.get("width"), d.get("height"),
                            d.get("pix_fmt"), d.get("r_frame_rate"))
    ok = (d.get("width") == "1920" and d.get("height") == "1088"
          and d.get("pix_fmt") == "yuv420p" and d.get("r_frame_rate") == "24/1")
    print("  %-7s %4d 帧  %s  %s" % (seg, n, spec, "✓" if ok else "⚠ 规格不符"))
    files.append(p)
    total += n

if missing:
    sys.exit("缺段：%s" % ",".join(missing))

print()
print("  合计 %d 帧（预期 %d）" % (total, EXPECT_FRAMES))
if total != EXPECT_FRAMES:
    print("  ⚠ 帧数不符，仍然继续（可能是补帧策略差异）")

# ── ② concat -c copy 拼接 ──
print()
print("=" * 70)
print("② concat -c copy 拼接（零重编码）")
print("=" * 70)
os.makedirs(TMP, exist_ok=True)
lst = os.path.join(TMP, "list.txt")
with open(lst, "w", encoding="utf-8") as f:
    for p in files:
        f.write("file '%s'\n" % p.replace("\\", "/"))

cmd = [FF, "-y", "-hide_banner", "-loglevel", "error",
       "-f", "concat", "-safe", "0", "-i", lst,
       "-c", "copy", "-movflags", "+faststart", OUT_VIDEO]
r = subprocess.run(cmd, capture_output=True)
if r.returncode != 0:
    sys.exit("拼接失败：" + r.stderr.decode("utf-8", "ignore")[:500])

d = probe(OUT_VIDEO)
n_v = int(d.get("nb_read_frames", 0))
print("  输出 %s" % os.path.basename(OUT_VIDEO))
print("  %d 帧  %sx%s  %.2f MB"
      % (n_v, d.get("width"), d.get("height"), os.path.getsize(OUT_VIDEO) / 1048576))
if n_v != total:
    print("  ⚠ 拼接后帧数 %d ≠ 输入合计 %d" % (n_v, total))

# ── ③ 贴音轨 ──
print()
print("=" * 70)
print("③ 贴音轨（提前 %.1f 秒）" % OFFSET)
print("=" * 70)
if not os.path.isfile(AUDIO):
    sys.exit("找不到音频：%s" % AUDIO)

dur = n_v / 24.0
print("  视频时长 %.3f 秒" % dur)

cmd = [FF, "-y", "-hide_banner", "-loglevel", "error",
       "-i", AUDIO, "-i", OUT_VIDEO,
       "-map", "1:v:0", "-map", "0:a:0",
       "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
       "-af", "atrim=start=%.3f,asetpts=PTS-STARTPTS,apad" % OFFSET,
       "-t", "%.3f" % dur,
       "-movflags", "+faststart",
       OUT_FINAL]
r = subprocess.run(cmd, capture_output=True)
if r.returncode != 0:
    sys.exit("音轨合成失败：" + r.stderr.decode("utf-8", "ignore")[:500])

print("  输出 %s" % os.path.basename(OUT_FINAL))
print("  %.2f MB" % (os.path.getsize(OUT_FINAL) / 1048576))

# ── ④ 验证 ──
print()
print("=" * 70)
print("④ 验证")
print("=" * 70)
d1 = probe(OUT_FINAL)
print("  视频流 %d 帧  %sx%s" % (int(d1.get("nb_read_frames", 0)),
                                d1.get("width"), d1.get("height")))
r = subprocess.run([FP, "-v", "error", "-select_streams", "a:0",
                    "-show_entries", "stream=codec_name,channels,sample_rate,duration",
                    "-of", "default=nw=1", OUT_FINAL], capture_output=True, text=True)
print("  音频流：")
for l in r.stdout.splitlines():
    if l.strip():
        print("    " + l)

nv = int(d1.get("nb_read_frames", 0))
print()
if nv == EXPECT_FRAMES:
    print("  ✓ 帧数正确（%d）" % nv)
else:
    print("  ⚠ 帧数 %d，预期 %d" % (nv, EXPECT_FRAMES))
print()
print("完成。")
print("  无音版 %s" % OUT_VIDEO)
print("  含音版 %s" % OUT_FINAL)

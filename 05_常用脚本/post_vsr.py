# -*- coding: utf-8 -*-
"""二采后处理：RTX VSR 超分 → 裁尾回原帧数 → lanczos 缩回成品尺寸 → crf16

实测（S9 73 帧 1920x1088）：VSR 15.1 秒，编码 1.8 秒；
噪点 −16.8%，lap_var +5.1%，帧间 MAD 无变化（无闪烁）。

用法
  python post_vsr.py --in X.mp4 --out Y.mp4 --frames 60
  python post_vsr.py --in X.mp4 --out Y.mp4 --frames 25 --scale 2 --quality ULTRA
  --frames 省略 = 不裁尾
  --scale   VSR 超分倍数（默认 2，相对输入尺寸）
  --out-w/--out-h  成品尺寸（默认 1920x1088）
  --no-vsr  跳过 VSR，只裁尾+编码（对照用）
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time

import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
urllib.request.install_opener(
    urllib.request.build_opener(urllib.request.ProxyHandler({})))

API = "http://127.0.0.1:8189"
OUT = r"A:\MiniMaxH3\output"
INP = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input"
FF = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffmpeg.exe"
FP = r"A:\大肥鱼工作区\_tooling\ffmpeg\ffprobe.exe"

inp = out = None
frames = 0
quality = "ULTRA"
scale = 2
out_w, out_h = 1920, 1088
crf = 16.0
use_vsr = True
i = 1
while i < len(sys.argv):
    a = sys.argv[i]
    if a == "--in":
        i += 1; inp = sys.argv[i]
    elif a == "--out":
        i += 1; out = sys.argv[i]
    elif a == "--frames":
        i += 1; frames = int(sys.argv[i])
    elif a == "--quality":
        i += 1; quality = sys.argv[i]
    elif a == "--scale":
        i += 1; scale = int(sys.argv[i])
    elif a == "--out-w":
        i += 1; out_w = int(sys.argv[i])
    elif a == "--out-h":
        i += 1; out_h = int(sys.argv[i])
    elif a == "--crf":
        i += 1; crf = float(sys.argv[i])
    elif a == "--no-vsr":
        use_vsr = False
    i += 1

if not inp or not out:
    sys.exit("需要 --in 与 --out")
if not os.path.isfile(inp):
    sys.exit("找不到输入：" + inp)


def probe(p):
    """按 key=value 解析，避免 ffprobe 字段顺序不同导致的错位"""
    r = subprocess.run([FP, "-v", "error", "-count_frames", "-select_streams", "v:0",
                        "-show_entries", "stream=nb_read_frames,width,height",
                        "-of", "default=nw=1", p], capture_output=True, text=True)
    d = {}
    for line in r.stdout.strip().splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip()
    return (int(d.get("nb_read_frames", 0)), int(d.get("width", 0)), int(d.get("height", 0)))


src_frames, src_w, src_h = probe(inp)
if not (src_frames and src_w and src_h):
    sys.exit("探测失败（帧数/宽/高任一为 0）：%s" % inp)
print("输入 %s  %d 帧  %dx%d" % (os.path.basename(inp), src_frames, src_w, src_h))

if frames <= 0:
    frames = src_frames
if frames > src_frames:
    sys.exit("裁尾帧数 %d 大于输入帧数 %d" % (frames, src_frames))

mid = None
if use_vsr:
    name = "post_" + os.path.basename(inp)
    shutil.copy2(inp, os.path.join(INP, name))
    tag = "postvsr_" + os.path.splitext(os.path.basename(out))[0]
    wf = {
        "10": {"class_type": "LoadVideo", "inputs": {"file": name}},
        "11": {"class_type": "GetVideoComponents", "inputs": {"video": ["10", 0]}},
        "12": {"class_type": "RTXVideoSuperResolution",
               "inputs": {"images": ["11", 0],
                          "resize_type": "target dimensions",
                          "resize_type.width": src_w * scale,
                          "resize_type.height": src_h * scale,
                          "quality": quality, "strength": 1.0,
                          "image_encoding": "8-bit RGB"}},
        "21": {"class_type": "CreateVideo", "inputs": {"images": ["12", 0], "fps": 24.0}},
        "22": {"class_type": "SaveVideo",
               "inputs": {"video": ["21", 0], "filename_prefix": tag,
                          "format": "mp4", "format.codec": "h264",
                          "format.codec.encoding": "re-encode",
                          "format.codec.encoding.crf": 16.0}},
    }
    req = urllib.request.Request(API + "/prompt",
                                 data=json.dumps({"prompt": wf, "client_id": "postvsr"}).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as r:
        res = json.loads(r.read().decode())
    if res.get("node_errors"):
        sys.exit("节点错误: " + json.dumps(res["node_errors"], ensure_ascii=False)[:800])
    print("VSR 已提交 %s（%s，%dx%d → %dx%d）"
          % (res["prompt_id"], quality, src_w, src_h, src_w * scale, src_h * scale))
    while True:
        time.sleep(3)
        q = json.loads(urllib.request.urlopen(API + "/queue", timeout=15).read().decode())
        if not q.get("queue_running") and not q.get("queue_pending"):
            break
        if time.time() - t0 > 1800:
            sys.exit("VSR 超时")
    f = sorted(glob.glob(os.path.join(OUT, tag + "*.mp4")), key=os.path.getmtime)
    if not f:
        sys.exit("VSR 无输出")
    mid = f[-1]
    print("VSR 完成 %.1f 秒 -> %s" % (time.time() - t0, os.path.basename(mid)))

src = mid or inp
parts = []
if frames != src_frames:
    parts.append("trim=end_frame=%d" % frames)
    parts.append("setpts=PTS-STARTPTS")
if use_vsr:
    parts.append("scale=%d:%d:flags=lanczos" % (out_w, out_h))
vf = ",".join(parts)

os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
cmd = [FF, "-y", "-hide_banner", "-loglevel", "error", "-i", src]
if vf:
    cmd += ["-vf", vf]
cmd += ["-r", "24", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-an", out]
t1 = time.time()
r = subprocess.run(cmd, capture_output=True)
if r.returncode != 0:
    sys.exit("编码失败: " + r.stderr.decode("utf-8", "ignore")[:400])
n2, w2, h2 = probe(out)
print("编码 %.1f 秒 -> %s  %d 帧 %dx%d  %.2f MB"
      % (time.time() - t1, os.path.basename(out), n2, w2, h2,
         os.path.getsize(out) / 1048576))
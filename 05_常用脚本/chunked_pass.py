# -*- coding: utf-8 -*-
"""方案 D 验证：MMH3SplitUpscale（anchor=0）+ P050 sigma
   与 ks_second_pass.py 的区别：
     · 核心节点从 SamplerCustomAdvanced 换成 MMH3SplitUpscale（分块采样）
     · anchor_strength = 0.0（解除锁死，这是关键改动）
     · Upscaler2D 用 chunked（379 帧 single pass 会爆）
     · 加时间/空间分块参数节点

   用法：
     python chunked_pass.py S8W --sig "0.50,0.0" --tag D1step
     python chunked_pass.py S8W --sig "0.50,0.4571,..." --tag Dfull
"""
import os, sys, io, json, time, re, glob, shutil, subprocess, urllib.request, urllib.error

sys.stdout.reconfigure(encoding="utf-8")
API = "http://127.0.0.1:8189"
urllib.request.install_opener(
    urllib.request.build_opener(urllib.request.ProxyHandler({})))

ROOT = r"A:\大肥鱼工作区\生成视频测试"
MESH = os.path.join(ROOT, "_二采输入")
INP  = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input"

video_vae = "minimax_h3_video_vae_fp16.safetensors"
audio_vae = "minimax_h3_audio_vae_fp32.safetensors"
unet      = "minimax_h3_ref2va_pruned_w6a8.safetensors"
lora      = "minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors"
clip_name = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
upscaler  = "minimax_h3_latent_upscaler_2d_conv_v1_fp16.safetensors"

SEG = None
SIGMAS = "0.7, 0.64, 0.55, 0.43, 0.3, 0.17, 0.08, 0.02, 0.0"   # 默认配置（σ0.70 8 步；2026-11-24 定，不再用单步 0.50,0.0）
SCALE = 1.43
SHARP = 5
SEED = 42
CRF = 16.0
TAG = ""
# 分块参数
HEAD_CHUNKS = 4
FF_CHUNKS = 4
SEQ_THR = 4096
UP_CHUNK_FRAMES = 32      # upscaler 时间分块
SPLIT_CHUNK = 107         # 采样时间分块
TEMP_OVERLAP = 22
TILE = 512                # 空间分块（>107 帧用 512）
SEAM_DENOISE = 0.7
SEAM_POLISH = "off"      # off / auto / all（开启后每条缝重跑 steps 步）
ANCHOR = 0.0              # ★ 关键：0 = 不锁锚点

REF1 = None      # 第一张参考图（覆盖 REF_MAP），--ref1 指定
REF2 = None      # 第二张参考图（男主），--ref2 指定
i = 1
while i < len(sys.argv):
    a = sys.argv[i]
    if a == "--sig":        i += 1; SIGMAS = sys.argv[i]
    elif a == "--scale":    i += 1; SCALE = float(sys.argv[i])
    elif a == "--sharp":    i += 1; SHARP = int(sys.argv[i])
    elif a == "--seed":     i += 1; SEED = int(sys.argv[i])
    elif a == "--crf":      i += 1; CRF = float(sys.argv[i])
    elif a == "--head":     i += 1; HEAD_CHUNKS = int(sys.argv[i])
    elif a == "--ff":       i += 1; FF_CHUNKS = int(sys.argv[i])
    elif a == "--upchunk":  i += 1; UP_CHUNK_FRAMES = int(sys.argv[i])
    elif a == "--split":    i += 1; SPLIT_CHUNK = int(sys.argv[i])
    elif a == "--tile":     i += 1; TILE = int(sys.argv[i])
    elif a == "--anchor":   i += 1; ANCHOR = float(sys.argv[i])
    elif a == "--seam-polish": i += 1; SEAM_POLISH = sys.argv[i]
    elif a == "--seam-denoise": i += 1; SEAM_DENOISE = float(sys.argv[i])
    elif a == "--ref1":     i += 1; REF1 = sys.argv[i]
    elif a == "--ref2":     i += 1; REF2 = sys.argv[i]
    elif a == "--tag":      i += 1; TAG = sys.argv[i]
    elif not a.startswith("--"): SEG = a
    i += 1
if not SEG:
    sys.exit("需要段名，例如 S8W")

hits = glob.glob(os.path.join(MESH, "%s_mesh*.mp4" % SEG))
if not hits:
    sys.exit("找不到 %s 的 mesh" % SEG)
mesh = hits[0]
mesh_name = os.path.basename(mesh)
n_frames = int(re.search(r"_mesh(\d+)\.mp4$", mesh_name).group(1))

dst = os.path.join(INP, mesh_name)
if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(mesh):
    shutil.copy2(mesh, dst)

# 参考图：S1-S3 → horo_ref_01，其余 horo_pink
REF_MAP = {"S1": "horo_ref_01.png", "S2": "horo_ref_01.png", "S3": "horo_ref_01.png",
           "S9": "horo_casual_full.png", "S10a": "horo_casual_full.png",
           "S11": "horo_s11_ref.png", "S13": "horo_s11_ref.png",
           "S14": "horo_s11_ref.png",
           "S15": "horo_s15_green_v6.png", "S16": "horo_s16_red.png"}
ref_name = REF1 or REF_MAP.get(SEG, "horo_pink.png")
if not os.path.isfile(os.path.join(INP, ref_name)):
    sys.exit("参考图缺失: %s" % ref_name)

# prompt
pf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompts", "%s_v3.txt" % SEG)
if not os.path.isfile(pf):
    sys.exit("缺 prompt: %s" % pf)
PROMPT = io.open(pf, encoding="utf-8").read().strip()

_n = len([x for x in SIGMAS.split(",") if x.strip()]) - 1
tag = "ksD_%s_%dstep_%s" % (SEG, _n, TAG or "D")

WF = {
    "1":  {"class_type": "VAELoader", "inputs": {"vae_name": video_vae}},
    "2":  {"class_type": "VAELoader", "inputs": {"vae_name": audio_vae}},
    "10": {"class_type": "LoadVideo", "inputs": {"file": mesh_name}},
    "11": {"class_type": "EncodeVideoComponents",
           "inputs": {"video": ["10", 0], "vae": ["1", 0],
                      "width": 1344, "height": 768, "max_frames": 0,
                      "upscale_method": "lanczos", "keep_proportion": "stretch"}},
    # upscaler：379 帧必须 chunked
    "12": {"class_type": "MinimaxH3LatentUpscalerNode2D",
           "inputs": {"latent": ["11", 0], "model_name": upscaler,
                      "mode": "scale by multiplier", "mode.scale": SCALE,
                      "sharpness": SHARP, "align": 32,
                      "temporal_chunking": "chunked",
                      "temporal_chunking.chunk_frames": UP_CHUNK_FRAMES,
                      "force_unload": True, "device": "cuda", "precision": "fp16"}},
    "13": {"class_type": "WrapH3AV",
           "inputs": {"video_latent": ["12", 0], "audio_seconds": 0.0}},
    # 模型链
    "20": {"class_type": "UNETLoader",
           "inputs": {"unet_name": unet, "weight_dtype": "default"}},
    "21": {"class_type": "LoraLoaderModelOnly",
           "inputs": {"model": ["20", 0], "lora_name": lora, "strength_model": 1.0}},
    "22": {"class_type": "MiniMaxH3SigmaShift",
           "inputs": {"model": ["21", 0], "shift_video": 12.0, "shift_audio": 3.0}},
    "23": {"class_type": "MiniMaxLowVRAMAttention",
           "inputs": {"model": ["22", 0], "head_chunks": HEAD_CHUNKS}},
    "24": {"class_type": "MiniMaxChunkFeedForward",
           "inputs": {"model": ["23", 0], "chunks": FF_CHUNKS, "seq_threshold": SEQ_THR}},
    # CLIP + 参考图条件
    "30": {"class_type": "CLIPLoader",
           "inputs": {"clip_name": clip_name, "type": "minimax", "device": "default"}},
    "31": {"class_type": "LoadImage", "inputs": {"image": ref_name}},
    "32": {"class_type": "MiniMaxH3ReferenceToVideo",
           "inputs": {"clip": ["30", 0], "prompt": PROMPT,
                      "width": 1344, "height": 768, "length": n_frames,
                      "ref_image_size": "match",
                      "vae": ["1", 0], "audio_vae": ["2", 0],
                      "ref_images.ref_image_0": ["31", 0]}},
    # 第二张参考图（男主）—— 仅当 --ref2 指定时加入
    **({"33": {"class_type": "LoadImage", "inputs": {"image": REF2}}} if REF2 else {}),
    # 采样参数
    "40": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
    "41": {"class_type": "RandomNoise", "inputs": {"noise_seed": SEED}},
    "42": {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS}},
    # 分块参数
    "60": {"class_type": "MMH3TemporalSplitParamsV10",
           "inputs": {"chunk_frames": SPLIT_CHUNK,
                      "temporal_overlap_frames": TEMP_OVERLAP,
                      "anchor_strength": ANCHOR,
                      "motion_anchor_frames": "22",
                      "identity_anchor_frames": 24}},
    "61": {"class_type": "MMH3SpatialSplitParamsV10",
           "inputs": {"tile_width": TILE, "tile_height": TILE,
                      "overlap_ratio": 0.25, "fade_ratio": 0.5,
                      "min_tile_size": 256, "seam_denoise": SEAM_DENOISE}},
    # ★ 核心：分块采样（anchor=0 解除锁死）
    "50": {"class_type": "MMH3SplitUpscale",
           "inputs": {"model": ["24", 0], "conditioning": ["32", 0],
                      "latent": ["13", 0], "noise": ["41", 0],
                      "sampler": ["40", 0], "sigmas": ["42", 0],
                      "cfg": 1.0, "seam_polish": SEAM_POLISH, "color_match": True,
                      "temporal_split_param": ["60", 0],
                      "spatial_split_param": ["61", 0]}},
    "70": {"class_type": "VAEDecode",
           "inputs": {"samples": ["50", 0], "vae": ["1", 0]}},
    "71": {"class_type": "CreateVideo",
           "inputs": {"images": ["70", 0], "fps": 24.0}},
    "72": {"class_type": "SaveVideo",
           "inputs": {"video": ["71", 0], "filename_prefix": tag,
                      "format": "mp4", "format.codec": "h264",
                      "format.codec.encoding": "re-encode",
                      "format.codec.encoding.crff": CRF}},
}

if REF2:
    WF["32"]["inputs"]["ref_images.ref_image_1"] = ["33", 0]
# 修 key 拼写（crf）
WF["72"]["inputs"].pop("format.codec.encoding.crff", None)
WF["72"]["inputs"]["format.codec.encoding.crf"] = CRF

print("=" * 92)
print("方案 D · 分块采样（MMH3SplitUpscale, anchor=0）  %s  %d 帧" % (SEG, n_frames))
print("=" * 92)
print("  sigmas      %s  (%d 步)" % (SIGMAS, _n))
print("  ★anchor     %.3f  （0 = 不锁锚点，真正重绘）" % ANCHOR)
print("  时间分块    chunk_frames=%d  overlap=%d  → 约 %d 块"
      % (SPLIT_CHUNK, TEMP_OVERLAP, -(-n_frames // SPLIT_CHUNK)))
print("  空间分块    tile=%d  seam_denoise=%.2f  → 约 %d 块"
      % (TILE, SEAM_DENOISE, -(-1920 // TILE) * -(-1088 // TILE)))
print("  ★接缝修复   seam_polish=%s  （开启时每条缝额外跑 %d 步）"
      % (SEAM_POLISH, _n if SEAM_POLISH != "off" else 0))
print("  color_match True  temporal_overlap=%d"
      % TEMP_OVERLAP)
print("  upscaler    chunked / chunk_frames=%d" % UP_CHUNK_FRAMES)
print("  显存控制    head_chunks=%d  FFN chunks=%d  seq_thr=%d"
      % (HEAD_CHUNKS, FF_CHUNKS, SEQ_THR))
print("  sampler     euler / cfg 1.0 / seed %d" % SEED)
print("  参考图1     %s" % ref_name)
if REF2:
    print("  参考图2     %s" % REF2)
print("  prompt      prompts\\%s_v3.txt (%d 字符)" % (SEG, len(PROMPT)))
print()

def post(path, payload, timeout=180):
    req = urllib.request.Request(API + path, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read().decode("utf-8")
        return json.loads(b) if b.strip() else {}

def api_alive():
    try:
        with urllib.request.urlopen(API + "/queue", timeout=8) as r:
            r.read(64)
        return True
    except Exception as e:
        print("!! ComfyUI 未响应：%s" % str(e)[:150])
        return False

if not api_alive():
    sys.exit(2)

t0 = time.time()
try:
    res = post("/prompt", {"prompt": WF, "client_id": "chunkedD"})
except (urllib.error.HTTPError, urllib.error.URLError, ConnectionError, OSError) as e:
    body = ""
    try: body = e.read().decode("utf-8")[:1500]
    except Exception: body = str(e)[:400]
    print("!! 提交失败：%s" % type(e).__name__)
    print(body)
    sys.exit(2)

if res.get("node_errors"):
    print("!! 节点错误:")
    print(json.dumps(res["node_errors"], ensure_ascii=False, indent=2)[:2000])
    sys.exit(1)

pid = res.get("prompt_id")
print("已提交", pid)

_n_time = -(-n_frames // SPLIT_CHUNK)
_cols = -(-1920 // TILE)
_rows = -(-1088 // TILE)
_n_space = _cols * _rows
_n_blocks = _n_time * _n_space
# 接缝数：W 缝=(cols-1)×rows，H 缝=(rows-1)×cols，每时间块一组
_n_seams = _n_time * ((_cols - 1) * _rows + (_rows - 1) * _cols)
_seam_steps = _n * _n_seams if SEAM_POLISH != "off" else 0
_base = 150 + 2.5 * n_frames   # 编码(≈0.6s/帧) + 解码(≈1.6s/帧) + 放大
# 每步约 45 秒（含块内模型重载摊销）
_timeout = int((_base + (_n * _n_blocks + _seam_steps) * 90) * 1.3)
print("超时上限 %d 秒（%.1f 小时）  %d 帧 / %d 步 / %d 块(%d时间×%d空间) / %d 条缝×%d步"
      % (_timeout, _timeout/3600, n_frames, _n, _n_blocks, _n_time, _n_space,
         _n_seams, _n if SEAM_POLISH != "off" else 0))
print("超时上限 %d 秒（%d 帧 / %d 步）" % (_timeout, n_frames, _n))

peak = 0
ok = False
err = None
while True:
    time.sleep(8)
    el = time.time() - t0
    try:
        g = subprocess.run(["nvidia-smi", "--query-gpu=memory.used",
                            "--format=csv,noheader,nounits"],
                           capture_output=True, text=True).stdout.strip()
        if g.isdigit():
            peak = max(peak, int(g))
    except Exception:
        pass
    # 用 history 判断完成（能拿到错误）
    try:
        h = json.loads(urllib.request.urlopen(API + "/history/" + pid, timeout=15).read().decode())
        if pid in h:
            st = h[pid].get("status", {})
            if st.get("status_str") == "error":
                err = st
                ok = False
                break
            if st.get("completed"):
                ok = True
                break
    except Exception:
        pass
    if int(el) % 60 < 8:
        print("   … %.0f 秒  显存 %d MiB" % (el, peak))
    if el > _timeout:
        break

print()
print("状态 %s  耗时 %.1f 秒  显存峰值 %d MiB"
      % ("完成" if ok else ("错误" if err else "超时"), time.time()-t0, peak))

if err:
    for m in err.get("messages", []):
        if m[0] == "execution_error":
            d = m[1]
            print("  节点 %s (%s)" % (d.get("node_id"), d.get("node_type")))
            print("  %s" % str(d.get("exception_message", ""))[:600].replace("\n", " "))

if ok:
    cands = sorted(glob.glob(os.path.join(r"A:\MiniMaxH3\output", "%s*.mp4" % tag)),
                   key=os.path.getmtime, reverse=True)
    if cands:
        print("输出 %s  %.2f MB" % (os.path.basename(cands[0]),
                                    os.path.getsize(cands[0])/1048576))
    else:
        print("!! 未找到输出文件")
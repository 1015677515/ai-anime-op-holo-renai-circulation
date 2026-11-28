# -*- coding: utf-8 -*-
"""路 C：二阶采样重绘（SamplerCustomAdvanced）—— S2 验证
   链路：
     LoadVideo → EncodeVideoComponents → Upscaler2D(1.43) → WrapH3AV
       → SamplerCustomAdvanced(guider/sampler/noise/sigmas/latent)
       → LTXVSeparateAVLatent → VAEDecode → CreateVideo → SaveVideo
   关键点：
     · 二阶采样用 SamplerCustomAdvanced（不是 KSamplerAdvanced）
     · BasicGuider 隐含 cfg=1.0（turbo 要求）
     · 参考图走 MiniMaxH3ReferenceToVideo 的 ref_images.ref_image_0 扁平名
     · sigma 起点 0.70 → 0.0（2 步）
   用法：
     python ks_second_pass.py S2
     python ks_second_pass.py S2 --sig "0.70,0.52,0.18,0.0"
     python ks_second_pass.py S2 --scale 1.43 --sharp 3 --no-ref
"""
import os, sys, io, json, time, re, glob, shutil, subprocess, urllib.request, urllib.error

sys.stdout.reconfigure(encoding="utf-8")
API = "http://127.0.0.1:8189"
urllib.request.install_opener(
    urllib.request.build_opener(urllib.request.ProxyHandler({})))

ROOT = r"A:\大肥鱼工作区\生成视频测试"
MESH = os.path.join(ROOT, "_二采输入")
INP  = r"A:\Qwen-Image-2.1\ComfyUI_windows_portable\ComfyUI\input"
OUTD = os.path.join(ROOT, "二采归档")
REF  = r"A:\大肥鱼工作区\生成视频测试\赫萝参考图\horo_casual_full.png"

video_vae = "minimax_h3_video_vae_fp16.safetensors"
audio_vae = "minimax_h3_audio_vae_fp32.safetensors"
unet      = "minimax_h3_ref2va_pruned_w6a8.safetensors"
lora      = "minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors"
clip_name = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
upscaler  = "minimax_h3_latent_upscaler_2d_conv_v1_fp16.safetensors"

# ── 参数解析 ──
SEG = None
SIGMAS = "0.7, 0.64, 0.55, 0.43, 0.3, 0.17, 0.08, 0.02, 0.0"   # 默认配置（σ0.70，与 S1–S9 一致；2026-11-24 定）
SCALE = 1.43
SHARP = 5          # 默认 sharpness 5（用户 2026-11-23 选定，E1 配置）
USE_REF = True
SEED = 42
CRF = 16.0
PROMPT_VER = "v3"
SAMPLER = "euler"
VAE_NAME = "minimax_h3_video_vae_fp16.safetensors"
USE_LORA = True
TAG_SUFFIX = ""
PF_NAME = None       # --prompt-file：直接指定 prompts\<名字>.txt，用于同段多 prompt 对比
HEAD_CHUNKS = 4      # MiniMaxLowVRAMAttention head_chunks
FF_CHUNKS = 4        # MiniMaxChunkFeedForward chunks
SEQ_THR = 4096
TEMP_CHUNK = "single pass"   # single pass / chunked
CHUNK_FRAMES = 32    # 仅 chunked 时生效
i = 1
while i < len(sys.argv):
    a = sys.argv[i]
    if a == "--sig":
        i += 1; SIGMAS = sys.argv[i]
    elif a == "--scale":
        i += 1; SCALE = float(sys.argv[i])
    elif a == "--sharp":
        i += 1; SHARP = int(sys.argv[i])
    elif a == "--seed":
        i += 1; SEED = int(sys.argv[i])
    elif a == "--crf":
        i += 1; CRF = float(sys.argv[i])
    elif a == "--prompt":
        i += 1; PROMPT_VER = sys.argv[i]
    elif a == "--sampler":
        i += 1; SAMPLER = sys.argv[i]
    elif a == "--vae":
        i += 1; VAE_NAME = sys.argv[i]
    elif a == "--no-lora":
        USE_LORA = False
    elif a == "--head":
        i += 1; HEAD_CHUNKS = int(sys.argv[i])
    elif a == "--ff":
        i += 1; FF_CHUNKS = int(sys.argv[i])
    elif a == "--seq-thr":
        i += 1; SEQ_THR = int(sys.argv[i])
    elif a == "--chunked":
        TEMP_CHUNK = "chunked"
    elif a == "--chunk-frames":
        i += 1; CHUNK_FRAMES = int(sys.argv[i])
    elif a == "--tag":
        i += 1; TAG_SUFFIX = sys.argv[i]
    elif a == "--prompt-file":
        i += 1; PF_NAME = sys.argv[i]
    elif a == "--no-ref":
        USE_REF = False
    elif not a.startswith("--"):
        SEG = a
    i += 1
if not SEG:
    sys.exit("需要指定段名，例如 S2")

# ── 找 mesh ──
hits = glob.glob(os.path.join(MESH, "%s_mesh*.mp4" % SEG))
if not hits:
    sys.exit("找不到 %s 的 mesh 文件" % SEG)
mesh = hits[0]
mesh_name = os.path.basename(mesh)
n_frames = int(re.search(r"_mesh(\d+)\.mp4$", mesh_name).group(1))
print("输入 %s  %d 帧" % (mesh_name, n_frames))

# ── 复制到 input ──
dst = os.path.join(INP, mesh_name)
if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(mesh):
    shutil.copy2(mesh, dst)
    print("已复制 mesh 到 input")

# ── 参考图按一采对应关系（记录第 56 行：S1–S3 用 horo_ref_01，S4–S7 起用 horo_pink，延续全片）──
REF_MAP = {
    "S1": "horo_ref_01.png",
    "S2": "horo_ref_01.png",
    "S3": "horo_ref_01.png",
    "S9": "horo_casual_full.png",
    "S10a": "horo_casual_full.png",
    "S11": "horo_s11_ref.png",
    "S13": "horo_s11_ref.png",
    "S14": "horo_s11_ref.png",
}
DEFAULT_REF = "horo_pink.png"
REF_OVERRIDE = None
for _i, _a in enumerate(sys.argv):
    if _a == "--ref" and _i + 1 < len(sys.argv):
        REF_OVERRIDE = sys.argv[_i + 1]

ref_name = None
if USE_REF:
    want = REF_OVERRIDE or REF_MAP.get(SEG, DEFAULT_REF)
    cand = os.path.join(INP, want)
    if os.path.isfile(cand):
        ref_name = want                      # 已在一采 input 目录，直接引用
        print("参考图 %s（一采原有，直接引用）" % want)
    elif os.path.isfile(REF):
        ref_name = "ks_" + os.path.basename(REF)
        rdst = os.path.join(INP, ref_name)
        if not os.path.exists(rdst):
            shutil.copy2(REF, rdst)
        print("⚠ 未找到 %s，回退到 %s" % (want, os.path.basename(REF)))
    else:
        sys.exit("参考图缺失：既无 %s 也无 %s" % (want, REF))

PROMPT_V1 = (
    "integrated_multimodal_description: Keep exactly the same action, the same timing, "
    "the same camera and the same background as the reference video. The figure in the "
    "video is the anime character defined by <Picture 1>: long light-brown hair, a pair "
    "of pointed wolf ears on top of her head, deep red eyes, fair skin. The art style "
    "stays identical to the reference video: flat cel-shaded anime, soft clean outlines, "
    "the same pale background carrying the same pink lettering. Redraw every element "
    "with finer detail. Each frame is one clean instant: moving edges are single crisp "
    "lines with sharp boundaries. The eyes stay deep red. The hair keeps its light-brown "
    "tone. The background tone is identical in every frame of the shot."
)

# 官方 Full-Reference 六段式（VIDEO_PROMPT_WRITING_GUIDE_ref_en.md）
# 关键：全篇无否定词（BasicGuider cfg=1 无负面分支，否定词会反向强化）
PROMPT_V2 = """subject_definitions:
<Subject 1> is the anime character in <Picture 1>: long light-brown hair, a pair of pointed wolf ears on top of her head, deep red eyes, fair skin.
<Video 1> is the source video being edited.

summary:
[video editing + reference generation] The target video is an edited version of <Video 1>. <Subject 1> is the only figure in the shot, redrawn at higher detail while the original composition, action, timing, camera and background stay unchanged.

retention_analysis:
<Subject 1> (appears in [Shot 1]): partially_preserved - the silhouette, hair tone, wolf ears and deep red eyes are kept, and her surface detail is redrawn sharper.
<Video 1> (composition, action, timing, camera, background): fully_preserved - every frame keeps the source framing, subject placement, motion, timing and background.

detailed_description:
The target video is a flat cel-shaded anime illustration with soft clean outlines, a pale near-white background, and pale pink lettering drifting across it.
[Shot 1] <Subject 1> fills the frame from the chest up, long light-brown hair falling past her shoulders, both wolf ears upright, deep red eyes open and facing the viewer. Her hair and the pale pink lettering behind her move gently. Every edge in the frame is a single crisp boundary: each hair strand resolves as one clean line with a sharp outline, and each letterform stays sharply defined against the pale ground.

overall_soundscape:
N/A

non_diegetic_music:
N/A"""

# v3：基于一采 S2 原文（B4+B5）重组，角色描述完全对齐，否定语改正面陈述
PROMPT_V3 = """subject_definitions:
<Subject 1> is the source video in <Video 1>, showing a girl on a pure white background covered with pink handwritten kana: a low-angle shot from near the ground looking up at her from behind as she walks away, her hands clasped behind her back, her skirt swaying, until she turns her head over her shoulder and smiles at the camera.
<Subject 2> is Holo, whose appearance comes from <Picture 1>: long straight chestnut-brown hair, red-amber eyes, two fluffy wolf ears on top of her head, and a fluffy brown wolf tail.

summary:
[video editing + reference generation] The target video is an edited version of <Video 1>. The girl in the source video is replaced by <Subject 2>: a low-angle shot looking up at her from behind as she walks away with her hands clasped behind her back, then her turning her head over her shoulder and smiling at the camera.

detailed_description:
The target video is in a flat 2D cel-shaded anime style with hard edges, uniform lineart, crisp silhouettes and a pure white background of pink handwritten kana.
[Shot 1] During 00:00.000-00:00.833, the camera sits just above the ground and looks slightly upward at <Subject 2> from behind as she walks away from it. The camera holds its framing; the only camera motion is a slow continuous tilt upward. The frame is filled from the bottom by her walking legs: her bare legs stepping forward, her brown boots, and the hem of her black fur-trimmed skirt swinging just above her knees. The skirt lifts into a wide bell as she steps, the black fur trim catching the air, her hands clasped at the small of her back. The camera tilts slowly upward until her upper back and the back of her chestnut-brown hair fill the frame, her two fluffy wolf ears visible at the top of her head and her fluffy brown wolf tail swinging behind her.
[Shot 2] At 00:00.833, the shot changes to a static medium close-up of <Subject 2>, only her head and shoulders in the frame. The head-turn is the only motion: she is seen from behind with the back of her chestnut-brown hair filling most of the frame, then she turns her head from left to right, the profile of her face slides into view, one red-amber eye appears, then both red-amber eyes and the whole front of her face become visible, her hair settling across her shoulders and her wolf ears swivelling slightly, and finally she faces the camera directly with a warm smile.
[Shot 3] At 00:01.500, the shot returns to the low-angle view of <Subject 2> walking away, her chestnut-brown hair and fluffy brown wolf tail filling the frame, and the camera holds until the last frame.
Throughout the whole video every silhouette edge stays sharp and clean, each hair strand resolves as one crisp line with a sharp boundary, and every frame reads as a single clean instant with sharp outlines.

overall_soundscape:
N/A

non_diegetic_music:
N/A"""

if PROMPT_VER == "v3":
    # 优先读按段存放的 prompt 文件：_analysis\prompts\<段>_v3.txt
    _pf = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "prompts", PF_NAME or ("%s_v3.txt" % SEG))
    if os.path.isfile(_pf):
        PROMPT = io.open(_pf, encoding="utf-8").read().strip()
        print("[prompt] v3 来自 prompts\\%s（%d 字符）" % (PF_NAME or ("%s_v3.txt" % SEG), len(PROMPT)))
    else:
        PROMPT = PROMPT_V3
        print("[prompt] v3 使用脚本内置版（S2 内容，段 %s 请提供 prompts\\%s_v3.txt）"
              % (SEG, SEG))
    if not USE_REF:
        PROMPT = PROMPT.replace(
            "<Subject 2> is Holo, whose appearance comes from <Picture 1>:",
            "<Subject 2> is Holo:")
elif PROMPT_VER == "v2":
    PROMPT = PROMPT_V3
    if not USE_REF:
        PROMPT = PROMPT.replace(
            "<Subject 2> is Holo, whose appearance comes from <Picture 1>:",
            "<Subject 2> is Holo:")
    print("[prompt] 使用 v3（一采原文重组，角色描述对齐，无否定词）")
elif PROMPT_VER == "v2":
    PROMPT = PROMPT_V2
    if not USE_REF:
        PROMPT = PROMPT.replace(
            "<Subject 1> is the anime character in <Picture 1>:",
            "<Subject 1> is the anime character:")
    print("[prompt] 使用 v2（官方六段式，无否定词）")
else:
    PROMPT = PROMPT_V1
    if not USE_REF:
        PROMPT = PROMPT.replace("the character defined by <Picture 1>",
                                "the same anime character")
    print("[prompt] 使用 v1（简化修正版）")

_n_sig = len([x for x in SIGMAS.split(",") if x.strip()]) - 1
tag = "ks_%s_s%s_%dstep_p%s_%s%s" % (
    SEG, SIGMAS.split(",")[0].strip().replace(".", ""), _n_sig, PROMPT_VER,
    SAMPLER if SAMPLER != "euler" else "euler",
    ("_nolo" if not USE_LORA else "") +
    ("_s%d" % SHARP if SHARP != 3 else "") +
    ("_vaei8" if "int8" in VAE_NAME else "") +
    (("_" + TAG_SUFFIX) if TAG_SUFFIX else ""))

WF = {
    # ── VAE ──
    "1": {"class_type": "VAELoader", "inputs": {"vae_name": VAE_NAME}},
    "2": {"class_type": "VAELoader", "inputs": {"vae_name": audio_vae}},
    # ── 输入与编码 ──
    "10": {"class_type": "LoadVideo", "inputs": {"file": mesh_name}},
    "11": {"class_type": "EncodeVideoComponents",
           "inputs": {"video": ["10", 0], "vae": ["1", 0],
                      "width": 1344, "height": 768, "max_frames": 0,
                      "upscale_method": "lanczos", "keep_proportion": "stretch"}},
    # ── latent 放大（2D conv_v1）──
    "12": {"class_type": "MinimaxH3LatentUpscalerNode2D",
           "inputs": {"latent": ["11", 0], "model_name": upscaler,
                      "mode": "scale by multiplier", "mode.scale": SCALE,
                      "sharpness": SHARP, "align": 32,
                      "temporal_chunking": TEMP_CHUNK,
                      **({"temporal_chunking.chunk_frames": CHUNK_FRAMES} if TEMP_CHUNK == "chunked" else {}),
                      "force_unload": True, "device": "cuda", "precision": "fp16"}},
    # ── 包成 AV latent（零占位音频）──
    "13": {"class_type": "WrapH3AV",
           "inputs": {"video_latent": ["12", 0], "audio_seconds": 0.0}},
    # ── 模型链 ──
    "20": {"class_type": "UNETLoader",
           "inputs": {"unet_name": unet, "weight_dtype": "default"}},
}
if USE_LORA:
    WF["21"] = {"class_type": "LoraLoaderModelOnly",
                "inputs": {"model": ["20", 0], "lora_name": lora,
                           "strength_model": 1.0}}
    _prev = "21"
else:
    _prev = "20"      # 不用 LoRA：UNET 直接进 SigmaShift
WF["22"] = {"class_type": "MiniMaxH3SigmaShift",
            "inputs": {"model": [_prev, 0], "shift_video": 12.0, "shift_audio": 3.0}}
WF["23"] = {"class_type": "MiniMaxLowVRAMAttention",
            "inputs": {"model": ["22", 0], "head_chunks": HEAD_CHUNKS}}
WF["24"] = {"class_type": "MiniMaxChunkFeedForward",
            "inputs": {"model": ["23", 0], "chunks": FF_CHUNKS, "seq_threshold": SEQ_THR}}
WF.update({
    # ── CLIP ──
    "30": {"class_type": "CLIPLoader",
           "inputs": {"clip_name": clip_name, "type": "minimax", "device": "default"}},
    # ── 采样器 / 噪声 / sigma ──
    "40": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": SAMPLER}},
    "41": {"class_type": "RandomNoise", "inputs": {"noise_seed": SEED}},
    "42": {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS}},
    # ── 采样核心 ──
    "50": {"class_type": "SamplerCustomAdvanced",
           "inputs": {"noise": ["41", 0], "guider": ["51", 0],
                      "sampler": ["40", 0], "sigmas": ["42", 0],
                      "latent_image": ["13", 0]}},
    # ── 分离与解码 ──
    "60": {"class_type": "LTXVSeparateAVLatent",
           "inputs": {"av_latent": ["50", 0]}},
    "61": {"class_type": "VAEDecode",
           "inputs": {"samples": ["60", 0], "vae": ["1", 0]}},
    "62": {"class_type": "CreateVideo",
           "inputs": {"images": ["61", 0], "fps": 24.0}},
    "63": {"class_type": "SaveVideo",
           "inputs": {"video": ["62", 0], "filename_prefix": tag,
                      "format": "mp4", "format.codec": "h264",
                      "format.codec.encoding": "re-encode",
                      "format.codec.encoding.crf": CRF}},
})

# ── 参考图条件 ──
if USE_REF:
    WF["31"] = {"class_type": "LoadImage", "inputs": {"image": ref_name}}
    WF["32"] = {"class_type": "MiniMaxH3ReferenceToVideo",
                "inputs": {"clip": ["30", 0], "prompt": PROMPT,
                           "width": 1344, "height": 768, "length": n_frames,
                           "ref_image_size": "match",
                           "vae": ["1", 0], "audio_vae": ["2", 0],
                           "ref_images.ref_image_0": ["31", 0]}}
    cond_node = "32"
else:
    WF["33"] = {"class_type": "CLIPTextEncode",
                "inputs": {"text": PROMPT, "clip": ["30", 0]}}
    cond_node = "33"

WF["51"] = {"class_type": "BasicGuider",
            "inputs": {"model": ["24", 0], "conditioning": [cond_node, 0]}}

print("=" * 80)
print("路 C 二阶采样   %s  %d 帧" % (SEG, n_frames))
print("=" * 80)
print("  upscaler   %s" % upscaler)
print("  VAE        %s" % VAE_NAME)
print("  scale      %.2f   → 像素 %d×%d"
      % (SCALE, int(1344*SCALE//32*32), int(768*SCALE//32*32)))
print("  sharpness  %d" % SHARP)
print("  sampler    %s" % SAMPLER)
print("  LoRA       %s" % ("turbo 8step v1.0 @1.0" if USE_LORA else "不使用"))
print("  分块       head_chunks=%d  FFN chunks=%d  seq_thr=%d  temporal=%s%s"
      % (HEAD_CHUNKS, FF_CHUNKS, SEQ_THR, TEMP_CHUNK,
         ("(%d)" % CHUNK_FRAMES) if TEMP_CHUNK == "chunked" else ""))
print("  sigmas     %s  (%d 步)" % (SIGMAS, len([x for x in SIGMAS.split(",") if x.strip()]) - 1))
print("  sampler    euler / BasicGuider(cfg=1.0) / seed %d" % SEED)
print("  参考图     %s" % (ref_name if (USE_REF and ref_name) else "不使用"))
print("  length     %d（须 5+17k）" % n_frames)
print("  crf        %.0f" % CRF)
print()

def post(path, payload, timeout=180):
    req = urllib.request.Request(API + path, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read().decode("utf-8")
        return json.loads(b) if b.strip() else {}

def api_alive():
    """提交前探测 ComfyUI 是否在线，避免离线时瞬间"跑完"所有组"""
    try:
        with urllib.request.urlopen(API + "/queue", timeout=8) as r:
            r.read(64)
        return True
    except Exception as e:
        print("!! ComfyUI 未响应：%s" % API)
        print("   错误：%s" % str(e)[:200])
        print("   请先启动：pwsh -File \"A:\\大肥鱼工作区\\生成视频测试\\_analysis\\start_comfy_detached.ps1\"")
        return False


if not api_alive():
    sys.exit(2)

t0 = time.time()
try:
    res = post("/prompt", {"prompt": WF, "client_id": "ks2nd"})
except (urllib.error.HTTPError, urllib.error.URLError, ConnectionError, OSError) as e:
    body = ""
    try:
        body = e.read().decode("utf-8")[:1500]
    except Exception:
        body = str(e)[:400]
    print("!! 提交失败：%s" % type(e).__name__)
    print(body)
    sys.exit(2)

if res.get("node_errors"):
    print("!! 节点错误:")
    print(json.dumps(res["node_errors"], ensure_ascii=False, indent=2)[:2000])
    sys.exit(1)

pid = res.get("prompt_id")
print("已提交", pid)

peak = 0
ok = False
# 超时按步数动态算：基础约 200 秒（编码+放大+解码） + 每步约 115 秒，留 30% 余量
_n_steps_run = len([x for x in SIGMAS.split(",") if x.strip()]) - 1
_base = 150 + 1.2 * n_frames
_timeout = int((_base + _n_steps_run * 175) * 1.3)
print("超时上限 %d 秒（%d 帧 / %d 步，base %d）" % (_timeout, n_frames, _n_steps_run, int(_base)))
while True:
    time.sleep(6)
    el = time.time() - t0
    try:
        g = subprocess.run(["nvidia-smi", "--query-gpu=memory.used",
                            "--format=csv,noheader,nounits"],
                           capture_output=True, text=True).stdout.strip()
        if g.isdigit():
            peak = max(peak, int(g))
        with urllib.request.urlopen(API + "/queue", timeout=15) as r:
            q = json.loads(r.read().decode("utf-8"))
        if not q.get("queue_running") and not q.get("queue_pending"):
            ok = True
            break
    except Exception:
        pass
    if int(el) % 60 < 6:
        print("   … %.0f 秒  显存 %d MiB" % (el, peak))
    if el > _timeout:
        break

print()
print("状态 %s  耗时 %.1f 秒  显存峰值 %d MiB"
      % ("完成" if ok else "超时", time.time()-t0, peak))

if ok:
    cands = sorted(glob.glob(r"A:\MiniMaxH3\output\%s*.mp4" % tag),
                   key=os.path.getmtime, reverse=True)
    if cands:
        print("输出 %s  %.2f MB" % (cands[0], os.path.getsize(cands[0])/1048576))
    else:
        print("!! 未找到输出文件")
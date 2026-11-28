# -*- coding: utf-8 -*-
"""分段生成 S2 / S3（各 56 帧 = 47 真实 + 9 填充）
   用法：  python seg_gen.py S2
           python seg_gen.py S3
   配置：  w6a8 + fp16 VAE / 56帧 / 20步 / LoRA 0.0 / KJ(2,2) / seed 42
"""
import json, os, sys, time, urllib.request

sys.stdout.reconfigure(encoding="utf-8")
API = "http://127.0.0.1:8189"

def post(path, payload):
    req = urllib.request.Request(API + path, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read().decode("utf-8"))

def get(path):
    with urllib.request.urlopen(API + path, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))

# ---------------- 提示词 ----------------
P_S2 = """subject_definitions:
<Subject 1> is the source video in <Video 1>, showing a girl on a pure white background covered with pink handwritten kana: a low-angle shot from near the ground looking up at her from behind as she walks away, her hands clasped behind her back, her skirt swaying, until she turns her head over her shoulder and smiles at the camera.
<Subject 2> is Holo, whose appearance comes from <Picture 1>: long straight chestnut-brown hair, red-amber eyes, two fluffy wolf ears on top of her head, and a fluffy brown wolf tail.
<Video 1> is the source video being edited.

summary:
[video editing + reference generation] The target video is an edited version of <Video 1>. The girl in the source video is replaced by <Subject 2>: a low-angle shot looking up at her from behind as she walks away with her hands clasped behind her back, ending with her turning her head over her shoulder and smiling at the camera.

retention_analysis:
<Subject 1> (appears throughout): partially_preserved - the low camera height, the slow upward tilt, the walking gait, the hands clasped behind the back and the closing head-turn smile are retained; the original character's appearance is not.
<Subject 2> (appears throughout): fully_preserved - wolf ears, wolf tail, chestnut-brown long hair, red-amber eyes and pale skin are retained.

detailed_description:
The target video is in a flat 2D cel-shaded anime style with hard edges, uniform lineart, crisp silhouettes and a pure white background of pink handwritten kana.
[Shot 1] During 00:00.000-00:02.333, the camera sits just above the ground and looks slightly upward at <Subject 2> from behind as she walks away from it. The camera does not pan, does not truck, does not zoom and does not roll; the only camera motion is a slow continuous tilt upward.
The shot progresses in four stages inside this single framing:
First, the frame is filled from the bottom by her walking legs on the white background: her bare legs stepping forward, her brown boots, and the hem of her black fur-trimmed skirt swinging just above her knees.
Then the skirt lifts and opens into a wide bell as she steps, the black fur trim catching the air; her hands are clasped together behind her back, held at the small of her back and clearly visible under the lifted hem.
Then the camera tilts slowly upward until her upper back and the back of her chestnut-brown hair fill the frame, her two fluffy wolf ears visible at the top of her head and her fluffy brown wolf tail swinging behind her as she walks.
Finally she turns her head over her shoulder and looks back at the camera with a warm smile, both red-amber eyes visible and her wolf ears swivelling slightly, and the camera holds on her face until the last frame.
Throughout the whole shot she walks away at a steady pace with an even gait, her dark blue top visible at the top of the frame once the camera has tilted up, and every silhouette edge stays sharp and clean with no motion blur and no trailing smear.

overall_soundscape:
N/A

non_diegetic_music:
N/A
"""

P_S3 = """subject_definitions:
<Subject 1> is the source video in <Video 1>, showing a girl on a pure white background covered with pink handwritten kana: a static side view in which she slides into the frame from the lower-left corner, settles on the floor with her legs stretched out to the right, and then raises her head to look at the camera.
<Subject 2> is Holo, whose appearance comes from <Picture 1>: long straight chestnut-brown hair, red-amber eyes, two fluffy wolf ears on top of her head, and a fluffy brown wolf tail.
<Video 1> is the source video being edited.

summary:
[video editing + reference generation] The target video is an edited version of <Video 1>. The girl in the source video is replaced by <Subject 2>: she slides into a static side view from the lower-left, settles on the floor with her legs stretched out, and lifts her head to look at the camera.

retention_analysis:
<Subject 1> (appears throughout): partially_preserved - the static side viewpoint, the lateral slide-in from the lower-left, the seated pose with legs outstretched and the closing head-lift to camera are retained; the original character's appearance is not.
<Subject 2> (appears throughout): fully_preserved - wolf ears, wolf tail, chestnut-brown long hair, red-amber eyes and pale skin are retained.

detailed_description:
The target video is in a flat 2D cel-shaded anime style with hard edges, uniform lineart, crisp silhouettes and a pure white background of pink handwritten kana.
[Shot 1] During 00:00.000-00:02.333, the camera holds a static side view from her left, looking at <Subject 2> at seated eye level. The camera does not tilt, does not zoom and does not roll; its only motion is a slow steady truck to the right, so the pink handwritten kana of the background drifts past behind her.
The shot progresses in four stages inside this single framing:
First, at the lower-left corner of the frame only the rounded tip of one brown boot appears, and the rest of the picture is still the empty white background.
Then her outstretched leg follows the boot in and the visible mass grows quickly as her calf, knee and thigh slide in from the lower-left, the hem of her black fur-trimmed skirt trailing behind the leg.
Then her whole body slides in and settles onto the floor: both legs stretched out together toward the right side of the frame, knees slightly bent, torso leaning forward a little, one hand resting on her knee, head lowered so only the side of her face is visible, her dark blue top and red belt clearly readable.
Finally she lifts her head and turns it toward the camera, revealing both red-amber eyes and a calm expression, while the camera keeps trucking slowly to the right; her fluffy brown wolf tail lies on the floor curled around her right hip, clearly attached at her lower back.
Throughout the whole shot her silhouette stays at the same height in the frame and only travels sideways, the camera never tilts and never zooms, and every silhouette edge stays sharp and clean with no motion blur and no trailing smear.

overall_soundscape:
N/A

non_diegetic_music:
N/A
"""

SEGS = {
    "S2": dict(ref="renai_S2_56f.mp4", prompt=P_S2, prefix="video/S2_full", label="S2  f29-f75 (47 real + 9 pad)"),
    "S3": dict(ref="renai_S3_56f.mp4", prompt=P_S3, prefix="video/S3_full", label="S3  f76-f122 (47 real + 9 pad)"),
}

which = (sys.argv[1] if len(sys.argv) > 1 else "S2").upper()
if which not in SEGS:
    print("用法: seg_gen.py S2|S3")
    sys.exit(1)
cfg = SEGS[which]

W, H, LEN, STEPS = 1344, 768, 56, 20
HEAD_CHUNKS, CHUNKS = 2, 2
LORA_STR = 0.0
LORA_NAME = "minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors"
UNET = "minimax_h3_ref2va_pruned_w6a8.safetensors"
VAE = "minimax_h3_video_vae_fp16.safetensors"

wf = {
    "1": {"class_type": "UNETLoader", "inputs": {"unet_name": UNET, "weight_dtype": "default"}},
    "2": {"class_type": "LoraLoaderModelOnly", "inputs": {
        "model": ["1", 0], "lora_name": LORA_NAME, "strength_model": LORA_STR}},
    "30": {"class_type": "MiniMaxLowVRAMAttention", "inputs": {"model": ["2", 0], "head_chunks": HEAD_CHUNKS}},
    "31": {"class_type": "MiniMaxChunkFeedForward", "inputs": {
        "model": ["30", 0], "chunks": CHUNKS, "seq_threshold": 4096}},
    "3": {"class_type": "CLIPLoader", "inputs": {
        "clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
        "type": "minimax", "device": "default"}},
    "4": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
    "5": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
    "6": {"class_type": "LoadImage", "inputs": {"image": "horo_ref_01.png"}},
    "7": {"class_type": "LoadVideo", "inputs": {"file": cfg["ref"]}},
    "8": {"class_type": "GetVideoComponents", "inputs": {"video": ["7", 0]}},
    "9": {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": {
        "clip": ["3", 0], "prompt": cfg["prompt"],
        "width": W, "height": H, "length": LEN, "ref_image_size": "match",
        "vae": ["4", 0], "audio_vae": ["5", 0],
        "ref_images.ref_image_0": ["6", 0],
        "ref_videos.ref_video_0": ["8", 0]}},
    "10": {"class_type": "RandomNoise", "inputs": {"noise_seed": 42}},
    "11": {"class_type": "BasicGuider", "inputs": {"model": ["31", 0], "conditioning": ["9", 0]}},
    "12": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
    "13": {"class_type": "BasicScheduler", "inputs": {
        "model": ["1", 0], "scheduler": "simple", "steps": STEPS, "denoise": 1.0}},
    "14": {"class_type": "SamplerCustomAdvanced", "inputs": {
        "noise": ["10", 0], "guider": ["11", 0], "sampler": ["12", 0],
        "sigmas": ["13", 0], "latent_image": ["9", 1]}},
    "15": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["4", 0]}},
    "16": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["14", 0], "vae": ["5", 0]}},
    "17": {"class_type": "CreateVideo", "inputs": {"images": ["15", 0], "audio": ["16", 0], "fps": 24.0}},
    "18": {"class_type": "SaveVideo", "inputs": {
        "video": ["17", 0], "filename_prefix": cfg["prefix"], "format": "auto"}},
}

print("=== %s ===" % cfg["label"], flush=True)
print("  参考 %s   主模型 %s   VAE %s" % (cfg["ref"], UNET, VAE), flush=True)
print("  %dx%d len=%d steps=%d LoRA=%.1f KJ=(%d,%d)" % (W, H, LEN, STEPS, LORA_STR, HEAD_CHUNKS, CHUNKS), flush=True)

for _ in range(180):
    try:
        q = get("/queue")
        if not (q.get("queue_running") or []) and not (q.get("queue_pending") or []):
            break
    except Exception:
        pass
    time.sleep(5)
try:
    st = get("/system_stats")
    print("队列已空；RAM free %.2f GiB  VRAM free %.2f GiB"
          % (st["system"]["ram_free"] / 1073741824, st["devices"][0]["vram_free"] / 1073741824), flush=True)
except Exception:
    pass

# 释放上一轮模型，腾出显存（P10 的 w6a8 + fp16 VAE 还占着）
try:
    post("/free", {"unload_models": True, "free_memory": True})
    print("已调用 /free 卸载上一轮模型", flush=True)
    time.sleep(15)
    st = get("/system_stats")
    print("释放后：RAM free %.2f GiB  VRAM free %.2f GiB"
          % (st["system"]["ram_free"] / 1073741824, st["devices"][0]["vram_free"] / 1073741824), flush=True)
except Exception as e:
    print("  /free 失败（继续提交）:", e, flush=True)

time.sleep(5)

t0 = time.time()
res = post("/prompt", {"prompt": wf, "client_id": "seg"})
pid = res.get("prompt_id")
errs = res.get("node_errors") or {}
if errs:
    print("!! 节点错误:", json.dumps(errs, ensure_ascii=False)[:1500], flush=True)
if not pid:
    print("!! 提交失败:", json.dumps(res, ensure_ascii=False)[:800], flush=True)
    sys.exit(1)
print("prompt_id =", pid, flush=True)

peak = 0.0
last = 0
while True:
    el = time.time() - t0
    try:
        hh = get("/history/%s" % pid)
        if pid in hh:
            stt = hh[pid].get("status", {})
            print("\n[完成] %.0fs 状态=%s 峰值显存=%.2fGB" % (el, stt.get("status_str"), peak), flush=True)
            for nid, o in (hh[pid].get("outputs") or {}).items():
                for k, v in o.items():
                    if k == "images" and isinstance(v, list):
                        for im in v:
                            if im.get("type") == "output":
                                print("  输出:", im.get("subfolder"), im.get("filename"), flush=True)
            if stt.get("status_str") != "success":
                print("  消息:", json.dumps(stt.get("messages"), ensure_ascii=False)[:1500], flush=True)
            break
        s = get("/system_stats")
        dev = s["devices"][0]
        used = (dev["vram_total"] - dev["vram_free"]) / 1073741824
        peak = max(peak, used)
    except Exception:
        pass
    if el - last > 120:
        last = el
        print("  %5.0fs 显存=%.2fGB 峰值=%.2fGB" % (el, used, peak), flush=True)
    if el > 5400:
        print("!! 超时", flush=True)
        break
    time.sleep(6)
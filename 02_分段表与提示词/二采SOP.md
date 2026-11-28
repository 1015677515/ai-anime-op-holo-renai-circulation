# 二采单镜头执行 SOP

> 用户 2026-11-23 14:2x 制定。每个镜头必须严格按此流程执行，不得跳步。

---

## 阶段 1 · 前期准备（不汇报，直接做）

```
1.1  确认段名、mesh 输入、mesh 帧数、成品帧数
     · mesh = _二采输入\<段名>_mesh<N>.mp4
     · 成品帧数 = _mesh_map.csv 里的"原帧数"
     · N 必须满足 17k+5

1.2  检查记录文档中「该镜头已验收过」的提示词，作为参考
     · 只读主记录《恋爱循环赫萝版记录.md》里该段的「最终配置 / 最终验收版」
     · 跳过「修改历程」里的中间失败尝试（如 S4 的 v1）
     · 把原文的 detailed_description 逐句保留，只做两处修正：
         a) 结尾的否定语（no motion blur / no trailing smear）→ 改正面陈述
         b) 角色描述对齐 <Subject 2> 的统一定义
     · 写入 _analysis\prompts\<段名>_v3.txt

1.3  检查参考图必须与「该镜头已验收过」的参考图一致
     · 规则（主记录第 56 行）：S1–S3 → horo_ref_01.png
                                S4 及以后 → horo_pink.png
     · 文件须在 ComfyUI\input\ 里
```

## 阶段 2 · 汇报（等用户确认后才提交）

必须包含五项：

```
2.1  主要参数
       链路 / sigmas / 采样器 / 步数 / sharpness / scale / VAE / LoRA /
       UNET / 参考图 / prompt 版本 / 编码 crf

2.2  参考图（贴出来）
       直接把参考图文件展示给用户，同时写清文件名与尺寸

2.3  预估时间
       公式：总秒 ≈ 150（编码+放大+解码） + 约 98 秒 × 步数
       8 步 ≈ 932 秒 ≈ 15.5 分钟

2.4  预估结束时间
       当前时刻 + 预估耗时，写成具体钟点

2.5  定时提醒
       · 常规：预估结束时刻 + 3 分钟余量
       · 帧数 > 107：额外设一次「10 分钟卡死检查」
         判据：功率 55–70W 且温度 58–66°C 且日志停滞 > 10 分钟

2.6  ★ 必须获得用户明确的执行指令
       · 汇报完阶段 2 后，停下来等用户明确说「跑 / 开始 / 同意」
       · 用户未明确同意前，不提交任务、不占用 GPU
       · 仅当用户明确要求「连续跑」时，才可对多段按序连续提交，
         且连续跑的边界（跑哪几段、遇到不合格是否停）由用户指定
```

## 阶段 3 · 执行与汇报

```
3.1  提交任务，后台运行
3.2  完成后汇报两项实测：
       · 实际用时（秒 + 分钟）
       · 显存峰值（MiB，附余量）
```

## 阶段 4 · 归档与验收

```
4.1  成品裁尾回原帧数（必须重编码，不能 -c copy）
4.2  以 crf16 重编码
4.3  移到 二采待验收\<段名>\
        · <段名>_<起帧>-<止帧>_<帧数>帧_1920x1088_crf16.mp4   ← 裁尾成片
        · <段名>_mesh<N>帧_1920x1088_crf16_原始直出.mp4        ← 引擎原始
        · _说明.txt（参数 + 实测 + 指标）
4.4  ★ 验收完全由用户判断，助手不做任何"通过"结论
4.5  用户说合格 → 复制（非移动）到 二采归档\<段名>\
4.6  用户说不合格 → 就地标记 _不合格.txt，请用户说明原因，
     然后按原因针对性微调重跑（只改必要参数，不动其他）
```

## 目录约定

```
二采待验收\<段名>\   新产出，等验收
二采归档\<段名>\     仅存放用户验收合格的
```

## 禁止事项

```
✗ 未经用户验收就往 二采归档\ 写东西
✗ 用中间失败版本的提示词
✗ 提示词里出现否定语（BasicGuider cfg=1 无负面分支）
✗ 把 crf0 母版当成品交付（占空间且非默认）
✗ 助手自行判定"验收通过"
```

---

## 默认参数速查（E1 配置，2026-11-23 用户选定）

```
UNET        minimax_h3_ref2va_pruned_w6a8.safetensors
LoRA        minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16 @1.0
文本编码     qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors
视频 VAE     minimax_h3_video_vae_fp16.safetensors
音频 VAE     minimax_h3_audio_vae_fp32.safetensors（仅 ReferenceToVideo 用）
放大器       minimax_h3_latent_upscaler_2d_conv_v1_fp16.safetensors

链路  LoadVideo → EncodeVideoComponents → UpscalerNode2D(1.43, sharp5, single pass)
      → WrapH3AV(audio 0.0) → SamplerCustomAdvanced
      → LTXVSeparateAVLatent → VAEDecode → CreateVideo → SaveVideo(crf16)

采样  sigmas 0.70,0.64,0.55,0.43,0.30,0.17,0.08,0.02,0.0（8 步）
      sampler euler · BasicGuider(cfg 隐含 1.0) · seed 42
模型补丁  SigmaShift 12/3 · LowVRAMAttention 4 · ChunkFeedForward 4/4096
编码  crf 16 / h264 / yuv420p / 24fps
音频  WrapH3AV audio_seconds = 0.0（零占位，正片音轨后期贴）

实测  采样 782 秒 · 总 860.5 秒 · 显存 7471 MiB
```
# ai-anime-op-holo-renai-circulation

用 **MiniMax H3**（ComfyUI）给动漫 OP 做「换角色 + 二采超分」的实验性工程。
案例：把《恋爱循环》OP 中的角色替换为赫萝，并做一采 + 二采 + 超分的全流程重建。

> ⚠ **版权声明**：本仓库只包含工作流、脚本与技术文档，**不含任何动画片段、原片素材或音轨**。
> 成品 mp4 涉及原作版权，未上传；`03_成品文件` 内仅保留拼接报告与效果缩略图。
> 参考图仅收录**程序生成的剪影**，原作形象与设定集扫描件一律未上传。

## 目录结构

```
01_角色参考图/          程序生成的剪影参考图（自制，无版权风险）
02_分段表与提示词/      一采/二采提示词、SOP、测试计划
03_成品文件/            全片拼接报告 + 效果缩略图（无 mp4）
04_相关文档/            交接日志、二采记录、S20 交接、收工总结
05_常用脚本/            可复用的链路/检测/校验/启动脚本
06_工作流与参数/        ComfyUI 工作流 JSON、节点 schema、流程图
```

> **参考图来源**：`01_角色参考图/` 中的部分剪影参考图由 **Qwen-Image 2.1** 文生图生成，
> 再经脚本调色/平涂处理，非原作截图或设定集扫描件。

## 测试环境

本项目全部实测数据来自以下**低配置笔记本**，非高端工作站：

| 项目 | 配置 |
|---|---|
| **GPU** | NVIDIA GeForce RTX 3070 Ti **Laptop** GPU |
| **显存** | 8192 MiB（8 GB），实际可用约 7.9 GB |
| **驱动** | 617.14 |
| **功耗上限** | 142 W |
| **内存** | 物理 23.26 GB（可用约 5–15 GB 波动）|
| **页面文件** | 55.26 GB |
| **系统** | Windows |

> 选这个配置做参考，是因为 8 GB 显存是 AI 视频生成的最低门槛之一。
> 本文档记录的显存峰值、分块策略、OOM 边界，都是在这个约束下测出来的。

## 下载的 MiniMax H3 组件

本项目实际用到以下组件，全部下载约 **78 GB**，按 ComfyUI 的 models 目录分类存放。

### 主模型（diffusion_models）

| 文件 | 大小 | 用途 |
|---|---|---|
| `minimax_h3_ref2va_pruned_w6a8.safetensors` | 14.89 GB | 一采主模型（ref2va：参考图/视频转音视频）|

### 文本编码器（text_encoders）

| 文件 | 大小 | 用途 |
|---|---|---|
| `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | 14.61 GB | 提示词编码 |

### VAE

| 文件 | 大小 | 用途 |
|---|---|---|
| `minimax_h3_video_vae_fp16.safetensors` | 4.85 GB | 视频 VAE（编解码画面）|
| `minimax_h3_audio_vae_fp32.safetensors` | 0.56 GB | 音频 VAE（音视频联合生成）|

### LoRA（8 步加速）

| 文件 | 大小 | 用途 |
|---|---|---|
| `minimax_h3_ref2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors` | 1.82 GB | 一采加速 LoRA，强度 0.7 |

### Latent 超分模型（latent_upscale_models）

| 文件 | 大小 | 用途 |
|---|---|---|
| `minimax_h3_latent_upscaler_2d_conv_v1_fp16.safetensors` | 0.34 GB | 二采 latent 放大（2D 卷积，scale 1.43）|
| `minimax_h3_latent_upscaler_3d_fp16.safetensors` | 0.64 GB | 二采 latent 放大（3D 版）|

### 插件与其他依赖

| 组件 | 说明 |
|---|---|
| ComfyUI 0.43.0 | 主框架 |
| `Comfyui_Minimax_h3_latent_Upscaler` | 分块采样插件（`MMH3SplitUpscale` 等节点）|
| `Nvidia_RTX_Nodes_ComfyUI` | RTX VSR 超分节点 |
| ffmpeg | 拼接、裁尾、抽帧 |

## 技术栈

- ComfyUI 0.43 + MiniMax H3（ref2va）
- 一采：`MiniMaxH3ReferenceToVideo` + turbo 8step LoRA（可旁路）
- 二采：`MMH3SplitUpscale` 分块采样（anchor=0）+ `MinimaxH3LatentUpscaler3D`
- 超分：NVIDIA RTX Video Super Resolution（ULTRA，2× 再缩回）

## 关键经验（实测）

1. **token 公式不能预测显存**：token +40%，显存只 +2.8%。显存由 latent 常驻决定。
2. **二采是锦上添花，不是雪中送炭**：局部细节错误、时间维动作错误改不了，只能提锐度。
3. **参考图像素不足会导致部件崩坏**：129×395 的图鞋子仅 25×25 像素，一动就崩。
4. **提示词必须按实际画面写**：一采 prompt 的时间轴常与画面不符，写二采前先抽帧确认。

## 环境要求

- Windows + ComfyUI（含 MiniMax H3 节点包）
- Python 3.x（脚本用 `urllib` + `numpy`，无第三方依赖）
- NVIDIA GPU（实测 8 GB 显存可跑分块采样）

## 脚本使用

脚本默认指向本机 ComfyUI（`http://127.0.0.1:8189`）与工程目录，
使用时请按 `04_相关文档` 中的路径说明替换为实际路径。

常用入口：

```bash
# 二采（单段，不分块）
python ks_second_pass.py <段名>

# 二采（长段，分块）
python chunked_pass.py <段名> --tile 1280 --split 96

# VSR 后处理
python post_vsr.py --in 直出.mp4 --out 成片.mp4 --frames 150

# 全片拼接 + 贴音轨
python join_final_2cai.py
```

## 已知问题

- S20 横纹：实测均值 480.91，帧100 达 987。横纹 88% 来自一采，二采只能叠加。用户权衡后以实验2（二采超分）归档，接受该瑕疵。
- 一采遗留：S10a 狼耳帧间抖动、S21 赫萝位置漂移（二采不承担）。

## 许可

代码与文档可自由使用。参考图与效果图仅作技术演示，请勿用于商业分发。

## 二创声明

- 本项目的**原片素材与音乐均来源于网络**，版权归原作者及版权方所有。
- 本项目为**非商业性的技术交流与学习**，目的是探索低配置电脑（8 GB 显存）上进行
  AI 视频换角色与超分的可行方案，为同配置用户提供参数参考。
- 仓库内**不含**原片视频、音轨、动画截图或设定集扫描件；
  仅包含工作流、脚本、技术文档，以及程序生成的剪影参考图与效果缩略图。
- 如版权方认为内容不当，请联系删除，本人将立即配合处理。
- 请勿将本项目产出的成品用于任何商业用途或二次分发。

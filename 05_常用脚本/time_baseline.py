#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用时基准表：把今天所有实测的 s/it 与总耗时算成「帧数→预计耗时」模型，
   用于后续每次出片前预估、出片后校正。
   数据来源：ComfyUI 日志 comfy_*.log 的 "Prompt executed in" 与进度条 s/it。
"""
import io, os, re, glob, json

LOGS = r"A:\MiniMaxH3\_logs"

# 手工确认过的实测记录（命令/耗时都核对过）
MEASURED = [
    # (编号, 主模型, VAE, 帧数, 步数, 实测总耗时s, 备注)
    ("T1",   "w6a8",       "int8", 22,  4, 163,  ""),
    ("T2a",  "w6a8",       "int8", 22,  8, 268,  ""),
    ("T2b",  "w6a8",       "int8", 22, 12, 337,  ""),
    ("T3",   "w6a8",       "int8", 22, 20, 490,  ""),
    ("T5",   "w6a8",       "int8", 22, 12, 334,  "SigmaShift6"),
    ("T6",   "w6a8",       "int8", 22,  8, 223,  ""),
    ("T8a",  "w6a8",       "int8", 39, 20, 599,  "无 KJ"),
    ("E6b",  "w6a8+int8VAE+j KJ", "int8", 39, 20, 556, "KJ(2,2)"),
    ("E6e",  "w6a8",       "int8", 73,  8, 1395, "KJ(2,2)"),
    ("E7",   "w6a8",       "int8", 39,  8, 552,  "KJ(2,2)"),
    ("E7c",  "w6a8",       "int8", 39, 20, 1197, "KJ(2,2) 基线"),
    ("P1",   "w6a8",       "fp16", 39, 20, 1100, "KJ(2,2)"),
    ("P2",   "fp8_scaled", "fp16", 39, 20, 1681, "KJ(2,2)"),
    ("P10",  "w6a8",       "fp16", 39, 20, 1215, "KJ(2,2)"),
]

print("=" * 96)
print("实测记录（全部来自 ComfyUI 日志 Prompt executed）")
print("=" * 96)
print("%-6s %-12s %-6s %5s %4s %9s %10s %10s" % ("编号", "主模型", "VAE", "帧数", "步数", "总耗时s", "s/步", "s/帧"))
for name, unet, vae, frames, steps, total, note in MEASURED:
    per_step = total / steps
    per_frame = total / frames
    print("%-6s %-12s %-6s %5d %4d %9d %10.1f %10.1f  %s"
          % (name, unet, vae, frames, steps, total, per_step, per_frame, note))

# ---- 建立模型：总耗时 ≈ 固定开销 + k * 帧数 * 步数 * 精度系数 ----
print("\n" + "=" * 96)
print("拟合：以 39 帧 / 20 步 / w6a8 + int8 VAE（E7c = 1197s）为基准")
print("=" * 96)
BASE_F, BASE_S, BASE_T = 39, 20, 1197

def predict(frames, steps, unet="w6a8", vae="int8"):
    """按 token 量近似线性外推：耗时 ∝ 帧数 × 步数 × 精度系数"""
    # 精度系数：从实测反推
    factor = 1.0
    if unet == "fp8_scaled":
        factor *= 1681 / 1215 * (54.19 / 54.19)  # P2 vs P10 同帧同步同VAE
    if vae == "fp16":
        factor *= 1215 / 1197                    # P10 vs E7c（同帧同步，仅 VAE 不同）
    core = BASE_T * (frames / BASE_F) * (steps / BASE_S) * factor
    return core

print("%-26s %10s %10s %10s" % ("配置", "帧数×步数", "预估s", "预估分钟"))
tests = [
    ("E7c 基准 39f/20步/w6a8+int8", 39, 20, "w6a8", "int8"),
    ("P10 39f/20步/w6a8+fp16",      39, 20, "w6a8", "fp16"),
    ("P2  39f/20步/fp8+fp16",       39, 20, "fp8_scaled", "fp16"),
    ("S2/S3 56f/20步/w6a8+fp16",    56, 20, "w6a8", "fp16"),
    ("S5 22f/20步/w6a8+fp16",       22, 20, "w6a8", "fp16"),
    ("若 56f 换 int8 VAE",          56, 20, "w6a8", "int8"),
    ("若 90f/20步/w6a8+fp16",       90, 20, "w6a8", "fp16"),
]
for label, f, s, u, v in tests:
    p = predict(f, s, u, v)
    print("%-26s %10s %10.0f %10.1f" % (label, "%dx%d" % (f, s), p, p / 60))

# ---- 逐条核对偏差 ----
print("\n" + "=" * 96)
print("核对：模型外推 vs 实测")
print("=" * 96)
print("%-8s %10s %10s %9s" % ("编号", "实测s", "模型s", "偏差"))
for name, unet, vae, frames, steps, total, note in MEASURED:
    u = "fp8_scaled" if "fp8" in unet else "w6a8"
    v = "fp16" if vae == "fp16" else "int8"
    p = predict(frames, steps, u, v)
    dev = (p - total) / total * 100
    flag = "" if abs(dev) < 15 else ("  <<< 偏差大" if abs(dev) < 50 else "  <<<<< 严重偏差")
    print("%-8s %10d %10.0f %8.0f%%%s" % (name, total, p, dev, flag))
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用时账本：每次出片后追加一条实测，自动算偏差并重新拟合。
   用法：
     python time_ledger.py add S2 56 20 fp16 w6a8 2185 实测秒数
     python time_ledger.py show
"""
import io, os, sys, json, math

LEDGER = r"A:\大肥鱼工作区\生成视频测试\_analysis\time_ledger.json"

DEFAULT = [
    # name, frames, steps, vae, unet, seconds, note
    ["T1",   22,  4, "int8", "w6a8", 163,  ""],
    ["T2a",  22,  8, "int8", "w6a8", 268,  ""],
    ["T2b",  22, 12, "int8", "w6a8", 337,  ""],
    ["T3",   22, 20, "int8", "w6a8", 490,  ""],
    ["T6",   22,  8, "int8", "w6a8", 223,  ""],
    ["T8a",  39, 20, "int8", "w6a8", 599,  "疑似配置不同，待核"],
    ["E6b",  39, 20, "int8", "w6a8", 556,  "疑似配置不同，待核"],
    ["E7",   39,  8, "int8", "w6a8", 552,  ""],
    ["E7c",  39, 20, "int8", "w6a8", 1197, "基线"],
    ["E6e",  73,  8, "int8", "w6a8", 1395, ""],
    ["P1",   39, 20, "fp16", "w6a8", 1205, ""],
    ["P2",   39, 20, "fp16", "fp8_scaled", 1679, ""],
    ["P10",  39, 20, "fp16", "w6a8", 1211, ""],
]

def load():
    if os.path.exists(LEDGER):
        return json.load(io.open(LEDGER, encoding="utf-8"))
    return [list(r) for r in DEFAULT]

def save(rows):
    io.open(LEDGER, "w", encoding="utf-8", newline="\n").write(
        json.dumps(rows, ensure_ascii=False, indent=1))

def fit(rows):
    """拟合 固定开销 + 步数 × k22×(帧/22)^EXP，返回参数与偏差表"""
    clean = [r for r in rows if len(r) >= 6 and "待核" not in str(r[6] if len(r) > 6 else "")]
    pts = [(r[2], r[5]) for r in clean if r[1] == 22 and r[3] == "int8"]
    if len(pts) < 3:
        return None
    n = len(pts)
    sx = sum(p[0] for p in pts); sy = sum(p[1] for p in pts)
    sxx = sum(p[0] * p[0] for p in pts); sxy = sum(p[0] * p[1] for p in pts)
    slope = (n * sxy - sx * sy) / (n * sxx - sx * sx)
    inter = (sy - slope * sx) / n
    k22 = slope

    exps = []
    for r in clean:
        frames, steps, vae, unet, total = r[1], r[2], r[3], r[4], r[5]
        if vae != "int8" or unet != "w6a8" or frames == 22:
            continue
        k = (total - inter) / steps
        exps.append(math.log(k / k22) / math.log(frames / 22))
    EXP = sum(exps) / len(exps) if exps else 1.738

    f_fp16 = []
    f_fp8 = []
    base = {r[0]: r for r in clean}
    for r in clean:
        if r[4] == "fp8_scaled" and r[0] == "P2":
            f_fp8.append(r[5] / 1211)
        if r[3] == "fp16" and r[4] == "w6a8" and r[0] in ("P1", "P10"):
            f_fp16.append(r[5] / 1197)
    return dict(inter=inter, k22=k22, EXP=EXP,
                f_fp16=sum(f_fp16)/len(f_fp16) if f_fp16 else 1.009,
                f_fp8=sum(f_fp8)/len(f_fp8) if f_fp8 else 1.386)

def predict(p, frames, steps, vae="fp16", unet="w6a8"):
    k = p["k22"] * (frames / 22) ** p["EXP"]
    f = 1.0
    if vae == "fp16":
        f *= p["f_fp16"]
    if unet == "fp8_scaled":
        f *= p["f_fp8"]
    return p["inter"] + steps * k * f, k * f

def show():
    rows = load()
    p = fit(rows)
    print("=" * 86)
    print("用时账本  （%d 条记录）" % len(rows))
    print("=" * 86)
    print("%-6s %5s %5s %-6s %-11s %9s %9s %8s" %
          ("名称", "帧数", "步数", "VAE", "主模型", "实测s", "预测s", "偏差"))
    worst = (0, "")
    for r in rows:
        name, frames, steps, vae, unet, total = r[0], r[1], r[2], r[3], r[4], r[5]
        note = r[6] if len(r) > 6 else ""
        if "待核" in note:
            print("%-6s %5d %5d %-6s %-11s %9d %9s %8s   %s" %
                  (name, frames, steps, vae, unet, total, "—", "—", note))
            continue
        pr, _ = predict(p, frames, steps, vae, unet)
        d = (pr - total) / total * 100
        if abs(d) > abs(worst[0]):
            worst = (d, name)
        print("%-6s %5d %5d %-6s %-11s %9d %9.0f %7.0f%%" %
              (name, frames, steps, vae, unet, total, pr, d))
    print("\n拟合参数：固定开销 %.1fs   22帧每步 %.2fs/步   指数 %.3f" %
          (p["inter"], p["k22"], p["EXP"]))
    print("           fp16 VAE ×%.3f    fp8_scaled 主模型 ×%.3f" % (p["f_fp16"], p["f_fp8"]))
    print("最大偏差：%.0f%% (%s)" % (worst[0], worst[1]))

    print("\n" + "=" * 86)
    print("后续预估")
    print("=" * 86)
    print("%-32s %6s %10s %10s %12s" % ("任务", "帧数", "预估s", "预估分钟", "每步s"))
    for label, f, s in [
        ("S2 / S3 / S4  56帧", 56, 20),
        ("S5 / S6 / S7  22帧", 22, 20),
        ("90帧三镜头", 90, 20),
        ("124帧（段1）", 124, 20),
    ]:
        pr, k = predict(p, f, s, "fp16", "w6a8")
        print("%-32s %6d %10.0f %10.1f %12.1f" % (label, f, pr, pr / 60, k))

def add(args):
    if len(args) < 6:
        print("用法: add <名称> <帧数> <步数> <vae> <unet> <秒数> [备注]")
        return
    name, frames, steps, vae, unet, secs = args[0], int(args[1]), int(args[2]), args[3], args[4], int(args[5])
    note = " ".join(args[6:]) if len(args) > 6 else ""
    rows = load()
    rows = [r for r in rows if r[0] != name]
    rows.append([name, frames, steps, vae, unet, secs, note])
    save(rows)
    print("已记录 %s：%d 帧 / %d 步 / %s / %s / %d 秒" % (name, frames, steps, vae, unet, secs))
    show()

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "show"
    if cmd == "add":
        add(sys.argv[2:])
    else:
        show()
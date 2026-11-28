# -*- coding: utf-8 -*-
"""ComfyUI 任务后台监测：每分钟记录 GPU 状态 + 异常/结束判定

记录
  · 时间、显存、GPU 频率、功耗、温度、利用率
  · 队列状态（running/pending）
  · 日志文件字节数与末尾内容哈希（判断是否停滞）
  · 当前任务（mesh / prefix / tile / split）

异常判据（三条同时满足才判假死）
  ① 已连续 ≥ --stale-min 分钟日志内容无变化（字节数相同且末 200 字相同）
  ② 期间平均功耗 < 70 W
  ③ 期间平均温度 < 70 °C
  → 写告警并可选 --kill-on-stall 强杀 ComfyUI

结束判据
  ① 队列 running 与 pending 均为空，且连续 3 次采样（3 分钟）保持
  → 写结束记录并退出

用法
  python gpu_monitor.py                 # 一直跑到队列空闲
  python gpu_monitor.py --stale-min 12  # 12 分钟无变化才算停滞
  python gpu_monitor.py --kill-on-stall # 判假死时自动强杀 ComfyUI
  python gpu_monitor.py --max-hours 8   # 最长监控时长
"""
import datetime
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
urllib.request.install_opener(
    urllib.request.build_opener(urllib.request.ProxyHandler({})))

API = "http://127.0.0.1:8189"
LOGD = r"A:\MiniMaxH3\_logs"
ANA = r"A:\大肥鱼工作区\生成视频测试\_analysis"
CSV = os.path.join(ANA, "_gpu_monitor.csv")
ALERT = os.path.join(ANA, "_gpu_monitor_告警.txt")
STATUS = os.path.join(ANA, "_gpu_monitor_状态.txt")

INTERVAL = 60          # 采样间隔（秒）
TEMP_DONE = 70         # 判定完成的温度阈值（°C）
stale_min = 12         # 日志停滞判定阈值（分钟）
kill_on_stall = False
max_hours = 12

i = 1
while i < len(sys.argv):
    a = sys.argv[i]
    if a == "--stale-min":
        i += 1; stale_min = int(sys.argv[i])
    elif a == "--interval":
        i += 1; INTERVAL = int(sys.argv[i])
    elif a == "--kill-on-stall":
        kill_on_stall = True
    elif a == "--temp-done":
        i += 1; TEMP_DONE = float(sys.argv[i])
    elif a == "--max-hours":
        i += 1; max_hours = float(sys.argv[i])
    i += 1


def log(m):
    print("[%s] %s" % (datetime.datetime.now().strftime("%H:%M:%S"), m))
    sys.stdout.flush()


def cpu_pct():
    """整机 CPU 占用率（1 秒窗口，与采样间隔错开）"""
    try:
        import subprocess
        r = subprocess.run(
            ["pwsh", "-NoProfile", "-Command",
             "$c=(Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor | "
             "Where-Object {$_.Name -eq '_Total'}).PercentProcessorTime; $c"],
            capture_output=True, text=True, timeout=20)
        return int(float(r.stdout.strip()))
    except Exception:
        return -1


def gpu():
    """返回 used, freq_mhz, power_w, temp_c, util_pct"""
    try:
        r = subprocess.run(
            ["nvidia-smi",
             "--query-gpu=memory.used,clocks.sm,power.draw,temperature.gpu,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15)
        p = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        return int(float(p[0])), int(float(p[1])), float(p[2]), int(float(p[3])), int(float(p[4]))
    except Exception:
        return 0, 0, 0.0, 0, 0


def queue():
    """返回 (running_info_dict 或 None, pending_count)"""
    try:
        with urllib.request.urlopen(API + "/queue", timeout=15) as r:
            q = json.loads(r.read().decode())
        pend = len(q.get("queue_pending") or [])
        run = q.get("queue_running") or []
        if not run:
            return None, pend
        wf = run[0][2] if len(run[0]) > 2 else {}
        info = {"mesh": None, "prefix": None, "tile": None, "split": None}
        for k, v in wf.items():
            ct = v.get("class_type", "")
            inp = v.get("inputs", {})
            if ct == "LoadVideo":
                info["mesh"] = inp.get("file")
            elif ct == "SaveVideo":
                info["prefix"] = inp.get("filename_prefix")
            elif ct == "MMH3SpatialSplitParamsV10":
                info["tile"] = inp.get("tile_width")
            elif ct == "MMH3TemporalSplitParamsV10":
                info["split"] = inp.get("chunk_frames")
        return info, pend
    except Exception:
        return None, -1


def logfile():
    """最新 err 日志的 (路径, 字节数, 末尾 200 字)"""
    try:
        files = [os.path.join(LOGD, f) for f in os.listdir(LOGD) if f.endswith("_err.log")]
        if not files:
            return None, 0, ""
        p = max(files, key=os.path.getmtime)
        sz = os.path.getsize(p)
        with open(p, "rb") as f:
            f.seek(max(0, sz - 400))
            tail = f.read().decode("utf-8", "ignore")[-200:]
        return p, sz, tail
    except Exception:
        return None, 0, ""


# ── 初始化 ──
new_file = not os.path.isfile(CSV)
fh = open(CSV, "a", encoding="utf-8", newline="")
if new_file:
    fh.write("时间,显存MiB,GPU频率MHz,功耗W,温度C,利用率%,队列running,队列pending,"
             "日志字节,日志变化,任务mesh,分块tile,分块split,判定\n")
    fh.flush()

log("开始监测（间隔 %ds，停滞阈值 %d 分钟，完成温度阈值 %.0f°C）"
    % (INTERVAL, stale_min, TEMP_DONE))
log("记录文件：%s" % CSV)

t_start = time.time()
last_sz = -1
last_tail = ""
stale_since = None
idle_count = 0
samples = []

# 基线：开始监测时的温度/显存（用于判断「降下来了」）
base_temp = base_used = None
low_count = 0          # 连续低负载次数
earlier = []

while True:
    if (time.time() - t_start) / 3600 > max_hours:
        log("达到最长监控时长 %.1f 小时，退出" % max_hours)
        break

    now = datetime.datetime.now().strftime("%H:%M:%S")
    used, freq, pw, temp, util = gpu()
    cpu = cpu_pct()
    info, pend = queue()
    lp, sz, tail = logfile()

    changed = "是" if (sz != last_sz or tail != last_tail) else "否"
    mesh = info["mesh"] if info else "—"
    tile = info["tile"] if info else "—"
    split = info["split"] if info else "—"
    running = 1 if info else 0

    # 记录基线（首次有任务运行时）
    if running and base_temp is None:
        base_temp, base_used = temp, used
        log("基线：温度 %d°C 显存 %d MiB" % (base_temp, base_used))

    verdict = ""

    # ── 结束判定（用户 2026-11-25 16:30 定）──
    # 条件：CPU < 30%  且  温度降下来  且  显存降下来  → 再查日志确认完成
    if base_temp is not None:
        temp_dropped = temp <= TEMP_DONE            # 温度降到阈值以下（默认 70°C）
        used_dropped = used <= (base_used * 0.6)    # 显存降到基线 60% 以下
        cpu_low = 0 <= cpu < 30

        if cpu_low and temp_dropped and used_dropped:
            low_count += 1
            # 连续 2 次满足（2 分钟）才确认，避开瞬间波动
            if low_count >= 2:
                # 查日志确认是否真的完成
                done_mark = ("Prompt executed in" in tail) or (running == 0 and pend <= 0)
                if done_mark:
                    verdict = "完成"
                    msg = ("[%s] 判定完成\n"
                           "  CPU %d%%（<30）\n"
                           "  温度 %d°C（阈值 ≤%.0f；基线 %d，降 %d）\n"
                           "  显存 %d MiB（基线 %d，降至 %.0f%%）\n"
                           "  日志确认：%s\n"
                           "  队列 running=%d pending=%d\n"
                           % (now, cpu, temp, TEMP_DONE, base_temp, base_temp - temp,
                              used, base_used, used / base_used * 100,
                              "出现 Prompt executed in" if "Prompt executed in" in tail
                              else "队列已空", running, max(pend, 0)))
                    log(msg)
                    with open(STATUS, "a", encoding="utf-8") as f:
                        f.write("\n" + msg)
                    fh.write("%s,%d,%d,%.1f,%d,%d,%d,%d,%d,%d,%s,%s,%s,%s,%s\n" % (
                        now, used, freq, pw, temp, util, cpu, running, max(pend, 0),
                        sz, changed, mesh, tile, split, verdict))
                    fh.flush()
                    break
                else:
                    verdict = "低负载但未完成"
        else:
            low_count = 0
    else:
        # 还没跑过任务时，用队列空闲 + 连续 3 次作为兜底
        if running == 0 and pend <= 0:
            low_count += 1
            if low_count >= 3:
                verdict = "空闲结束"
                fh.write("%s,%d,%d,%.1f,%d,%d,%d,%d,%d,%d,%s,%s,%s,%s,%s\n" % (
                    now, used, freq, pw, temp, util, cpu, 0, max(pend, 0),
                    sz, changed, mesh, tile, split, verdict))
                fh.flush()
                log("队列连续空闲 → 结束")
                break

    # ── 假死判定（保留原逻辑）──
    if changed == "否" and running:
        if stale_since is None:
            stale_since = time.time()
        stale_min_now = (time.time() - stale_since) / 60
    else:
        stale_since = None
        stale_min_now = 0

    if stale_since and stale_min_now >= stale_min and not verdict:
        recent = samples[-stale_min:]
        avg_pw = sum(s[3] for s in recent) / len(recent) if recent else pw
        avg_t = sum(s[4] for s in recent) / len(recent) if recent else temp
        if avg_pw < 70 and avg_t < 70:
            verdict = "假死"
            msg = ("[%s] 判定假死\n"
                   "  日志停滞 %.1f 分钟（阈值 %d）\n"
                   "  期间平均功耗 %.1f W（<70）\n"
                   "  期间平均温度 %.1f °C（<70）\n"
                   "  当前任务 %s\n"
                   % (now, stale_min_now, stale_min, avg_pw, avg_t, mesh))
            log(msg)
            with open(ALERT, "a", encoding="utf-8") as f:
                f.write(msg + "\n")
            fh.write("%s,%d,%d,%.1f,%d,%d,%d,%d,%d,%d,%s,%s,%s,%s,%s\n" % (
                now, used, freq, pw, temp, util, cpu, running, max(pend, 0),
                sz, changed, mesh, tile, split, verdict))
            fh.flush()
            if kill_on_stall:
                try:
                    r = subprocess.run(
                        ["pwsh", "-NoProfile", "-Command",
                         "$p=(Get-NetTCPConnection -LocalPort 8189 -State Listen -EA SilentlyContinue)"
                         ".OwningProcess; if($p){Stop-Process -Id $p -Force;'killed '+$p}"],
                        capture_output=True, text=True, timeout=40)
                    log("已强杀 ComfyUI：%s" % r.stdout.strip())
                except Exception as ex:
                    log("强杀失败：%s" % ex)
            break

    fh.write("%s,%d,%d,%.1f,%d,%d,%d,%d,%d,%d,%s,%s,%s,%s,%s\n" % (
        now, used, freq, pw, temp, util, cpu, running, max(pend, 0),
        sz, changed, mesh, tile, split, verdict))
    fh.flush()
    samples.append((now, used, freq, pw, temp, util))

    with open(STATUS, "w", encoding="utf-8") as f:
        f.write("更新时间 %s\n" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        f.write("显存 %d MiB / 频率 %d MHz / 功耗 %.1f W / 温度 %d °C / 利用率 %d%% / CPU %d%%\n"
                % (used, freq, pw, temp, util, cpu))
        f.write("基线：温度 %s°C 显存 %s MiB\n"
                % (base_temp if base_temp is not None else "—",
                   base_used if base_used is not None else "—"))
        f.write("队列 running=%d pending=%d\n" % (running, max(pend, 0)))
        if info:
            f.write("当前任务 mesh=%s tile=%s split=%s\n" % (mesh, tile, split))
        f.write("日志变化 %s，停滞 %.1f 分钟\n" % (changed, stale_min_now))
        f.write("低负载连续计数 %d（需 2 次且日志确认）\n" % low_count)
        f.write("采样数 %d\n" % len(samples))

    log("%s  %4dMiB %4dMHz %5.1fW %2d°C GPU%3d%% CPU%3d%% run=%d 日志=%s"
        % (now, used, freq, pw, temp, util, cpu, running, changed))
    time.sleep(INTERVAL)

fh.close()
log("监测结束，记录在 %s" % CSV)
# 8:00 唤醒 + 启动 DSH + 确保 ComfyUI 在线
#
# 用法（需管理员权限创建计划任务）：
#   schtasks /create /tn "DSH_早间唤醒" /tr "pwsh -NoProfile -File \"A:\大肥鱼工作区\生成视频测试\_analysis\morning_boot.ps1\"" /sc once /st 08:00 /sd 2026-11-25 /rl highest /f
# 或导入 XML（带唤醒标志，推荐）：
#   schtasks /create /tn "DSH_早间唤醒" /xml "A:\大肥鱼工作区\生成视频测试\_analysis\morning_boot.xml"

$ErrorActionPreference = 'Continue'
$Log = 'A:\大肥鱼工作区\生成视频测试\_analysis\_morning_boot.log'

function W($m) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m
    Add-Content -Path $Log -Value $line -Encoding utf8
    Write-Host $line
}

W "=== 早间唤醒任务启动 ==="

# ── ① 防睡眠：确保机器保持唤醒直到工作完成 ──
$sig = @'
using System;
using System.Runtime.InteropServices;
public class SleepGuard {
    [DllImport("kernel32.dll")]
    public static extern uint SetThreadExecutionState(uint esFlags);
    public const uint ES_CONTINUOUS = 0x80000000;
    public const uint ES_SYSTEM_REQUIRED = 0x00000001;
    public const uint ES_DISPLAY_REQUIRED = 0x00000002;
    public static void Hold() { SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED); }
    public static void Release() { SetThreadExecutionState(ES_CONTINUOUS); }
}
'@
try {
    Add-Type -TypeDefinition $sig -ErrorAction Stop
    [SleepGuard]::Hold()
    W "已阻止系统睡眠"
} catch {
    W "睡眠守卫加载失败：$_"
}

# ── ② 启动 DSH（若未运行）──
$dsh = 'C:\Users\<USER>\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe'
$running = Get-Process -Name 'DeepSeek Harness' -ErrorAction SilentlyContinue
if ($running) {
    W "DSH 已在运行 PID=$($running[0].Id)"
} elseif (Test-Path $dsh) {
    Start-Process -FilePath $dsh -WindowStyle Normal
    W "已启动 DSH，等待 40 秒让它完成初始化"
    Start-Sleep -Seconds 40
} else {
    W "!! 找不到 DSH：$dsh"
}

# ── ③ 确保 ComfyUI 在线 ──
$startComfy = 'A:\大肥鱼工作区\生成视频测试\_analysis\start_comfy_detached.ps1'
function Test-Comfy {
    try {
        $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8189/queue' -TimeoutSec 8 -UseBasicParsing
        return $r.StatusCode -eq 200
    } catch { return $false }
}

if (Test-Comfy) {
    W "ComfyUI 已在线"
} else {
    W "ComfyUI 未响应，启动中…"
    if (Test-Path $startComfy) {
        & pwsh -NoProfile -File $startComfy 2>&1 | ForEach-Object { W $_ }
    } else {
        W "!! 找不到启动脚本：$startComfy"
    }
    for ($i = 1; $i -le 12; $i++) {
        Start-Sleep -Seconds 10
        if (Test-Comfy) { W "ComfyUI 已就绪（等待 $($i*10) 秒）"; break }
        if ($i -eq 12) { W "!! ComfyUI 启动超时（120 秒）" }
    }
}

# ── ④ 记录 GPU 状态（判断 CUDA 是否失效）──
try {
    $g = & nvidia-smi --query-gpu=name,memory.used,memory.total,temperature.gpu --format=csv,noheader
    W "GPU: $g"
} catch {
    W "nvidia-smi 调用失败：$_"
}

W "=== 唤醒任务完成，DSH 内的 8:05 定时任务将接着执行 ==="

# 保持睡眠守卫一段时间（8:30 的生成任务开始后由 Python 进程自己撑住）
Start-Sleep -Seconds 300
try { [SleepGuard]::Release(); W "已释放睡眠守卫" } catch { }

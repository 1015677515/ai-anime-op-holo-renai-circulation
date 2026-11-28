# 等当前任务完成后，把 ComfyUI 换成独立进程（不被宿主回收）
# 用法： pwsh -File switch_comfy_detached.ps1
$ErrorActionPreference = 'Continue'
$Url = 'http://127.0.0.1:8189/queue'

Write-Host "等待当前队列清空..."
for ($i = 0; $i -lt 180; $i++) {
    try {
        $r = Invoke-RestMethod -Uri $Url -TimeoutSec 5
        $n = ($r.queue_running.Count) + ($r.queue_pending.Count)
        if ($n -eq 0) { Write-Host "队列已空"; break }
        Write-Host ("  运行中 {0} 个任务，等待中... ({1}s)" -f $n, ($i*10))
    } catch {
        Write-Host "  无法连接 8189（可能已关闭）"
    }
    Start-Sleep -Seconds 10
}

# 找到并停止旧进程
$conn = Get-NetTCPConnection -LocalPort 8189 -State Listen -ErrorAction SilentlyContinue
if ($conn) {
    $oldPid = $conn[0].OwningProcess
    Write-Host "停止旧 ComfyUI  PID=$oldPid"
    Stop-Process -Id $oldPid -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 8
}

# 以独立进程重启
& (Join-Path $PSScriptRoot 'start_comfy_detached.ps1')
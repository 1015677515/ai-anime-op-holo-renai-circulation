# 启动 ComfyUI 并以脱离方式长期运行（不依赖 ops_bash job 生命周期）
# 用法： pwsh -File start_comfy_detached.ps1
$ErrorActionPreference = 'Stop'
$PyDir = 'A:\Qwen-Image-2.1\ComfyUI_windows_portable'
$Py    = Join-Path $PyDir 'python_embeded\python.exe'
$LogDir = 'A:\MiniMaxH3\_logs'
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }
$Stamp = Get-Date -Format 'HHmm'
$Log   = Join-Path $LogDir "comfy_$Stamp.log"

# 若已在监听 8189，直接退出
$busy = (Test-NetConnection -ComputerName 127.0.0.1 -Port 8189 -InformationLevel Quiet -WarningAction SilentlyContinue)
if ($busy) { Write-Host "ComfyUI 已在 8189 运行，无需重复启动"; exit 0 }

$env:PYTORCH_CUDA_ALLOC_CONF = 'expandable_segments:True'
$args = @(
  '-s', 'ComfyUI/main.py',
  '--port', '8189',
  '--disable-pinned-memory',
  '--disable-smart-memory',
  '--preview-method', 'none',
  '--enable-triton-backend',
  '--output-directory', 'A:/MiniMaxH3/output'
)

# -WindowStyle Hidden + 重定向：进程独立于调用者
$p = Start-Process -FilePath $Py `
      -ArgumentList $args `
      -WorkingDirectory $PyDir `
      -RedirectStandardOutput $Log `
      -RedirectStandardError (Join-Path $LogDir "comfy_${Stamp}_err.log") `
      -WindowStyle Hidden `
      -PassThru

Write-Host ("ComfyUI 已启动  PID={0}  日志={1}" -f $p.Id, $Log)
Write-Host "该进程独立于任何 shell/job，不会被宿主回收。"
Write-Host "停止方式： Stop-Process -Id $($p.Id) -Force"
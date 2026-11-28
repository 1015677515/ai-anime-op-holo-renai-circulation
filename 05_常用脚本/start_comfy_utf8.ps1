# 启动 ComfyUI（UTF-8 输出，独立进程，不随调用者退出）
$ErrorActionPreference = 'Stop'
$PyDir = 'A:\Qwen-Image-2.1\ComfyUI_windows_portable'
$Py    = Join-Path $PyDir 'python_embeded\python.exe'
$LogDir = 'A:\MiniMaxH3\_logs'
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }
$Stamp = Get-Date -Format 'HHmm'
$Log   = Join-Path $LogDir "comfy_$Stamp.log"

$busy = (Test-NetConnection -ComputerName 127.0.0.1 -Port 8189 -InformationLevel Quiet -WarningAction SilentlyContinue)
if ($busy) { Write-Host "ComfyUI 已在 8189 运行"; exit 0 }

# UTF-8：避免第三方节点打印 emoji 时 GBK 编码崩溃
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
chcp 65001 | Out-Null
$env:PYTHONIOENCODING = 'utf-8:replace'   # replace：无法编码的字符替换掉，绝不抛异常
$env:PYTHONUTF8 = '1'
$env:PYTHONLEGACYWINDOWSSTDIO = '0'
$env:PYTORCH_CUDA_ALLOC_CONF = 'expandable_segments:True'

$args = @(
  '-s', 'ComfyUI/main.py',
  '--port', '8189',
  '--disable-pinned-memory',
  '--preview-method', 'none',
  '--enable-triton-backend',
  '--output-directory', 'A:/MiniMaxH3/output'
)

$p = Start-Process -FilePath $Py -ArgumentList $args -WorkingDirectory $PyDir `
      -RedirectStandardOutput $Log `
      -RedirectStandardError (Join-Path $LogDir "comfy_${Stamp}_err.log") `
      -WindowStyle Hidden -PassThru

Write-Host ("ComfyUI PID={0} 日志={1}" -f $p.Id, $Log)

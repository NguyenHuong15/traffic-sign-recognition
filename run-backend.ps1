# Use the same local port as the Vite proxy, including the default on a fresh checkout.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$port = 8000
if (Test-Path -LiteralPath 'frontend/.env') {
    $target = Get-Content -LiteralPath 'frontend/.env' | Select-String '^TRAFFIC_BACKEND=http://127\.0\.0\.1:(\d+)$'
    if ($target) { $port = [int]$target.Matches[0].Groups[1].Value }
}
$env:BACKEND_DETECTION_MODE = 'model'
$env:BACKEND_MODEL_PATH = 'ai/weights/vnts-31-yolo11m.onnx'
$env:BACKEND_IMAGE_MODEL_PATH = 'ai/weights/vnts-v2.onnx'
$env:PYTHONUTF8 = '1'
$python = if (Test-Path -LiteralPath '.venv/Scripts/python.exe') { '.\.venv\Scripts\python.exe' } else { 'python' }
& $python -m uvicorn backend.main:app --host 127.0.0.1 --port $port --ws-max-size 1048576

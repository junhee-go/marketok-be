# 시연용: FE(정적 파일)와 BE(FastAPI)를 한 번에 띄운다.
#   .\start.ps1                 FE 폴더 기본값: ..\marketok
#   .\start.ps1 -Fe C:\path\to\marketok
param(
    [string]$Fe = (Join-Path $PSScriptRoot "..\marketok"),
    [int]$FePort = 5178,
    [int]$BePort = 8000
)
$ErrorActionPreference = "Stop"
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "가상환경이 없어요. README의 '처음 한 번' 단계를 먼저 하세요." }
if (-not (Test-Path (Join-Path $Fe "index.html"))) { throw "FE 폴더를 찾을 수 없어요: $Fe" }

$fe = Start-Process $py -ArgumentList "-m", "http.server", $FePort, "--bind", "127.0.0.1" -WorkingDirectory $Fe -PassThru -NoNewWindow
Write-Host "FE  http://localhost:$FePort"
Write-Host "BE  http://localhost:$BePort/docs"
Write-Host "끝내려면 Ctrl+C"
try {
    & $py -m uvicorn app.main:app --host 127.0.0.1 --port $BePort --app-dir $PSScriptRoot
} finally {
    Stop-Process -Id $fe.Id -ErrorAction SilentlyContinue
}

# 启动刷学后端（自动寻找 Python，不写死本机路径）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
Set-Location $backend

$venvPython = Join-Path $backend ".venv\Scripts\python.exe"
if (!(Test-Path $venvPython)) {
  Write-Host "第一次运行：正在创建 Python 虚拟环境…"
  $basePython = $null
  if (Get-Command "py" -ErrorAction SilentlyContinue) {
    $basePython = "py -3.12"
  } elseif (Get-Command "python" -ErrorAction SilentlyContinue) {
    $basePython = "python"
  }
  if (-not $basePython) {
    Write-Host "没有找到 Python。请先安装 Python 3.12（勾选 Add to PATH）。"
    Read-Host "按回车退出"
    exit 1
  }
  Invoke-Expression "$basePython -m venv .venv"
  & ".venv\Scripts\python.exe" -m pip install -r requirements.txt
}

$env:PYTHONIOENCODING = "utf-8"
Write-Host "后端启动中：http://127.0.0.1:8000  （API 文档 /api/docs）"
& ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000

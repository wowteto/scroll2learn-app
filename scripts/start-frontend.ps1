# 启动刷学前端（自动使用本机 Node 全路径）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$nodeDir = "C:\Program Files\nodejs"
$npm = "$nodeDir\npm.cmd"

if (!(Test-Path $npm)) {
  Write-Host "找不到 Node/npm：$npm"
  Read-Host "按回车退出"
  exit 1
}

$env:PATH = "$nodeDir;" + $env:PATH
Set-Location "$root\frontend"
if (!(Test-Path "node_modules")) {
  Write-Host "第一次运行：安装前端依赖（约 1 分钟）…"
  & $npm install
}

Write-Host "前端启动：http://127.0.0.1:3000"
& $npm run dev -- --hostname 127.0.0.1

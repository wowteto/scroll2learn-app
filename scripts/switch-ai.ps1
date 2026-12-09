# 一键切换刷学后端 AI Provider，不重新输入 Key，不回显 Key。
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $root "backend\.env"

function Read-Env {
  $map = @{}
  if (Test-Path $envPath) {
    foreach ($line in Get-Content -Path $envPath) {
      if ($line -match "^\s*(#|$)") { continue }
      $idx = $line.IndexOf("=")
      if ($idx -lt 1) { continue }
      $map[$line.Substring(0, $idx).Trim()] = $line.Substring($idx + 1)
    }
  }
  return $map
}

function Write-Env([hashtable]$values) {
  $lines = @()
  if (Test-Path $envPath) { $lines = Get-Content -Path $envPath }
  $seen = @{}
  $out = New-Object System.Collections.Generic.List[string]
  foreach ($line in $lines) {
    $matched = $false
    foreach ($key in $values.Keys) {
      if ($line -match "^\s*$([regex]::Escape($key))=") {
        $out.Add("$key=$($values[$key])")
        $seen[$key] = $true
        $matched = $true
        break
      }
    }
    if (-not $matched) { $out.Add($line) }
  }
  foreach ($key in $values.Keys) {
    if (-not $seen.ContainsKey($key)) { $out.Add("$key=$($values[$key])") }
  }
  [System.IO.File]::WriteAllLines($envPath, $out, (New-Object System.Text.UTF8Encoding($false)))
}

$envMap = Read-Env
$current = if ($envMap.ContainsKey("AI_PROVIDER")) { $envMap["AI_PROVIDER"] } else { "(未设置)" }

# 首次运行：把当前 Vercel 配置备份成 VERCEL_*，以后切换不用重新输入 Key。
$backup = @{}
if (-not $envMap.ContainsKey("VERCEL_API_KEY") -and $envMap.ContainsKey("AI_API_KEY") -and $envMap["AI_API_KEY"]) {
  $backup["VERCEL_API_KEY"] = $envMap["AI_API_KEY"]
  $backup["VERCEL_BASE_URL"] = if ($envMap.ContainsKey("AI_BASE_URL")) { $envMap["AI_BASE_URL"] } else { "https://ai-gateway.vercel.sh/v1" }
  $backup["VERCEL_MODEL"] = if ($envMap.ContainsKey("AI_MODEL")) { $envMap["AI_MODEL"] } else { "nvidia/nemotron-3.5-lightning-free" }
  Write-Env $backup
  $envMap = Read-Env
  Write-Host "已备份 Vercel 配置（Key 未显示）。"
}

Write-Host "== 切换刷学 AI Provider =="
Write-Host "当前：$current"
Write-Host ""
Write-Host "1) Cloudflare Workers AI（免费额度，已配置可直接切）"
Write-Host "2) Vercel AI Gateway（需要 Vercel 绑卡才能用免费额度）"
Write-Host "3) Groq（免费额度，速度快）"
Write-Host "4) 离线引擎（完全不调用模型，0 费用）"
$choice = (Read-Host "选择 1-4").Trim()

switch ($choice) {
  "1" {
    if (-not $envMap.ContainsKey("CF_ACCOUNT_ID") -or -not $envMap["CF_ACCOUNT_ID"]) {
      Write-Host "还没有 Cloudflare 配置。请先运行 configure-ai.cmd 选 2。"
      Read-Host "按回车退出"
      exit 1
    }
    Write-Env @{ "AI_PROVIDER" = "cloudflare" }
    Write-Host "已切换到 Cloudflare Workers AI（Token 未显示）。"
  }
  "2" {
    if (-not $envMap.ContainsKey("VERCEL_API_KEY") -or -not $envMap["VERCEL_API_KEY"]) {
      Write-Host "没有已保存的 Vercel Key。请先运行 configure-ai.cmd 选 1。"
      Read-Host "按回车退出"
      exit 1
    }
    Write-Env @{
      "AI_PROVIDER" = "custom"
      "AI_BASE_URL" = $envMap["VERCEL_BASE_URL"]
      "AI_API_KEY" = $envMap["VERCEL_API_KEY"]
      "AI_MODEL" = $envMap["VERCEL_MODEL"]
    }
    Write-Host "已切换到 Vercel AI Gateway（Key 未显示）。"
    Write-Host "提醒：Vercel 未绑卡时免费额度会返回 403。"
  }
  "3" {
    if (-not $envMap.ContainsKey("GROQ_API_KEY") -or -not $envMap["GROQ_API_KEY"]) {
      Write-Host "还没有 Groq 配置。请先运行 configure-ai.cmd 选 3。"
      Read-Host "按回车退出"
      exit 1
    }
    $model = if ($envMap.ContainsKey("GROQ_MODEL") -and $envMap["GROQ_MODEL"]) { $envMap["GROQ_MODEL"] } else { "openai/gpt-oss-20b" }
    Write-Env @{
      "AI_PROVIDER" = "groq"
      "AI_BASE_URL" = "https://api.groq.com/openai/v1"
      "AI_API_KEY" = $envMap["GROQ_API_KEY"]
      "AI_MODEL" = $model
    }
    Write-Host "已切换到 Groq（Key 未显示），模型：$model"
  }
  "4" {
    Write-Env @{ "AI_PROVIDER" = "offline" }
    Write-Host "已切换到离线引擎，0 费用。"
  }
  default {
    Write-Host "无效选择。"
    Read-Host "按回车退出"
    exit 1
  }
}

Write-Host ""
Write-Host "下一步：双击 stop.cmd，再双击 start.cmd，然后打开 http://127.0.0.1:3000/admin 查看 provider。"
Read-Host "按回车关闭"

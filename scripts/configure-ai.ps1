# 配置刷学后端 AI Provider。Key 只写本机 backend/.env，不显示、不发送到聊天。
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $root "backend\.env"

function Update-Env([hashtable]$values) {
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

function Read-Secret($prompt) {
  $secure = Read-Host $prompt -AsSecureString
  $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
  $value = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
  return $value
}

Write-Host "== 刷学后端 AI Key 配置 =="
Write-Host "1) Vercel AI Gateway（免费模型，但 Vercel 可能要求绑卡验证）"
Write-Host "2) Cloudflare Workers AI"
Write-Host "3) Groq（免费额度，速度快，不用绑卡）"
Write-Host "4) OpenAI-compatible（OpenAI / DeepSeek / Qwen / 其他）"
Write-Host "5) 离线引擎（不调用模型）"
$choice = (Read-Host "选择 1-5").Trim()

switch ($choice) {
  "1" {
    Write-Host ""
    Write-Host "Vercel Key 可以从 OpenCode 已保存的配置复用，也可以输入新的。"
    Write-Host "1) 复用 OpenCode 里的 Vercel Key（不显示 Key）"
    Write-Host "2) 输入新的 Vercel AI Gateway Key"
    $source = (Read-Host "选择 1-2").Trim()
    $key = ""
    if ($source -eq "1") {
      $ocPath = Join-Path $HOME ".config\opencode\opencode.json"
      if (Test-Path $ocPath) {
        $cfg = Get-Content $ocPath -Raw | ConvertFrom-Json
        $key = $cfg.provider.vercel.options.apiKey
      }
      if (-not $key) {
        Write-Host "没有找到 OpenCode 的 Vercel Key，请手动输入。"
        $key = Read-Secret "Vercel AI Gateway Key（输入不显示）"
      }
    } else {
      $key = Read-Secret "Vercel AI Gateway Key（输入不显示）"
    }
    if (-not $key) { Write-Host "Key 为空，已取消。"; Read-Host "按回车退出"; exit 1 }
    $model = (Read-Host "模型（回车 = nvidia/nemotron-3.5-lightning-free）").Trim()
    if (-not $model) { $model = "nvidia/nemotron-3.5-lightning-free" }
    Update-Env @{
      "AI_PROVIDER" = "custom"
      "AI_BASE_URL" = "https://ai-gateway.vercel.sh/v1"
      "AI_API_KEY" = $key
      "AI_MODEL" = $model
    }
    Write-Host "已写入 Vercel AI Gateway 配置（Key 未显示）。"
    Write-Host "注意：Vercel 未绑卡时，免费额度可能返回 403。"
  }
  "2" {
    $account = (Read-Host "Cloudflare Account ID").Trim()
    $token = Read-Secret "Cloudflare API Token（输入不显示）"
    $model = (Read-Host "模型（回车 = @cf/meta/llama-3.1-8b-instruct）").Trim()
    if (-not $model) { $model = "@cf/meta/llama-3.1-8b-instruct" }
    if (-not $account -or -not $token) { Write-Host "Account ID/Token 为空，已取消。"; Read-Host "按回车退出"; exit 1 }
    Update-Env @{
      "AI_PROVIDER" = "cloudflare"
      "CF_ACCOUNT_ID" = $account
      "CF_API_TOKEN" = $token
      "CF_MODEL" = $model
    }
    Write-Host "已写入 Cloudflare Workers AI 配置（Token 未显示）。"
  }
  "3" {
    Write-Host ""
    Write-Host "Groq Key 在 https://console.groq.com/keys 创建（免费额度，不用绑卡）。"
    $key = Read-Secret "Groq API Key（输入不显示）"
    if (-not $key) { Write-Host "Key 为空，已取消。"; Read-Host "按回车退出"; exit 1 }
    $model = (Read-Host "模型（回车 = openai/gpt-oss-20b）").Trim()
    if (-not $model) { $model = "openai/gpt-oss-20b" }
    Update-Env @{
      "AI_PROVIDER" = "groq"
      "AI_BASE_URL" = "https://api.groq.com/openai/v1"
      "AI_API_KEY" = $key
      "AI_MODEL" = $model
      "GROQ_MODEL" = $model
      "GROQ_API_KEY" = $key
    }
    Write-Host "已写入 Groq 配置（Key 未显示）。"
    Write-Host "可选模型：openai/gpt-oss-20b、openai/gpt-oss-120b、qwen/qwen3.8-27b、llama-3.3-70b-versatile"
  }
  "4" {
    $baseUrl = (Read-Host "Base URL（例如 https://api.openai.com/v1）").Trim()
    $key = Read-Secret "API Key（输入不显示）"
    $model = (Read-Host "模型名（例如 gpt-4o-mini / deepseek-chat）").Trim()
    if (-not $baseUrl -or -not $key -or -not $model) { Write-Host "配置不完整，已取消。"; Read-Host "按回车退出"; exit 1 }
    Update-Env @{
      "AI_PROVIDER" = "custom"
      "AI_BASE_URL" = $baseUrl
      "AI_API_KEY" = $key
      "AI_MODEL" = $model
    }
    Write-Host "已写入 OpenAI-compatible 配置（Key 未显示）。"
  }
  "5" {
    Update-Env @{ "AI_PROVIDER" = "offline" }
    Write-Host "已切换为离线引擎。"
  }
  default {
    Write-Host "无效选择。"
    Read-Host "按回车退出"
    exit 1
  }
}

Write-Host ""
Write-Host "下一步：双击 stop.cmd，再双击 start.cmd。"
Write-Host "然后打开 /admin 查看 provider；或告诉我，我只跑一次最小测试，不重复调用。"
Read-Host "按回车关闭"

# 把 Cloudflare Workers AI 接到刷学后端（Token 只写本机 .env）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $root "backend\.env"

Write-Host "== 刷学 · 连接 Cloudflare Workers AI =="
Write-Host "请先在 Cloudflare Dashboard 创建 API Token（权限：Workers AI）。"
Write-Host "Token 不会显示在屏幕，也不会写进前端或数据库。"
Write-Host ""

$account = (Read-Host "Cloudflare Account ID").Trim()
if (-not $account) {
  Write-Host "Account ID 不能为空。"
  Read-Host "按回车退出"
  exit 1
}

$secure = Read-Host "API Token（输入时不显示）" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
$token = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
if (-not $token) {
  Write-Host "Token 不能为空。"
  Read-Host "按回车退出"
  exit 1
}

$model = (Read-Host "模型（直接回车 = @cf/meta/llama-3.1-8b-instruct）").Trim()
if (-not $model) { $model = "@cf/meta/llama-3.1-8b-instruct" }

$map = @{
  "AI_PROVIDER" = "cloudflare"
  "CF_ACCOUNT_ID" = $account
  "CF_API_TOKEN" = $token
  "CF_MODEL" = $model
}

$lines = @()
if (Test-Path $envPath) { $lines = Get-Content -Path $envPath }
$result = New-Object System.Collections.Generic.List[string]
$seen = @{}
foreach ($line in $lines) {
  $matched = $false
  foreach ($key in $map.Keys) {
    if ($line -match "^\s*$([regex]::Escape($key))=") {
      $result.Add("$key=$($map[$key])")
      $seen[$key] = $true
      $matched = $true
      break
    }
  }
  if (-not $matched) { $result.Add($line) }
}
foreach ($key in $map.Keys) {
  if (-not $seen.ContainsKey($key)) { $result.Add("$key=$($map[$key])") }
}
[System.IO.File]::WriteAllLines($envPath, $result, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "已写入 backend/.env（AI_PROVIDER=cloudflare）。"
Write-Host "正在用一次极小请求验证 Token 和模型…"

$uri = "https://api.cloudflare.com/client/v4/accounts/$account/ai/v1/chat/completions"
$headers = @{ Authorization = "Bearer $token"; "Content-Type" = "application/json" }
$payload = @{
  model = $model
  messages = @(@{ role = "user"; content = "回复 OK 两个字母" })
  max_tokens = 8
  temperature = 0
} | ConvertTo-Json -Depth 6

try {
  $response = Invoke-RestMethod -Uri $uri -Method Post -Headers $headers -Body $payload -TimeoutSec 30
  $content = $response.choices[0].message.content
  Write-Host "验证成功：模型回复「$content」"
  Write-Host ""
  Write-Host "下一步：双击 shuaxue\stop.cmd，再双击 start.cmd。"
  Write-Host "然后打开 http://127.0.0.1:3000/admin 输入 ADMIN_TOKEN，查看 provider 是否变为 cloudflare。"
} catch {
  Write-Host "验证失败：$($_.Exception.Message)"
  Write-Host "请检查：Account ID、Token 权限是否为 Workers AI、模型名是否可用。"
  Write-Host "配置已写入，但后端仍是离线引擎，直到你重启并确认验证成功。"
}

Read-Host "按回车关闭"

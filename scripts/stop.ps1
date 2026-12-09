$ports = @(3000, 8000)
foreach ($port in $ports) {
  $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
  if ($conn) {
    Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
    Write-Host "已停止端口 $port（PID $($conn.OwningProcess)）"
  } else {
    Write-Host "端口 $port 没有运行"
  }
}

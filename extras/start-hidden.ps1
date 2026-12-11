# dsh-superagent 隐藏后台启动模板（Windows）
# 用法：按需替换下面三个变量后执行： pwsh -File start-hidden.ps1
#   $CliDir  = 固定版 dsh CLI 的安装前缀（npm install -g --prefix 的目录）
#   $Checkout= 插件源码目录（dsh plugin add 时 link: 的那个目录）
#   $GitBin  = Git for Windows 的 usr\bin（提供 bash / sh，worker 依赖）
$ErrorActionPreference = "Stop"
$CliDir   = "C:\Tools\dsh-superagent-cli"
$Checkout = "C:\Tools\dsh-superagent"
$GitBin   = "C:\Program Files\Git\usr\bin"

$env:GH_CONFIG_DIR = "$env:USERPROFILE\.config\gh-agent"     # agent 账号的 gh 配置目录（见指南第 5 节）
$env:PATH = "$GitBin;" + $env:PATH
$env:NO_PROXY = "127.0.0.1,localhost"
function Test-LocalPort([int]$port) {
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $iar = $client.BeginConnect("127.0.0.1", $port, $null, $null)
    if ($iar.AsyncWaitHandle.WaitOne(500)) { $client.EndConnect($iar); return $true }
  } catch { }
  finally { $client.Close() }
  return $false
}
# 有本地代理就给 git/gh 用；没有就走直连
if (Test-LocalPort 7890) {
  $env:HTTPS_PROXY = "http://127.0.0.1:7890"
  $env:HTTP_PROXY = "http://127.0.0.1:7890"
  Write-Output "[env] proxy 127.0.0.1:7890 detected"
} else {
  Write-Output "[env] direct connections"
}
$exists = Get-CimInstance Win32_Process -Filter "Name='node.exe'" |
  Where-Object { $_.CommandLine -like "*--profile*superagent*" }
if ($exists) {
  Write-Output ("already running (PID " + ($exists.ProcessId -join ", ") + ")")
  return
}
$cli = Join-Path $CliDir "node_modules\@deepseek-ai\dsh\lib\bin.js"
$log = Join-Path $Checkout "service.log"
$err = Join-Path $Checkout "service.err.log"
$p = Start-Process node -ArgumentList @($cli, "--profile", "superagent", "--no-open") `
  -WorkingDirectory $Checkout -WindowStyle Hidden `
  -RedirectStandardOutput $log -RedirectStandardError $err -PassThru
Write-Output ("started PID " + $p.Id + "; logs: " + $log + " / " + $err)

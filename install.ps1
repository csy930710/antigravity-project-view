[CmdletBinding()]
param(
  [string]$TargetDir = (Join-Path $env:USERPROFILE '.gemini\config\plugins\project-view')
)

$ErrorActionPreference = 'Stop'

$sourceDir = Join-Path $PSScriptRoot 'plugins\project-view'
if (-not (Test-Path (Join-Path $sourceDir 'plugin.json'))) {
  throw "找不到插件源目录: $sourceDir"
}

New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null

# 清理目标目录后再复制，排除缓存与运行数据目录
Get-ChildItem -Path $TargetDir -Force | Remove-Item -Recurse -Force
Get-ChildItem -Path $sourceDir -Force |
  Where-Object { $_.Name -notin @('__pycache__', '.data') } |
  Copy-Item -Destination $TargetDir -Recurse -Force

Write-Host "已安装/同步插件到: $TargetDir" -ForegroundColor Green

# 如果当前处于 Antigravity 终端环境，自动触发刷新 MCP 服务器
if ($env:ANTIGRAVITY_LS_ADDRESS) {
  $headers = @{}
  if ($env:ANTIGRAVITY_CSRF_TOKEN) {
    $headers['x-codeium-csrf-token'] = $env:ANTIGRAVITY_CSRF_TOKEN
  }
  try {
    $body = @{ serverName = 'project-view_project-view' } | ConvertTo-Json -Compress
    Invoke-RestMethod -Method Post `
      -Uri "http://$($env:ANTIGRAVITY_LS_ADDRESS)/exa.language_server_pb.LanguageServerService/RefreshMcpServers" `
      -ContentType 'application/json' `
      -Headers $headers `
      -Body $body | Out-Null
    Write-Host "已通知 Antigravity 刷新 MCP 服务 (project-view_project-view)。" -ForegroundColor Cyan
  } catch {
    Write-Warning "自动刷新 MCP 服务失败（若是首次安装或刚启动可忽略，请在 Plugins > Installed 手动确认）：$_"
  }
}

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
. (Join-Path $PSScriptRoot 'activate_windows.ps1')
Write-Host 'Starting local API Gateway/Lambda emulator at http://127.0.0.1:8000.' -ForegroundColor Cyan
Write-Host 'Docker Desktop must be running. The local API still uses your configured AWS account resources.' -ForegroundColor Yellow
sam local start-api --port 8000

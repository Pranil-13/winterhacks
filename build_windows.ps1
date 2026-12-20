$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
. (Join-Path $PSScriptRoot 'activate_windows.ps1')

Write-Host 'Validating SAM template...' -ForegroundColor Yellow
sam validate --lint
Write-Host 'Building SAM application...' -ForegroundColor Yellow
sam build
Write-Host 'SAM build completed.' -ForegroundColor Green

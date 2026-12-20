$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$venvScripts = Join-Path $PSScriptRoot '.venv\Scripts'
if (-not (Test-Path (Join-Path $venvScripts 'python.exe'))) {
    throw 'The .venv does not exist. Run .\setup_windows.ps1 first.'
}
$env:VIRTUAL_ENV = Join-Path $PSScriptRoot '.venv'
$env:Path = "$venvScripts;$env:Path"
Write-Host "Activated WinterDrop .venv: $env:VIRTUAL_ENV" -ForegroundColor Green
python --version
pip --version

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
<<<<<<< HEAD
$venvScripts = Join-Path $PSScriptRoot '.venv\Scripts'
if (-not (Test-Path (Join-Path $venvScripts 'python.exe'))) {
    throw 'The .venv does not exist. Run .\setup_windows.ps1 first.'
}
$env:VIRTUAL_ENV = Join-Path $PSScriptRoot '.venv'
$env:Path = "$venvScripts;$env:Path"
Write-Host "Activated WinterDrop .venv: $env:VIRTUAL_ENV" -ForegroundColor Green
python --version
pip --version
=======
$VenvDir = Join-Path $PSScriptRoot '.venv'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$VenvScripts = Join-Path $VenvDir 'Scripts'
if (-not (Test-Path $VenvPython)) { throw 'Project .venv is missing. Run .\setup_windows.ps1 first.' }
$env:VIRTUAL_ENV = $VenvDir
$env:Path = "$VenvScripts;$env:Path"
Write-Host "Activated WinterDrop .venv: $VenvDir" -ForegroundColor Green
python --version
python -m pip --version
>>>>>>> efcc4ac (debugged)

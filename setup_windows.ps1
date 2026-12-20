$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

Write-Host "== WinterDrop: Windows Python environment setup ==" -ForegroundColor Cyan

# SAM template declares Runtime: python3.12. Use the same interpreter locally.
try {
    $pyVersion = & py -3.12 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
} catch {
    throw "Python 3.12 was not found. Install Python 3.12 (64-bit), enable the Python Launcher, then rerun .\setup_windows.ps1."
}
if ($pyVersion.Trim() -ne '3.12') {
    throw "Expected Python 3.12, found '$pyVersion'. Install Python 3.12 to match template.yaml."
}

if (-not (Test-Path '.venv\Scripts\python.exe')) {
    Write-Host 'Creating project virtual environment (.venv)...' -ForegroundColor Yellow
    & py -3.12 -m venv .venv
}

$venvScripts = Join-Path $PSScriptRoot '.venv\Scripts'
$python = Join-Path $venvScripts 'python.exe'
$pip = Join-Path $venvScripts 'pip.exe'
if (-not (Test-Path $python) -or -not (Test-Path $pip)) {
    throw "Virtual environment creation did not produce python.exe and pip.exe under $venvScripts. Run: py -3.12 -m ensurepip --upgrade"
}

# Put venv first so SAM's PythonPipBuilder finds the Python 3.12 interpreter and its pip.
$env:VIRTUAL_ENV = Join-Path $PSScriptRoot '.venv'
$env:Path = "$venvScripts;$env:Path"

Write-Host 'Upgrading pip tooling inside .venv...' -ForegroundColor Yellow
& $python -m pip install --upgrade pip setuptools wheel
Write-Host 'Installing pinned backend dependencies...' -ForegroundColor Yellow
& $python -m pip install --requirement (Join-Path $PSScriptRoot 'backend\requirements.txt')

Write-Host 'Checking interpreter and pip resolution...' -ForegroundColor Yellow
& python --version
& pip --version
& $python -c "import boto3, botocore; print('boto3', boto3.__version__); print('botocore', botocore.__version__)"

Write-Host 'Running backend tests...' -ForegroundColor Yellow
Push-Location (Join-Path $PSScriptRoot 'backend')
try {
    & $python -m unittest -v
    & $python -m py_compile app.py
} finally {
    Pop-Location
}

Write-Host ''
Write-Host 'Setup complete. The .venv is ready for SAM.' -ForegroundColor Green
Write-Host 'IMPORTANT: In THIS PowerShell window, run: . .\activate_windows.ps1' -ForegroundColor Cyan
Write-Host 'Then run: sam build' -ForegroundColor Cyan

<<<<<<< HEAD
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
=======
param([switch]$ReinstallFrontend)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$Root = (Resolve-Path '.').Path
$VenvDir = Join-Path $Root '.venv'
$VenvPython = Join-Path $VenvDir 'Scripts\python.exe'
$VenvScripts = Join-Path $VenvDir 'Scripts'

Write-Host '=== WinterDrop Windows setup ===' -ForegroundColor Cyan

# The packaged .venv is a Windows-only convenience cache. Python virtual
# environments are not portable; recreate it automatically if its recorded path differs.
try {
    $installedVersion = & py -3.12 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
    if ($LASTEXITCODE -ne 0 -or $installedVersion.Trim() -ne '3.12') { throw 'Python 3.12 launcher check failed.' }
} catch {
    throw 'Python 3.12 (64-bit) is required. Install it with: winget install -e --id Python.Python.3.12 ; then reopen PowerShell.'
}

$RecreateVenv = -not (Test-Path $VenvPython)
if (-not $RecreateVenv) {
    try {
        $VenvVersion = & $VenvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
        $VenvPrefix = & $VenvPython -c "import os,sys; print(os.path.normcase(os.path.abspath(sys.prefix)))"
        $ExpectedPrefix = [System.IO.Path]::GetFullPath($VenvDir).ToLowerInvariant()
        if ($LASTEXITCODE -ne 0 -or $VenvVersion.Trim() -ne '3.12' -or $VenvPrefix.Trim().ToLowerInvariant() -ne $ExpectedPrefix) {
            $RecreateVenv = $true
        }
        $Cfg = Join-Path $VenvDir 'pyvenv.cfg'
        if (Test-Path $Cfg) {
            $CommandLine = (Get-Content $Cfg | Where-Object { $_ -match '^command\s*=' } | Select-Object -First 1)
            if ($CommandLine -and $CommandLine -notlike "*$VenvDir*") { $RecreateVenv = $true }
        }
    } catch { $RecreateVenv = $true }
}

if ($RecreateVenv) {
    if (Test-Path $VenvDir) {
        Write-Host 'Recreating the non-portable .venv for this extraction path...' -ForegroundColor Yellow
        Remove-Item -LiteralPath $VenvDir -Recurse -Force
    }
    & py -3.12 -m venv $VenvDir
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $VenvPython)) { throw 'Could not create .venv. Check the Python 3.12 installation.' }
}

$env:VIRTUAL_ENV = $VenvDir
$env:Path = "$VenvScripts;$env:Path"

Write-Host 'Installing pinned Python dependencies...' -ForegroundColor Yellow
& $VenvPython -m ensurepip --upgrade
if ($LASTEXITCODE -ne 0) { throw 'ensurepip failed.' }
& $VenvPython -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) { throw 'Python packaging tools could not be upgraded.' }
& $VenvPython -m pip install --requirement (Join-Path $Root 'backend\requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Backend dependencies could not be installed.' }
& $VenvPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Python dependency check failed.' }

Write-Host 'Running backend tests...' -ForegroundColor Yellow
& $VenvPython -m unittest discover -s (Join-Path $Root 'backend') -p 'test_*.py' -v
if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed. Setup has stopped.' }
& $VenvPython -m py_compile (Join-Path $Root 'backend\app.py')
if ($LASTEXITCODE -ne 0) { throw 'Backend Python compilation failed.' }

if (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw 'Node.js 20 or 22 and npm are required. Install Node.js LTS, reopen PowerShell and rerun setup.'
}
$Frontend = Join-Path $Root 'frontend'
$NodeModulesOk = (Test-Path (Join-Path $Frontend 'node_modules\vite\bin\vite.js')) -and (Test-Path (Join-Path $Frontend 'node_modules\typescript\bin\tsc'))
if ($ReinstallFrontend -or -not $NodeModulesOk) {
    Write-Host 'Installing frontend packages from package-lock.json (npm ci)...' -ForegroundColor Yellow
    Push-Location $Frontend
    try {
        npm ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed. Check internet access and package-lock.json.' }
    } finally { Pop-Location }
}

Write-Host 'Checking frontend dependency tree, TypeScript and production build...' -ForegroundColor Yellow
Push-Location $Frontend
try {
    npm ls --depth=0
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'Frontend dependency tree is inconsistent; repairing it from package-lock.json with npm ci...' -ForegroundColor Yellow
        npm ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'Automatic frontend dependency repair (npm ci) failed. Check network access and package-lock.json.' }
        npm ls --depth=0
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency tree is still inconsistent after npm ci.' }
    }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend production build failed.' }
} finally { Pop-Location }

Write-Host ''
Write-Host 'WINTERDROP SETUP PASSED.' -ForegroundColor Green
Write-Host 'Python environment: .venv (Python 3.12)' -ForegroundColor Green
Write-Host 'Backend tests: passed' -ForegroundColor Green
Write-Host 'Frontend production build: passed' -ForegroundColor Green
Write-Host 'Next: run .\deploy_all_windows.ps1 to validate and deploy the existing AWS stack.' -ForegroundColor Cyan
>>>>>>> efcc4ac (debugged)

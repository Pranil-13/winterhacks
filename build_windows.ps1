$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
. (Join-Path $PSScriptRoot 'activate_windows.ps1')
<<<<<<< HEAD

Write-Host 'Validating SAM template...' -ForegroundColor Yellow
sam validate --lint
Write-Host 'Building SAM application...' -ForegroundColor Yellow
sam build
Write-Host 'SAM build completed.' -ForegroundColor Green
=======
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

Write-Host '1/4 Checking Python dependencies...' -ForegroundColor Cyan
& $Python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Python dependency check failed.' }
Write-Host '2/4 Running backend tests...' -ForegroundColor Cyan
& $Python -m unittest discover -s (Join-Path $PSScriptRoot 'backend') -p 'test_*.py' -v
if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
Write-Host '3/4 Validating SAM template...' -ForegroundColor Cyan
sam validate --lint
if ($LASTEXITCODE -ne 0) { throw 'SAM template validation failed.' }
Write-Host '4/4 Building Lambda deployment artifacts...' -ForegroundColor Cyan
sam build
if ($LASTEXITCODE -ne 0) { throw 'SAM build failed.' }
Write-Host 'All local checks and SAM build passed.' -ForegroundColor Green
>>>>>>> efcc4ac (debugged)

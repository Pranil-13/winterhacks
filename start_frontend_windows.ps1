$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw 'Project .venv is missing. Run .\setup_windows.ps1 first.' }

Write-Host 'Refreshing the frontend API and Cognito configuration from the deployed AWS stack...' -ForegroundColor Cyan
& $Python .\configure_frontend.py winterdrop ap-south-1
if ($LASTEXITCODE -ne 0) { throw 'Could not configure the frontend. Check AWS credentials and the winterdrop stack.' }

Push-Location .\frontend
try {
    if (-not (Test-Path '.\node_modules\vite\bin\vite.js')) {
        Write-Host 'Frontend packages are missing; installing from package-lock.json...' -ForegroundColor Yellow
        npm ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed. Check internet access, Node.js and package-lock.json.' }
    }
    npm run dev
    if ($LASTEXITCODE -ne 0) { throw 'Vite development server stopped with an error.' }
} finally { Pop-Location }

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

# Always run setup: it detects and repairs a non-portable/moved .venv, checks
# dependencies, runs tests, and builds the React production bundle.
Write-Host '1/5 Running complete local setup and verification...' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'setup_windows.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Local setup/verification failed. AWS deployment stopped.' }

Write-Host '2/5 Validating AWS credentials and tools...' -ForegroundColor Cyan
if (-not (Get-Command aws -ErrorAction SilentlyContinue)) { throw 'AWS CLI v2 is missing.' }
if (-not (Get-Command sam -ErrorAction SilentlyContinue)) { throw 'AWS SAM CLI is missing.' }
aws sts get-caller-identity | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'AWS credentials are not valid. Run aws configure or select the correct AWS profile.' }

Write-Host '3/5 Validating and building SAM...' -ForegroundColor Cyan
sam validate --lint
if ($LASTEXITCODE -ne 0) { throw 'SAM validation failed. AWS deployment stopped.' }
sam build
if ($LASTEXITCODE -ne 0) { throw 'SAM build failed. AWS deployment stopped.' }

Write-Host '4/5 Updating the existing winterdrop stack...' -ForegroundColor Cyan
Write-Host 'Inspect the CloudFormation change set before approval. Do not approve a change that replaces/deletes the existing UserPool, UserPoolClient, DonorsTable, RequestsTable, ReservationsTable, FrontendBucket or FrontendDistribution.' -ForegroundColor Yellow
sam deploy
if ($LASTEXITCODE -ne 0) { throw 'SAM deployment failed. Frontend upload was not started.' }

Write-Host '5/5 Rebuilding and publishing the frontend...' -ForegroundColor Cyan
& (Join-Path $PSScriptRoot 'deploy_frontend_windows.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Frontend deployment failed.' }
Write-Host 'WinterDrop update completed. Run .\scripts\smoke-test-windows.ps1 and follow DEPLOYMENT_GUIDE.md.' -ForegroundColor Green

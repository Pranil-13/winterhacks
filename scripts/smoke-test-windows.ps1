$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$Region = 'ap-south-1'
$StackStatus = aws cloudformation describe-stacks --stack-name winterdrop --region $Region --query "Stacks[0].StackStatus" --output text
if ($LASTEXITCODE -ne 0) { throw 'Could not read the winterdrop CloudFormation stack.' }
if ($StackStatus -notin @('CREATE_COMPLETE', 'UPDATE_COMPLETE')) { throw "Stack is not ready. Current status: $StackStatus" }
$ApiUrl = aws cloudformation describe-stacks --stack-name winterdrop --region $Region --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue | [0]" --output text
$WebsiteUrl = aws cloudformation describe-stacks --stack-name winterdrop --region $Region --query "Stacks[0].Outputs[?OutputKey=='WebsiteUrl'].OutputValue | [0]" --output text
if ($LASTEXITCODE -ne 0 -or -not $ApiUrl -or -not $WebsiteUrl) { throw 'Required API or website outputs are missing.' }
Write-Host "Stack: $StackStatus" -ForegroundColor Green
Write-Host "Checking API health: $ApiUrl/health" -ForegroundColor Cyan
$Health = Invoke-RestMethod -Method Get -Uri "$($ApiUrl.TrimEnd('/'))/health" -TimeoutSec 20
if (-not $Health.ok) { throw 'API health endpoint did not return ok=true.' }
Write-Host "API health: OK ($($Health.service))" -ForegroundColor Green
Write-Host "Website URL: $WebsiteUrl" -ForegroundColor Green
Write-Host 'Open the website URL in an Incognito browser and test sign-in plus the live workflows from DEPLOYMENT_GUIDE.md.' -ForegroundColor Cyan

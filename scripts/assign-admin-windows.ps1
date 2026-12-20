param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Email
)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$Region = 'ap-south-1'
$PoolId = aws cloudformation describe-stacks --stack-name winterdrop --region $Region --query "Stacks[0].Outputs[?OutputKey=='UserPoolId'].OutputValue | [0]" --output text
if ($LASTEXITCODE -ne 0 -or -not $PoolId -or $PoolId -eq 'None') { throw 'Could not retrieve UserPoolId from the winterdrop CloudFormation stack.' }
Write-Host "Adding $Email to the ADMINS Cognito group in $PoolId..." -ForegroundColor Cyan
aws cognito-idp admin-add-user-to-group --user-pool-id $PoolId --username $Email --group-name ADMINS --region $Region
if ($LASTEXITCODE -ne 0) { throw 'Could not add the user to ADMINS. Confirm that the account has signed up and verified its email.' }
Write-Host 'Admin role assigned. Sign out of WinterDrop and sign in again so Cognito issues a token with the ADMINS group claim.' -ForegroundColor Green

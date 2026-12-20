$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$Region = 'ap-south-1'
$Stack = 'winterdrop'

Write-Host 'Reading deployed WinterDrop outputs...' -ForegroundColor Cyan
$OutputsJson = aws cloudformation describe-stacks --stack-name $Stack --region $Region --query "Stacks[0].Outputs" --output json
if ($LASTEXITCODE -ne 0) { throw 'Could not read CloudFormation outputs. Deploy the SAM stack first.' }
$Outputs = $OutputsJson | ConvertFrom-Json
$Bucket = ($Outputs | Where-Object OutputKey -eq 'FrontendBucketName').OutputValue
$Distribution = ($Outputs | Where-Object OutputKey -eq 'FrontendDistributionId').OutputValue
$ApiUrl = ($Outputs | Where-Object OutputKey -eq 'ApiUrl').OutputValue
if (-not $Bucket -or -not $Distribution -or -not $ApiUrl) {
    throw 'Frontend hosting outputs are missing. Update the stack with sam build and sam deploy first.'
}

Write-Host 'Configuring Cognito and API endpoint...' -ForegroundColor Yellow
python .\configure_frontend.py $Stack $Region
if ($LASTEXITCODE -ne 0) { throw 'Frontend configuration failed.' }

Push-Location .\frontend
try {
    Write-Host 'Installing frontend dependencies...' -ForegroundColor Yellow
    npm ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
    Write-Host 'Building production frontend...' -ForegroundColor Yellow
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
} finally { Pop-Location }

Write-Host 'Uploading website to private S3 origin...' -ForegroundColor Yellow
aws s3 sync .\frontend\dist "s3://$Bucket" --delete --region $Region
if ($LASTEXITCODE -ne 0) { throw 'S3 upload failed.' }
Write-Host 'Invalidating CloudFront cache...' -ForegroundColor Yellow
$InvalidationJson = aws cloudfront create-invalidation --distribution-id $Distribution --paths '/*' --output json
if ($LASTEXITCODE -ne 0) { throw 'CloudFront invalidation could not be created.' }
$Invalidation = $InvalidationJson | ConvertFrom-Json
$InvalidationId = $Invalidation.Invalidation.Id
if (-not $InvalidationId) { throw 'CloudFront did not return an invalidation ID.' }
Write-Host "Waiting for CloudFront invalidation $InvalidationId to complete..." -ForegroundColor Yellow
aws cloudfront wait invalidation-completed --distribution-id $Distribution --id $InvalidationId
if ($LASTEXITCODE -ne 0) { throw 'CloudFront invalidation did not complete successfully.' }
$Website = ($Outputs | Where-Object OutputKey -eq 'WebsiteUrl').OutputValue
Write-Host "WinterDrop frontend deployed and cache invalidated: $Website" -ForegroundColor Green

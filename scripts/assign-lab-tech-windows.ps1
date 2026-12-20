param(
    [Parameter(Mandatory = $true)]
    [string]$Email
)
$ErrorActionPreference = 'Stop'
$Region = 'ap-south-1'
$StackName = 'winterdrop'
$PoolId = aws cloudformation describe-stacks --stack-name $StackName --region $Region --query "Stacks[0].Outputs[?OutputKey=='UserPoolId'].OutputValue | [0]" --output text
if (-not $PoolId -or $PoolId -eq 'None') { throw 'Could not find the Cognito User Pool ID. Deploy the updated WinterDrop stack first.' }
Write-Host "About to grant LAB_TECHS to $Email in User Pool $PoolId." -ForegroundColor Yellow
Write-Host 'Only do this after verifying that the person is an authorized technician affiliated with a licensed provider.' -ForegroundColor Yellow
$Confirm = Read-Host 'Type GRANT to continue'
if ($Confirm -cne 'GRANT') { throw 'Cancelled. No role was granted.' }
aws cognito-idp admin-add-user-to-group --user-pool-id $PoolId --username $Email --group-name LAB_TECHS --region $Region
if ($LASTEXITCODE -ne 0) { throw 'Cognito role assignment failed.' }
Write-Host 'LAB_TECHS role granted. The technician must sign out and sign in again.' -ForegroundColor Green

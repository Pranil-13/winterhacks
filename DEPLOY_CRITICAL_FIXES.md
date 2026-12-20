# Apply the WinterDrop critical fixes (Windows)

These are update instructions for the existing `winterdrop` stack. Do not delete the stack. The update adds two DynamoDB GSIs and retains existing data tables and Cognito User Pool if the stack is later removed.

## 1. Open PowerShell in this project folder

The folder must contain `template.yaml` and `samconfig.toml`.

## 2. Activate the existing virtual environment

```powershell
. .\.venv\Scripts\Activate.ps1
```

## 3. Validate and test before deployment

```powershell
sam validate --lint
```

```powershell
python -m unittest discover -s backend -v
```

Expected backend result: `Ran 16 tests` and `OK`.

## 4. Build and update the existing AWS stack

```powershell
sam build
```

```powershell
sam deploy
```

Review the CloudFormation changeset. It should update the existing tables to add:
- `BankCreatedIndex` on Requests
- `DonorReservationsIndex` on Reservations

Do not approve a changeset that proposes deleting or replacing the Cognito User Pool or any data table. The template includes Retain policies, but always inspect the changeset.

Wait until CloudFormation reports `UPDATE_COMPLETE`. DynamoDB indexes can take time to become ACTIVE as part of the stack update.

## 5. Rebuild and publish the frontend

From the project root:

```powershell
.\deploy_frontend_windows.ps1
```

This retrieves current stack outputs, regenerates the Amplify output file and API URL, runs `npm ci`, builds the frontend, syncs `dist` to the private S3 bucket and invalidates CloudFront.

## 6. Test on the public website

Open the `WebsiteUrl` output in a private/incognito browser window. Sign in with a test donor account, open **My pledges**, and verify it shows an empty state before a pledge. Do not use real patient or emergency data for testing.

Then complete the test flow with a verified test blood-bank account:
1. Save a donor profile with an opted-out test phone number (SMS consent off).
2. Create a test request from an account already assigned to Cognito group `BLOOD_BANKS`.
3. Sign in as a matching donor inside the configured radius.
4. Pledge once and confirm the reservation appears in **My pledges**.
5. Cancel the pledge and verify the request counter decreases.
6. Repeat with two test donors and verify the request closes at capacity.

## 7. Check the health endpoint

Use the deployed API URL from CloudFormation outputs and append `/health`. It should return a small JSON response with `ok: true` without a Cognito token.

## Notes

- `sam deploy` updates backend infrastructure; the frontend deployment script republishes React after the backend update.
- The frontend deployment script does not create or delete data tables.
- SMS delivery is not a prerequisite for testing the pledge flow. Keep test SMS consent disabled unless you have a compliant, permitted test setup.

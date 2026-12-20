# WinterDrop — AWS Serverless MVP

WinterDrop connects donors who have explicitly opted into alerts with urgent requests from blood banks that have been independently verified by the project administrator.

**This is a hackathon demonstration, not a clinical or operational blood-bank system.** A pledge is not a donation or a guarantee of medical eligibility. Blood-bank professionals must determine component compatibility, donor eligibility, testing, appointment acceptance and whether a donation was completed. Do not use this MVP for emergency dispatch or clinical decisions.

## What is included

- React + TypeScript + Vite frontend with Cognito sign-up, email confirmation and sign-in.
- AWS SAM/CloudFormation infrastructure for Cognito, API Gateway, Lambda, three DynamoDB tables, SNS and scheduled expiry.
- Authenticated donor profile creation and update.
- Admin-controlled Cognito groups: `ADMINS` and `BLOOD_BANKS`.
- Verified-bank request creation and bank-owned request dashboard.
- Exact blood-group filtering and Haversine distance checks.
- Consent-gated, best-effort SNS SMS notifications.
- Atomic pledge creation and cancellation using DynamoDB transactions.
- Bank-only donation confirmation using a transaction.
- Automatic request expiry sweep every five minutes.
- Offline backend logic tests.

## Repository layout

```text
winterdrop/
  backend/app.py             Lambda API and expiry handler
  backend/requirements.txt   Lambda dependencies
  backend/test_logic.py      Offline logic tests
  frontend/src/App.tsx       React application
  frontend/src/main.tsx      Amplify bootstrap
  frontend/src/style.css     UI styling
  template.yaml              AWS SAM infrastructure
  configure_frontend.py      Pulls deployed stack outputs into frontend config
```

## Prerequisites

Install these before starting:

1. AWS account and an IAM identity permitted to create CloudFormation stacks, IAM roles/policies, Lambda, API Gateway, Cognito, DynamoDB, SNS and EventBridge rules.
2. AWS CLI v2.
3. AWS SAM CLI.
4. Python 3.12.
5. Node.js 20 or newer and npm.

The commands below use `ap-south-1` (Mumbai). Confirm service availability and your account's SMS configuration before relying on SMS.

## A. Configure and verify AWS access

Open a terminal in the extracted `winterdrop` project directory:

```bash
aws configure
aws configure set region ap-south-1
aws sts get-caller-identity
sam --version
python --version
node --version
npm --version
```

`aws sts get-caller-identity` must return your AWS account and caller ARN. Do not paste access keys into source files, `.env` files, screenshots or GitHub. Do not commit AWS credentials.

## B. Create the Python virtual environment (Windows PowerShell)

The Lambda runtime in `template.yaml` is **Python 3.12**, so use Python 3.12 locally too. Do not use a global Python installation for this project. From the project root (the directory containing `template.yaml`), run:

```powershell
.\setup_windows.ps1
. .\activate_windows.ps1
```

The setup script creates `.venv`, upgrades pip tooling inside it, installs the pinned backend requirements, runs the backend unit tests and compiles `app.py`. The activation script prepends `.venv\Scripts` to `PATH`; this is important because SAM's Python dependency builder needs to find both the matching Python interpreter and `pip` on `PATH`.

If PowerShell blocks local scripts for this session, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup_windows.ps1
. .\activate_windows.ps1
```

Check that both commands resolve inside the project environment:

```powershell
python --version
where.exe python
pip --version
where.exe pip
```

The first paths returned by `where.exe` should be under `winterdrop\.venv\Scripts`. The Python version should be 3.12.x. Keep using the same PowerShell window for SAM commands, or reactivate the environment in any new window.

To rerun backend tests later:

```powershell
Push-Location backend
python -m unittest -v
python -m py_compile app.py
Pop-Location
```

These tests check local logic only; they do not contact AWS or prove that deployed IAM, Cognito, DynamoDB transactions or SMS delivery work.

## C. Build and deploy the AWS backend

From the project root, with `.venv` activated:

```powershell
sam validate --lint
sam build
sam deploy --guided
```

Do not run `sam build` from a terminal where the project `.venv` is not activated. If SAM reports that it cannot find a Python runtime containing pip, run `. .\activate_windows.ps1` and retry.

Use these answers for the first deployment:

- Stack name: `winterdrop`
- AWS Region: `ap-south-1`
- Confirm changes before deploy: `Y`
- Allow SAM CLI IAM role creation: `Y`
- Disable rollback: `N`
- Save arguments to SAM configuration: `Y`

Review the change set and the IAM permissions before approving. The deployment creates billable AWS resources. DynamoDB uses on-demand billing; Lambda, API Gateway, SNS and other services may incur charges. Set an AWS Budget alert before testing. The SNS SMS spend limit is separate from an AWS Budget.

After deployment, inspect outputs:

```bash
aws cloudformation describe-stacks \
  --stack-name winterdrop \
  --region ap-south-1 \
  --query "Stacks[0].Outputs" \
  --output table
```

You should see `ApiUrl`, `UserPoolId`, `UserPoolClientId`, `Region`, `FrontendBucketName`, `FrontendDistributionId` and `WebsiteUrl`. The stack provisions a private S3 bucket and a CloudFront HTTPS distribution; the bucket is not public. If the stack fails, open CloudFormation → `winterdrop` → Events and read the first `CREATE_FAILED` event. Do not repeatedly redeploy without fixing the first failure.

## D. Configure and run the frontend locally

Run this from the project root, not from `frontend/`:

```powershell
python configure_frontend.py winterdrop ap-south-1
Push-Location frontend
npm install
npm run build
npm run dev
```

Open the local URL Vite prints (usually `http://localhost:5173`). If the build fails, stop and fix it before deploying the website. `configure_frontend.py` reads CloudFormation outputs and writes:

- `frontend/src/amplify_outputs.json`
- `frontend/.env.local` with `VITE_API_URL`

Those files contain public Cognito client configuration and the API endpoint, not AWS secret access keys. The generated `amplify_outputs.json` follows the Amplify Gen 2 output-file schema: root `version: "1"` and lowercase `auth.aws_region`, `auth.user_pool_id`, and `auth.user_pool_client_id`. This is the format consumed by `Amplify.configure(outputs)`. Do not substitute the separate programmatic `Auth.Cognito` ResourcesConfig shape. Do not put secret AWS credentials in Vite variables; all `VITE_*` variables are visible to browsers.


### Repair an existing deployment that says “Auth UserPool not configured”

This error in the earlier repair package was caused by a mismatch between two different Amplify configuration formats. The frontend imports an `amplify_outputs.json` file and calls `Amplify.configure(outputs)`, so the file must use the Amplify Gen 2 output schema with `version: "1"` and lowercase snake_case auth fields. The corrected `configure_frontend.py` now generates that exact schema.

If your `winterdrop` CloudFormation stack and CloudFront distribution already exist, **do not delete the stack and do not run `sam deploy` again just to fix this authentication error**. From the project root, run:

```powershell
python .\configure_frontend.py winterdrop ap-south-1
.\deploy_frontend_windows.ps1
```

The deployment script re-reads the current AWS outputs, regenerates the corrected Cognito file, runs `npm ci` and `npm run build`, uploads the new `dist` folder to the existing private S3 bucket, and invalidates CloudFront. After it completes, open the existing `WebsiteUrl` in an Incognito window or hard-refresh with `Ctrl+Shift+R`.

### Publish the website to AWS (S3 + CloudFront)

After the backend stack has been deployed/updated and the outputs above exist, run this from the project root in PowerShell:

```powershell
.\deploy_frontend_windows.ps1
```

The script reads the stack outputs, writes the Cognito/API configuration, runs `npm ci` and `npm run build`, uploads `frontend\dist` to the private S3 bucket, and invalidates CloudFront. The public HTTPS address is the `WebsiteUrl` stack output. The first CloudFront deployment can take several minutes. If your IAM identity cannot create CloudFront/S3 resources, ask the account administrator to grant the required CloudFormation permissions rather than making the bucket public.

## E. Create the first admin account

1. In the web app, select **Create account**.
2. Use an email address you control and a password that meets the Cognito password policy.
3. Retrieve the email verification code and verify the account.
4. Sign in once, then sign out.
5. In a separate terminal, set the User Pool ID from the stack output and add this user to the `ADMINS` group:

```bash
aws cognito-idp admin-add-user-to-group \
  --user-pool-id YOUR_USER_POOL_ID \
  --username admin@example.com \
  --group-name ADMINS \
  --region ap-south-1
```

The username is normally the email because the pool uses email as its username attribute. Sign out and sign in again after group membership changes so the new ID token contains the group claim.

## F. Verify and onboard a blood bank

1. Independently verify the institution and the representative. For a demo, use a clearly labelled test institution; do not impersonate a real blood bank.
2. Have the representative create an account and verify its email.
3. Add that account to `BLOOD_BANKS` using the admin AWS identity:

```bash
aws cognito-idp admin-add-user-to-group \
  --user-pool-id YOUR_USER_POOL_ID \
  --username bank@example.com \
  --group-name BLOOD_BANKS \
  --region ap-south-1
```

4. Sign out and back in as the bank user.
5. Open **Blood bank**, enter the institution name and its coordinates, choose the requested blood group, units and radius, then publish.

Only an administrator with AWS permissions should manage Cognito groups. The website does not allow users to self-assign bank or admin privileges.

## G. Onboard a donor

1. Create a separate donor account and verify the email.
2. Sign in and open **My donor profile**.
3. Select the donor's self-reported blood group.
4. Enter a phone number in E.164 format, e.g. `+919876543210`, only if they choose SMS alerts.
5. Tick the explicit SMS-consent checkbox only after reading the consent wording.
6. Use **Use my current location** or enter coordinates. Browser geolocation requires localhost or HTTPS and user permission.
7. Save the profile.

The app currently uses exact blood-group equality as a conservative notification/claim filter. It is not a compatibility determination. A blood bank must assess actual compatibility and eligibility using its clinical procedures.

## H. End-to-end acceptance test

Use two separate browser profiles or one normal and one private window so donor and bank sessions do not overwrite each other.

1. Sign in as the verified bank user and publish a test request for one unit, using a clearly identified demo/test scenario and coordinates near the donor.
2. Sign in as the donor, save a matching blood group and nearby coordinates, and open **Urgent requests**.
3. Confirm the request appears only when the donor matches the request blood group and is within the radius.
4. Click **Pledge a donation slot** once. The counter should increase.
5. Try to pledge again from the same donor. The API should reject the duplicate.
6. Try with a different blood group or a donor outside the radius. The API should reject the claim.
7. For a request with one required unit, verify the request closes after the first successful pledge and cannot be overbooked.
8. Sign in as the bank and confirm the donor only after a real test appointment/donation simulation. Confirmation changes the reservation status and increments the confirmed counter atomically.
9. Test expiry by creating a short-lived request (the current UI sets 24 hours; for a test, use the API with `hoursOpen: 1`) and invoke the expiry Lambda manually after its expiry, or wait for the five-minute scheduled run.
10. Review Lambda logs in CloudWatch and API Gateway responses if any step fails.

To manually invoke the expiry Lambda, find its physical name:

```bash
aws cloudformation list-stack-resources \
  --stack-name winterdrop --region ap-south-1 \
  --query "StackResourceSummaries[?ResourceType=='AWS::Lambda::Function'].PhysicalResourceId" \
  --output table
```

Invoke the function whose logical resource is `ExpirerFunction` (use `describe-stack-resource` if needed):

```bash
aws lambda invoke --function-name YOUR_EXPIRER_FUNCTION_NAME \
  --payload '{}' --region ap-south-1 response.json
cat response.json
```

## I. SMS setup caveats

SMS is best-effort and must not be the only way a donor learns about a request. SNS SMS availability, spend limits, origination identity, production access, destination-country restrictions and India telecom/DLT requirements can prevent delivery. Before any real SMS:

- Configure SNS SMS preferences and an appropriate monthly spend limit.
- Confirm the AWS account has SMS production access in the chosen region.
- Complete the applicable Indian sender/template/telecom registration requirements.
- Test delivery only with consenting team members and monitor spend.
- Implement and test an operational opt-out process before public use. The MVP stores consent state, but does not yet implement a complete inbound STOP webhook/opt-out lifecycle.

## J. Hosting the frontend

The backend deployment does not host the React website. First prove it locally with `npm run build`. Then deploy `frontend/` to AWS Amplify Hosting (connect a Git repository and set the app root to `frontend`, build command `npm run build`, artifact directory `dist`) or another static host. Make sure the configured `amplify_outputs.json` and `VITE_API_URL` are present at build time. For public use, restrict API CORS to the actual frontend origin rather than `*`, add a privacy notice, rate limiting/WAF, audit logs, backups, retention/deletion controls and security review.

## Known limitations (do not represent as production-ready)

- Donor matching queries the blood-group GSI and computes distances in Lambda. This is acceptable only for a small hackathon dataset; it is not a scalable geospatial index.
- SMS fan-out is synchronous best-effort. Production should use an asynchronous queue, retry policy and dead-letter queue.
- The current frontend is a demo UI: it does not provide a full appointment calendar, donor pledge history/cancellation UI, bank document-verification workflow, complete admin portal, or inbound SMS opt-out processing.
- Donor coordinates and phone numbers are stored in DynamoDB. Public request responses omit exact coordinates and internal bank user IDs, but production requires a full privacy/security review, encryption/key policy review, retention policy and deletion workflow.
- The default API authorizer protects all API routes, including `/health`.
- The API currently uses permissive CORS for local hackathon development. Restrict it before public deployment.
- The app does not validate donor medical eligibility, blood component compatibility, test results, or actual blood inventory.

## Tear down to stop ongoing resource charges

Only do this after deciding that no test data is needed:

```bash
aws cloudformation delete-stack --stack-name winterdrop --region ap-south-1
aws cloudformation wait stack-delete-complete --stack-name winterdrop --region ap-south-1
```

Check SNS SMS spend, CloudWatch log retention and any separately created Amplify Hosting resources; resources created outside this CloudFormation stack may need separate deletion.

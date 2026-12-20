# WinterDrop

**Every drop matters.** WinterDrop is a serverless blood-donation mobilization MVP that helps verified blood banks publish urgent blood-group requests and reach nearby donors who have opted in to receive alerts.

**Live demo:** [https://d2f86xionti4tm.cloudfront.net](https://d2f86xionti4tm.cloudfront.net)  
**AWS region:** `ap-south-1` (Mumbai)

> **Safety notice:** WinterDrop is a hackathon MVP, not a clinical, transfusion-compatibility, or emergency-dispatch system. A pledge is only a reservation of interest; it is not a completed donation or proof of donor eligibility. Qualified blood-bank staff must independently determine donor eligibility, component compatibility, testing, appointment acceptance, and donation completion. Do not use this application to make clinical decisions or dispatch emergency care.

## Overview

WinterDrop addresses a coordination problem: when a blood bank has an urgent shortage, it needs to reach relevant nearby donors without sending unnecessary alerts to everyone. The application lets a verified blood bank create a time-limited request, filters donors by exact self-reported blood group and geographic radius, and lets eligible donors pledge a slot. Requests stop accepting pledges when their target is reached or their expiry time passes.

## Features

### Donors
- Sign up, verify an email address, and sign in with Amazon Cognito.
- Create or update a donor profile with a self-reported blood group and location.
- Set availability and explicitly opt in to SMS alerts.
- View open requests that match the donor's exact blood group and fall within the request radius.
- Pledge a donation slot; duplicate pledges and over-capacity claims are rejected.

### Verified blood banks
- Create time-limited urgent requests for a specific blood group and number of units.
- Set the request location and matching radius.
- View requests owned by the signed-in blood-bank account.
- Review pledges and record donation confirmations.

### Platform operations
- Cognito groups control privileged access: `ADMINS` and `BLOOD_BANKS`.
- DynamoDB transactions protect pledge, cancellation, and confirmation updates from partial writes.
- EventBridge invokes an expiry Lambda every five minutes to close expired requests.
- SNS SMS notifications are sent on a best-effort basis to matching donors who have explicitly opted in.
- CloudFront serves the frontend over HTTPS from a private S3 bucket origin.

## Architecture

```mermaid
flowchart TD
    Browser[React + Vite frontend] -->|Static assets| CF[Amazon CloudFront]
    CF --> S3[Private Amazon S3 bucket]
    Browser -->|Sign up / sign in| Cognito[Amazon Cognito User Pool]
    Browser -->|JWT-authenticated API calls| APIGW[Amazon API Gateway]
    APIGW -->|Cognito authorizer| Lambda[Amazon Lambda API - Python 3.12]
    Lambda --> Donors[(DynamoDB Donors)]
    Lambda --> Requests[(DynamoDB Requests)]
    Lambda --> Reservations[(DynamoDB Reservations)]
    Lambda --> SNS[Amazon SNS SMS]
    Events[EventBridge schedule - every 5 minutes] --> Expirer[Expiry Lambda]
    Expirer --> Requests
```

### Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite |
| Authentication | Amazon Cognito, AWS Amplify JavaScript v6 |
| API | Amazon API Gateway REST API |
| Application logic | AWS Lambda, Python 3.12, Boto3 |
| Database | Amazon DynamoDB (on-demand billing) |
| Notifications | Amazon SNS (SMS, best-effort) |
| Scheduled expiry | Amazon EventBridge schedule + Lambda |
| Static hosting | Private Amazon S3 bucket + CloudFront Origin Access Control |
| Infrastructure | AWS SAM / AWS CloudFormation |

## Repository structure

```text
winterdrop/
├── backend/
│   ├── app.py                       # Lambda API and expiry handler
│   ├── requirements.txt              # Pinned Lambda dependencies
│   └── test_logic.py                 # Offline backend logic tests
├── frontend/
│   ├── src/
│   │   ├── App.tsx                   # Donor and blood-bank UI
│   │   ├── main.tsx                  # Amplify configuration and React bootstrap
│   │   ├── amplify_outputs.json      # Generated Cognito configuration
│   │   └── style.css                 # Application styles
│   ├── package.json
│   └── package-lock.json
├── setup_windows.ps1                 # Creates .venv and installs backend packages
├── activate_windows.ps1              # Activates the project Python environment
├── build_windows.ps1                 # Validates and builds the SAM application
├── configure_frontend.py             # Generates frontend config from CloudFormation outputs
├── deploy_frontend_windows.ps1       # Builds, uploads, and invalidates CloudFront
├── samconfig.toml                    # SAM deployment defaults
└── template.yaml                     # AWS infrastructure
```

## Prerequisites

- An AWS account and an IAM identity allowed to deploy the resources in `template.yaml`.
- AWS CLI v2, configured for your account.
- AWS SAM CLI.
- Python 3.12 (64-bit) and the Windows Python Launcher (`py`).
- Node.js 20 or newer and npm.
- PowerShell on Windows.
- Docker Desktop only when using `sam local` to emulate Lambda locally.

The project is configured for `ap-south-1`. AWS usage can incur charges. Create an AWS Budget alert before deploying; a budget alert does not automatically stop resources. SNS SMS charges and limits are separate considerations.

## Run and deploy on Windows

Run commands from the repository root (the directory containing `template.yaml`).

### 1. Configure AWS access

```powershell
aws configure
aws configure set region ap-south-1
aws sts get-caller-identity
```

The final command should return the AWS account and caller ARN. Never place AWS access keys in source code, frontend variables, or GitHub.

### 2. Create the Python environment and run backend tests

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\setup_windows.ps1
. .\activate_windows.ps1
```

The setup script creates `.venv`, installs the pinned backend requirements, runs the offline unit tests, and compiles the Lambda handler. To run the tests again:

```powershell
Push-Location backend
python -m unittest -v
python -m py_compile app.py
Pop-Location
```

These tests validate local logic only; they do not test live Cognito, DynamoDB, API Gateway, or SMS delivery.

### 3. Validate, build, and deploy AWS infrastructure

For the first deployment:

```powershell
sam validate --lint
sam build
sam deploy --guided
```

Use the following initial values when prompted:

| Prompt | Value |
|---|---|
| Stack name | `winterdrop` |
| Region | `ap-south-1` |
| Confirm changeset | `Y` |
| Allow SAM to create IAM roles | `Y` |
| Disable rollback | `N` |
| Save configuration | `Y` |

Review the CloudFormation changeset and IAM permissions before approving it. For later updates, run `sam validate --lint`, `sam build`, then `sam deploy` from the project root with the virtual environment activated.

After deployment, inspect the stack outputs:

```powershell
aws cloudformation describe-stacks --stack-name winterdrop --region ap-south-1 --query "Stacks[0].Outputs" --output table
```

The outputs include the API URL, Cognito User Pool ID, Cognito app-client ID, frontend S3 bucket, CloudFront distribution ID, and public website URL.

### 4. Configure and run the frontend locally

From the project root:

```powershell
python .\configure_frontend.py winterdrop ap-south-1
Push-Location frontend
npm ci
npm run build
npm run dev
```

Open the local URL printed by Vite, usually `http://localhost:5173`. The local Vite frontend uses the deployed AWS API and Cognito resources created in the previous step; it is not a separate local database/backend mode.

`configure_frontend.py` reads CloudFormation outputs and generates:

- `frontend/src/amplify_outputs.json` for Amplify Cognito configuration.
- `frontend/.env.local` containing `VITE_API_URL`.

These values are public client configuration, not AWS credentials. Never put access keys or other secrets in `VITE_*` variables; frontend variables are included in browser assets.

### 5. Deploy the public website

After the backend stack has been deployed and the outputs exist, return to the project root and run:

```powershell
.\deploy_frontend_windows.ps1
```

The script reads the current CloudFormation outputs, regenerates the Cognito/API configuration, installs the locked frontend dependencies with `npm ci`, runs the production build, uploads `frontend\dist` to the private S3 bucket, and invalidates CloudFront. The public HTTPS URL is the stack's `WebsiteUrl` output.

## User roles and onboarding

New accounts can self-register as ordinary users, but the frontend does not let users grant themselves bank or administrator privileges. An administrator must independently verify the institution and assign the Cognito group using AWS CLI.

### 1. Create the first administrator

1. Open the deployed website and create an account using an email address you control.
2. Complete email verification and sign in once.
3. From an authenticated AWS CLI session, add the account to the `ADMINS` group:

```powershell
$PoolId = aws cloudformation describe-stacks --stack-name winterdrop --region ap-south-1 --query "Stacks[0].Outputs[?OutputKey=='UserPoolId'].OutputValue" --output text
aws cognito-idp admin-add-user-to-group --user-pool-id $PoolId --username "admin@example.com" --group-name ADMINS --region ap-south-1
```

4. Sign out and sign back in so the refreshed Cognito token includes the group claim.

### 2. Verify and onboard a blood bank

1. Independently verify the blood bank and its representative. For a demo, use a clearly labelled test institution; do not impersonate a real institution.
2. Have the representative register and verify their email.
3. Assign the `BLOOD_BANKS` group using the administrator's AWS identity:

```powershell
aws cognito-idp admin-add-user-to-group --user-pool-id $PoolId --username "bank@example.com" --group-name BLOOD_BANKS --region ap-south-1
```

4. Sign out and sign back in as the bank user. The Blood bank tab can now create requests and review its own requests.

### 3. Register a donor profile

1. Register a separate donor account and verify the email.
2. Sign in and open **My donor profile**.
3. Select the self-reported blood group and enter coordinates or use the browser's current-location control. Geolocation requires HTTPS or localhost and the user's permission.
4. Enter a phone number in E.164 format (for example, `+919876543210`) only when opting in to SMS alerts.
5. Enable SMS consent only after reading the consent statement, then save the profile.

## API routes

All application routes are protected by the Cognito authorizer in the current SAM template. The root path `/` is not an application page; use the CloudFront website URL for the frontend.

| Method | Route | Access | Purpose |
|---|---|---|---|
| `GET` | `/health` | Authenticated | API health response |
| `GET` | `/donors/me` | Authenticated | Get the signed-in donor profile |
| `POST` | `/donors` | Authenticated | Create or update donor profile |
| `GET` | `/requests` | Authenticated | List open requests visible to the signed-in user |
| `POST` | `/requests` | `BLOOD_BANKS` | Create an urgent request |
| `GET` | `/banks/requests` | `BLOOD_BANKS` | List the bank's own requests |
| `GET` | `/requests/{requestId}` | Authenticated | Get request details / own reservation; bank owner can view reservations |
| `POST` | `/requests/{requestId}/claim` | Authenticated donor profile | Pledge a donation slot |
| `POST` | `/requests/{requestId}/cancel` | Authenticated donor | Cancel a pledge |
| `POST` | `/requests/{requestId}/confirm` | `BLOOD_BANKS` (owner only) | Confirm a completed donation |

## End-to-end test checklist

Use separate browser profiles or an Incognito window for the donor and bank accounts so their sessions do not overwrite each other. Use clearly labelled test requests and consenting test accounts only.

1. Create and verify a donor account; save a donor profile with a test location.
2. Create and verify a second account; assign it to `BLOOD_BANKS` after verifying it is a test institution.
3. Sign in as the bank and publish a one-unit test request near the donor, using the same blood-group label.
4. Sign in as the donor and verify the request appears in the urgent-request feed.
5. Pledge once and verify the pledged counter increases.
6. Attempt a duplicate pledge and verify the API rejects it.
7. Try a mismatched blood group or out-of-radius donor and verify the claim is rejected.
8. Confirm that the request stops accepting pledges once its target is reached.
9. Sign in as the bank and record confirmation only for a completed test donation workflow.
10. Review Lambda logs in CloudWatch if any API operation fails.

Request expiry runs on a five-minute EventBridge schedule. The application UI creates requests with a 24-hour lifetime; the backend accepts a configurable expiry of up to 24 hours.

## Notifications and operational notes

SNS notifications are best-effort and should never be the only way a donor discovers a request. Delivery depends on AWS SMS account status, regional availability, spend limits, origination identity, destination-country rules, and applicable Indian telecom/DLT registration. Before sending any SMS, configure SNS spending controls and complete required registration. Test only with people who explicitly consent. The MVP stores a consent flag but does not implement a complete inbound `STOP`/unsubscribe lifecycle.

## Security, privacy, and clinical limitations

- The current API template uses permissive CORS (`*`) for hackathon development. Restrict it to the deployed frontend origin before wider public use.
- Donor phone numbers and precise coordinates are stored in DynamoDB. Add a formal privacy notice, retention/deletion process, audit logging, and a security review before onboarding real people.
- Donor matching uses exact blood-group equality and straight-line Haversine distance. This is a conservative filtering mechanism, not transfusion compatibility or a clinical eligibility assessment.
- The MVP does not validate medical eligibility, blood-component compatibility, laboratory results, or actual blood inventory.
- SMS fan-out is synchronous and best-effort. A production system should add an asynchronous queue, retries, dead-letter handling, rate limits, abuse monitoring, and operational support.
- The UI is intentionally an MVP. It does not include a full appointment calendar, complete admin portal, bank-document verification workflow, or full donor history/opt-out management.

## Cost management and teardown

AWS services used by this stack can incur charges, including CloudFront, S3, API Gateway, Lambda, DynamoDB, CloudWatch, and SNS SMS. Set a budget alert and monitor SMS spending separately. To remove the CloudFormation stack after testing (this deletes the stack's resources and may remove test data), run:

```powershell
aws cloudformation delete-stack --stack-name winterdrop --region ap-south-1
aws cloudformation wait stack-delete-complete --stack-name winterdrop --region ap-south-1
```

Review retained or separately created resources and billing before considering teardown complete.

---

Built as a winter-season hackathon MVP. Contributions and issue reports are welcome.

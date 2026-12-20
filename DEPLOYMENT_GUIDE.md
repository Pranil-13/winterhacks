# WinterDrop — Windows deployment and operator guide

This guide is for the project operator. The template expects the existing CloudFormation stack `winterdrop` in `ap-south-1`. Deploy updates to that stack; do not delete and recreate it.

## 1. Prerequisites

- Windows 10/11, 64-bit
- Python 3.12 (64-bit) and Windows Python launcher (`py`)
- Node.js 20 or 22 LTS and npm
- AWS CLI v2 configured for the AWS account that owns the stack
- AWS SAM CLI
- PowerShell 5.1 or later
- Docker Desktop only for optional SAM Local invocation

Never put AWS access keys in frontend variables, `.env.local`, source files, screenshots or GitHub. The Cognito User Pool ID, public App Client ID and API URL are browser configuration, not credentials.

## 2. Extract and run local verification

Extract the archive and open PowerShell in the directory containing `template.yaml`:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup_windows.ps1
```

The ZIP includes a Windows `.venv` and `frontend\node_modules` convenience copy. A virtual environment is path-dependent; setup verifies it and recreates it if it was moved. It then installs pinned backend requirements, runs `pip check`, runs backend tests, compiles Python, checks frontend packages and runs `npm run build`.

To force frontend dependency installation from the lockfile:

```powershell
.\setup_windows.ps1 -ReinstallFrontend
```

Do not continue to deployment if setup fails.

## 3. Check the AWS account and stack

```powershell
aws sts get-caller-identity
aws cloudformation describe-stacks --stack-name winterdrop --region ap-south-1 --query "Stacks[0].StackStatus" --output text
```

Expected stack status is `CREATE_COMPLETE` or `UPDATE_COMPLETE`. If the stack is rolling back, failed, or missing, inspect CloudFormation Events before attempting another deployment.

## 4. Build and update the existing backend safely

```powershell
.\build_windows.ps1
sam deploy
```

Review the CloudFormation change set before approving. This project version adds the personal request/response workflow and technician appointment workflow:

- `ResponsesTable` stores each donor's accept/decline response for a request.
- `LabVisitsTable` stores follow-up appointment requests and technician assignment.
- `RequestsTable` gains `RequesterCreatedIndex` for a user's own request history.
- `NotificationsTable` gains `UserCreatedIndex` for request-owner and donor alerts.
- Cognito gains the `LAB_TECHS` group.
- Lambda receives access to the new tables and the DynamoDB transaction actions used for state changes.

Adding a GSI should update an existing DynamoDB table in place. Do **not** approve a change set that proposes replacement or deletion of the existing `UserPool`, `UserPoolClient`, `DonorsTable`, `RequestsTable`, `ReservationsTable`, `FrontendBucket` or `FrontendDistribution`. Do not delete the stack to work around an update error. Wait for `UPDATE_COMPLETE` and for new indexes to become `ACTIVE` before running the website workflow. The updated Lambda transaction policy includes the Notifications table so the requester alert is committed atomically with a donor acceptance.

## 5. Regenerate browser configuration and publish the frontend

```powershell
.\deploy_frontend_windows.ps1
```

The script reads the deployed `ApiUrl`, `UserPoolId`, `UserPoolClientId`, frontend bucket and CloudFront distribution from CloudFormation. It regenerates `frontend\src\amplify_outputs.json` and `frontend\.env.local`, builds React, uploads `frontend\dist` to the private S3 bucket and waits for CloudFront invalidation to complete.

Open the `WebsiteUrl` CloudFormation output in an Incognito window. The same script can be run again after frontend-only code changes.

## 6. Assign the first administrator

1. Register an account on the website and verify its email.
2. From the project root, run:

```powershell
.\scripts\assign-admin-windows.ps1 -Email "your-admin-email@example.com"
```

3. Sign out and sign in again so Cognito issues an ID token containing the `ADMINS` group.

Do not assign `ADMINS` to ordinary users. The script asks for confirmation.

## 7. Verify blood-bank institutions

1. Register a separate blood-bank representative account and verify its email.
2. Open **Blood bank** and submit institution name, registration/licence number, institution address, contact phone and a PDF/PNG/JPEG registration document no larger than 5 MB.
3. Sign in as the administrator and open **Admin**.
4. Review the institution details and document using the temporary signed URL. Independently verify the institution through appropriate channels.
5. Approve the application only after verification. The backend assigns `BLOOD_BANKS` through Cognito.
6. Ask the representative to sign out and sign back in to refresh group claims.

The upload bucket is private. The upload flow is for institutional registration evidence only—not patient or donor medical records.

## 8. Assign verified lab technicians

Only trained personnel affiliated with an authorized provider should receive this role. After verifying the individual and affiliation, run:

```powershell
.\scripts\assign-lab-tech-windows.ps1 -Email "verified-technician@example.com"
```

Type `GRANT` when prompted. The technician must sign out and sign back in. The `LAB_TECHS` role exposes the appointment queue; the full home address and contact number are returned only after that technician accepts an assignment.

## 9. End-to-end verification workflow

Use separate browser profiles (or normal + Incognito) for test accounts. Use fictional records and clearly labelled test requests; do not use real patient details or publish an actual emergency request.

### A. User registration and profile

- Register a new user and complete email verification.
- Confirm the signup form requests name, age, gender, self-reported blood group, phone and structured address (Address line 1/2, landmark, city, state, PIN/postal code, country).
- Save the profile and refresh the page. Confirm the values persist.
- Test a user who can request blood but has donor availability disabled.

### B. Personal blood request

- As a completed user with **I can create blood requests** enabled, submit a test request with blood group, units, urgency, recipient age (optional) and structured address.
- Confirm it appears in **My requests** and the request is stored in DynamoDB.

### C. Donor accept/decline queue

- As a second user with matching blood group, donor permission and availability enabled, confirm the request appears in **Find blood requests** when PIN/city/state match.
- Choose **Decline**. Confirm it disappears from that donor's queue after refresh, but remains a request for other matching donors.
- Use a second matching donor and choose **I'm interested**. Confirm the requester receives an in-app alert and the offer appears in **My requests**.

### D. Requester accepts/declines a donor offer

- As requester, decline an offer and confirm the donor is notified and the request remains open for other offers.
- On a separate test request, accept a donor offer and choose a follow-up: home preliminary sample collection (only where a licensed provider offers it), registered blood-centre appointment, or hospital coordination.
- Confirm the new appointment appears in **Appointments** and in the technician queue.

### E. Technician accept/decline and reschedule

- As a verified test technician, open **Lab technician**.
- Confirm the unassigned queue does not expose a street address or phone number.
- Accept a test visit. Confirm the assigned list now shows the address and requester contact details to that assigned technician only.
- For a separate visit, decline it. Confirm the requester receives an alert and can select **Choose another option** to reschedule. Confirm the visit returns to the technician queue without assigning an empty technician GSI key.

### F. Blood-bank document upload

- Submit a harmless test PDF/PNG/JPEG file (<=5 MB) from a blood-bank account.
- Confirm S3 upload succeeds and the application becomes `PENDING`.
- Approve using the admin account and confirm the bank must sign out/in before it gains the role.

### G. Notifications and operational health

```powershell
.\scripts\smoke-test-windows.ps1
```

This verifies CloudFormation stack status and the public `/health` endpoint. Review CloudWatch logs, SQS queue/DLQ metrics and EventBridge invocation status when testing alert and expiry behavior. It is not a replacement for the authenticated tests above.

## 10. Address matching limitation

The new self-service user/request workflow uses structured address fields and matches donors by exact normalized PIN/postal code + city + state. It does not geocode addresses and therefore does not implement an exact 5 km radius. The legacy blood-bank request API still supports coordinate-based matching for compatibility with older records. Do not describe address-only matching as an exact 5 km match.

## 11. Notifications

SMS is disabled by default (`EnableSms=false`). SQS handles asynchronous notification fan-out and retries; in-app notifications are persisted independently of SMS. Do not enable SMS until regional availability, sender registration, applicable India DLT templates, opt-out handling, AWS SNS permissions and operational monitoring are configured and tested. Do not send unsolicited messages.

## 12. Troubleshooting

- **CORS/network error:** confirm `AllowedOrigins` includes the exact CloudFront URL and `http://localhost:5173` for local development; update the stack and regenerate frontend config after changes.
- **Profile save fails:** check `ApiFunction` CloudWatch logs, API URL in `frontend\.env.local`, Cognito ID token and DynamoDB permissions.
- **Request not visible:** verify donor profile completion, `canDonate`, availability, matching blood group, same PIN/city/state, request status and expiry.
- **Bank application upload fails:** verify S3 CORS allows the exact website origin and `POST`, file type/size and the Lambda's `s3:PutObject`/`s3:GetObject` permissions. Keep the bucket private.
- **Admin or technician tab missing:** confirm the correct Cognito group was assigned, then sign out/in to get a fresh token.
- **Appointment queue does not update:** check the `LabVisitsTable` GSIs and wait until they are `ACTIVE`; inspect Lambda logs for `dynamodb:UpdateItem` errors.
- **API 500:** inspect CloudWatch Logs for `ApiFunction`; never paste tokens, passwords, personal addresses or patient details into public issue reports.

## 13. Safety and production limits

- This is a hackathon MVP, not a clinically validated, security-audited or legally reviewed blood-bank system.
- Exact blood-group equality and locality matching are only preliminary outreach filters. Blood compatibility and donor eligibility are determined by licensed professionals.
- A donor's response is not proof of donation. A home visit is only for preliminary sample collection/coordination, not blood donation.
- Before real-world use, complete institutional verification, clinical oversight, consent and privacy review, account deletion/retention procedures, rate limiting/WAF, audit logging, incident response, accessibility review and legal/regulatory review.
- Configure AWS Budgets and billing alerts. Budgets notify; they do not automatically stop charges.

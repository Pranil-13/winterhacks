# WinterDrop — Start Here (Windows)

This package contains the current WinterDrop user-request workflow and the Windows convenience copies of `.venv` and `frontend\node_modules`. It does not include AWS credentials or a personal `.env.local` file.

## 1. Extract and run local checks

Extract the ZIP to a folder such as `C:\Users\<you>\Desktop\WinterDrop`. Open PowerShell in the folder containing `template.yaml`, then run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup_windows.ps1
```

The `.venv` and `node_modules` are included to reduce setup work. Python virtual environments are path-dependent; if the archive is extracted somewhere else, the script recreates `.venv` with Python 3.12. The script installs pinned Python dependencies, runs `pip check`, executes all backend tests, compiles Python, checks npm dependencies, and runs the frontend production build. It stops at the first failure.

## 2. Update the existing AWS deployment

This update adds the self-service personal request/response workflow and technician appointment workflow. Use the AWS account that owns the existing `winterdrop` stack in `ap-south-1`:

```powershell
aws sts get-caller-identity
.\deploy_all_windows.ps1
```

The script runs local checks, `sam validate --lint`, `sam build`, updates the current CloudFormation stack, rebuilds React, uploads it to the existing private S3 origin and invalidates CloudFront.

**Review the CloudFormation change set.** Do not approve replacement or deletion of the existing Cognito User Pool or App Client, `DonorsTable`, `RequestsTable`, `ReservationsTable`, frontend S3 bucket or CloudFront distribution. This version adds GSIs in place and adds new `ResponsesTable` and `LabVisitsTable` resources. Never delete the stack to fix an update error.

## 3. Bootstrap the administrator

Create an account through the website and verify its email. From the project root, run:

```powershell
.\scripts\assign-admin-windows.ps1 -Email "your-admin-email@example.com"
```

Sign out and sign back in so the Cognito ID token contains the `ADMINS` group. Do not grant this role to ordinary users.

## 4. Verify blood-bank and technician accounts

- Blood banks submit the in-app registration application and upload a PDF/PNG/JPEG document up to 5 MB. The Admin tab is used to review and approve it. On approval, the system grants `BLOOD_BANKS`; the representative must sign out and sign in again.
- Lab technician accounts must be independently verified before being assigned `LAB_TECHS`. From the project root, use:

```powershell
.\scripts\assign-lab-tech-windows.ps1 -Email "verified-technician@example.com"
```

The script requires the operator to type `GRANT`. Do not grant `LAB_TECHS` to a normal user.

## 5. Test the end-to-end user workflow

Use clearly labelled test accounts and fictional requests; never publish a real emergency request for testing:

1. Register a normal user, verify email, and sign in.
2. Save a complete profile with name, age, gender, self-reported blood group, phone and structured address.
3. As a requester, create a blood request with blood group, unit count, urgency and address.
4. As a donor with a matching blood group and same PIN/city, open **Find blood requests** and choose **I'm interested** or **Decline**.
5. Confirm the requester receives an in-app alert after donor acceptance.
6. As requester, accept the offer and choose home sample collection (only if a licensed provider offers it), blood-centre appointment or hospital coordination.
7. As a verified lab technician, accept or decline the appointment. If declined, verify the requester can reschedule it.
8. Confirm declined donor responses disappear only from that donor's feed and remain available to other matching donors.
9. Test bank application document upload and admin approval with a harmless test PDF/PNG/JPEG.

The smoke test checks stack status and the public health endpoint; it does not replace these authenticated workflow tests:

```powershell
.\scripts\smoke-test-windows.ps1
```

## Location matching limitation

New self-service profiles and personal requests use structured addresses. The MVP matches by exact PIN/postal code + city + state. It does not geocode addresses and therefore does not calculate an exact 5 km radius. The legacy blood-bank request path still accepts coordinates for compatibility; the new personal user workflow does not ask users to enter latitude/longitude.

## Safety and privacy

A donor's self-reported group and locality are only preliminary outreach filters. WinterDrop does not determine eligibility or transfusion compatibility. A home visit is for preliminary sample collection/coordination only, not home blood donation. Full addresses and phone numbers are only returned to the requester and an assigned verified technician. This remains a hackathon MVP and needs clinical, legal, privacy, security and operational review before real-world use.

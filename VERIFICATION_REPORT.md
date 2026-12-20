# WinterDrop — Verification report

Report date: 20 December 2026. This report distinguishes local source checks from live AWS checks.

## Passed in this build environment

- Backend unit/API suite: **78/78 tests passed** using `python -m unittest discover -s backend -v`.
- Python compilation: `backend/app.py`, `backend/test_api.py` and `backend/test_logic.py` passed `py_compile`.
- Public API root and `/health` return a small service-health response instead of the previous generic route-not-found JSON.
- TypeScript project compilation: `node frontend/node_modules/typescript/bin/tsc -b frontend/tsconfig.json --pretty false` passed with no diagnostics.
- Frontend dependency tree: `npm ls --depth=0` passed; React, Amplify, TypeScript, Vite and Lucide dependencies are present.
- CloudFormation-tag-aware YAML parsing: passed; the template contains 24 resources and no duplicate YAML mapping keys.
- DynamoDB schema cross-check: every table and GSI key attribute is defined; the Requests, Notifications, Responses and LabVisits indexes are present.
- IAM regression checks: API Lambda transaction permissions cover Donors, Requests, Reservations, Responses, LabVisits and Notifications; donor condition-check permission is present.
- Workflow regression coverage includes self-registration profile validation, address-based request creation, donor accept/decline, requester accept/decline, atomic donor-response/requester-alert transaction, donor/request revalidation inside that transaction, self-request exclusion, appointment scheduling/rescheduling, technician address privacy, bank application document validation, reservation transaction logic, cancellation, confirmation, expiration reconciliation, notification idempotency and role checks.

## Not verified in this environment

- **Vite production bundle:** the packaged `frontend/node_modules` includes the Windows x64 Rollup native binary for the target Windows environment. This Linux validation container does not contain the Linux Rollup optional dependency (`@rollup/rollup-linux-x64-gnu`), so `npm run build` stops after TypeScript compilation here. Run `npm run build` on Windows using the included Windows dependencies; `setup_windows.ps1` does this and stops if it fails.
- **AWS SAM validation/build/deploy:** AWS SAM CLI is not installed in this environment. On Windows, run `sam validate --lint` and `sam build` before deployment.
- **Live AWS transactions and services:** no access to the user's AWS account credentials. Cognito, API Gateway authorization, DynamoDB transaction/index activation, S3 presigned uploads, SQS worker/DLQ, EventBridge expiry and CloudFront must be tested after updating the stack in the user's AWS account.
- **SMS:** disabled by default and not tested.
- **Windows scripts:** PowerShell is not installed in this build environment. Scripts are included for target-machine execution.

## Important functional limitation

New self-service profiles and personal requests use structured addresses. Matching currently uses normalized PIN/postal code + city + state equality. It does not geocode addresses and does not guarantee an exact 5 km radius. The legacy bank request path can still use coordinates for existing bank records.

## Required post-deployment acceptance tests

1. Register a new user, verify email, sign in and save profile.
2. Create a personal request from a completed requester profile.
3. Respond as a matching donor; confirm the response and requester alert are stored together.
4. Decline as a donor; confirm it disappears only from that donor's feed and does not hide the request from other donors.
5. Decline an offer as requester; verify the donor receives an alert and the request remains available to others.
6. Accept an offer as requester and select a follow-up visit option.
7. Confirm the technician queue hides address/phone; accept as a verified technician and verify only the assigned technician receives those details.
8. Decline a technician appointment and reschedule it as the requester.
9. Upload a harmless test institutional document, submit a bank application and review it as administrator.
10. Confirm CloudWatch logs, SQS/DLQ and EventBridge expiry behaviour.

This is a hackathon MVP, not a clinically validated, security-audited or legally reviewed blood-bank system. Real-world operation requires authorized provider oversight, clinical screening/compatibility processes, privacy and legal review, safeguarding, incident response and operational support.

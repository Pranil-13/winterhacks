<<<<<<< HEAD
# WinterDrop repair notes — corrected package

## Root cause of the persistent Cognito error

The prior repair generated `auth.Cognito.userPoolId` / `userPoolClientId` but passed that object to `Amplify.configure(outputs)` as if it were an `amplify_outputs.json` file. Those are two different configuration shapes. The Amplify Gen 2 output-file schema requires `version: "1"` and lowercase `auth` fields: `aws_region`, `user_pool_id`, and `user_pool_client_id`. This mismatch is why the deployed website continued to show `Auth UserPool not configured`.

This package corrects both the checked-in `frontend/src/amplify_outputs.json` and `configure_frontend.py`, and validates required keys before it reports success. `main.tsx` now fails early with an actionable message if the output file is incomplete.

## Other source fixes retained

- `/banks/requests` returns the list from the paginated scan instead of treating it as a DynamoDB page object.
- Request `radiusKm` is stored as `Decimal`, avoiding boto3's unsupported Python `float` serialization.
- CloudFront uses a private S3 origin with Origin Access Control, HTTPS, SPA fallback, and an invalidation step after upload.
- The frontend deployment script regenerates config, installs locked dependencies, builds the site, syncs `dist/` to S3, and invalidates CloudFront.

## Validation status

- Backend Python compilation: checked.
- Backend offline tests: 8/8 passed in the previous repair run; this package re-runs them before delivery.
- SAM/CloudFormation template was previously parsed and SAM was successfully built/deployed by the user.
- TypeScript project check is run where the bundled Windows dependencies permit it. The Linux bundler step cannot be used with Windows-only optional Rollup native packages from the uploaded archive.
- Live Cognito signup, deployed API calls, SMS delivery, and CloudFront runtime are not testable from this environment; the user's AWS account is required.

This remains a hackathon MVP, not a clinically validated transfusion or emergency-dispatch system. Blood bank staff must determine donor eligibility and compatibility and confirm completed donations.
=======
# WinterDrop — Updated workflow and repair log

This package extends the existing WinterDrop source while preserving the current SAM stack logical IDs and existing data resources. The deployment must update the existing stack; do not delete and recreate it.

## User-facing workflow added

- Self-service Cognito registration with name, age, gender, self-reported blood group, phone, donor/request permissions and structured address fields.
- A top-right Profile menu with My profile and Log out; profile fields can be reviewed and edited after sign-in.
- Any completed user profile with request permission can create a personal blood request with blood group, number of units, urgency, optional recipient age/coordination notes and structured address.
- Donors see matching open requests and can respond `ACCEPT` (I'm interested) or `DECLINE`.
- A donor's decline is persisted and removes only that request from that donor's action feed. It does not cancel or hide the request from other matching donors.
- A donor acceptance creates an in-app alert for the request owner and appears in the owner's My requests panel.
- The requester can accept or decline each donor offer. Accepting opens follow-up options: home preliminary sample collection (where offered by a licensed provider), registered blood-centre appointment, or hospital coordination, plus date and time-window selection.
- Appointment requests enter the technician queue. An unassigned queue does not expose the user's street address or phone number. Once a verified technician accepts, the assigned technician sees the minimum address/contact details required to coordinate the appointment.
- When a technician declines, the requester is notified and can reschedule; the visit returns to the queue without writing an invalid empty GSI key.
- Alerts refresh periodically and can be marked as read.
- New personal request/profile forms use Address line 1, Address line 2, landmark, city, state, PIN/postal code and country instead of asking users for latitude/longitude.

## Backend and data changes

- Added `ResponsesTable` to persist each donor's response by request ID + responder ID.
- Added `LabVisitsTable` to persist follow-up appointment requests and technician assignments.
- Added `RequesterCreatedIndex` to RequestsTable and `UserCreatedIndex` to NotificationsTable.
- Added `ResponderCreatedIndex` and lab-visit requester/status/technician GSIs.
- Added the Cognito `LAB_TECHS` group; it must only be assigned by the operator after independently verifying the technician.
- Added authenticated APIs for `/profile`, `/requests/mine`, `/requests/{id}/respond`, `/requests/{id}/responses`, `/requests/{id}/responses/{donorId}/decision`, `/lab-visits/me`, `/lab-visits/queue`, `/lab-visits/assigned`, `/lab-visits/{id}/decision` and `/lab-visits/{id}/reschedule`.
- Notifications use `userId` as the owner index key while retaining `donorId` for backward compatibility with older records.
- Full request address is not returned in the general donor feed.

## Additional critical bugs caught in this pass

1. **Malformed CloudFormation GSI entry:** a duplicated `RequesterCreatedIndex` list item had only `IndexName` and no `KeySchema`. Removed the malformed duplicate and added a regression assertion.
2. **Invalid empty technician GSI key on decline:** a declined technician visit previously wrote `technicianId=""`, which is invalid for a DynamoDB index key. Decline now leaves `technicianId` absent.
3. **No recovery path after technician decline:** added a requester-only reschedule endpoint and UI that returns the visit to `REQUESTED` and removes any technician assignment.
4. **Technician privacy:** the unassigned queue now excludes requester/donor user IDs, street address and phone. Assigned technicians receive address and requester contact only after accepting.
5. **Signup/profile recovery:** signup validation now catches missing/invalid profile data before creating the Cognito user. If sign-in succeeds but the first profile write fails, the user remains signed in and the pending profile draft can be retried from Profile instead of getting stranded on the login screen.
6. **Request permission UX:** the Request blood button is disabled until a complete profile has `canRequest` enabled.
7. **Location truthfulness:** the UI and docs explicitly say the address-based matcher uses exact PIN/postal code + city + state; this is not an exact 5 km radius. Legacy coordinate-based bank records remain supported.
8. **Technician contact workflow:** the appointment record stores the requester's name and phone for the assigned technician only; the unassigned queue does not return those fields.

## Medical and privacy constraints

- Blood-group equality and locality are preliminary outreach filters only. They do not determine clinical donor eligibility or transfusion compatibility.
- A donor response is not a confirmed donation.
- Home visits are for preliminary sample collection or coordination only where a licensed provider offers them. Blood donation and transfusion must be handled at an authorized blood centre/hospital.
- Do not upload patient or donor medical records. The S3 upload is for blood-bank institutional registration evidence only.

## Deployment safety

The CloudFormation update adds new tables/groups/indexes and extends the current stack. It must not replace/delete the existing User Pool, User Pool Client, core donor/request/reservation tables, frontend S3 bucket or CloudFront distribution. Review the change set before approval. Existing data tables retain data on stack deletion, but this is not a substitute for backups.

## Final review additions

9. **Donor-response race protection:** the donor's accept/decline response is now written with a DynamoDB transaction that re-checks request status/expiry/capacity and the donor's current matching profile. A request that closes or a donor who turns availability off between the initial read and the response cannot leave a stale response behind.
10. **Guaranteed requester alert on donor acceptance:** the `REQUEST_ACCEPTED` in-app alert is now written in the same DynamoDB transaction as the donor response. The deterministic notification ID prevents duplicate alerts on client retries. The Lambda transaction policy now includes `NotificationsTable`.
11. **No self-matching:** a request creator is excluded from their own donor feed and from the notification fan-out for that request.
12. **Donor response race closed:** accepting or declining a request is now committed with a DynamoDB transaction that re-checks request status/expiry/capacity and the donor profile. A late response cannot be recorded after the request closes or donor availability changes.
13. **Requester alert is atomic:** an accepted donor response and the requester's in-app alert are committed together, with a deterministic notification ID to avoid duplicate alerts on retries. `NotificationsTable` was added to the transaction IAM scope.
14. **API root is useful:** `GET /` now returns a public service-health response, matching `/health`, rather than the previous generic route-not-found response.

The address-based matching limitation remains explicit: new user flows match by normalized PIN/postal code + city + state. This does not claim to be an exact 5 km radius.
>>>>>>> efcc4ac (debugged)

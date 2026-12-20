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

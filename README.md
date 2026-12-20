# WinterDrop

**Every drop matters.**

WinterDrop helps people find nearby urgent blood requests and helps verified blood banks reach potential donors in their area.

**Open WinterDrop:** [https://d2f86xionti4tm.cloudfront.net](https://d2f86xionti4tm.cloudfront.net)

---

## How WinterDrop works

1. A verified blood bank publishes an urgent request with the blood group and number of units needed.
2. WinterDrop checks registered donor profiles for an exact blood-group match and distance from the request location.
3. Matching donors can view the request and pledge a donation.
4. The blood bank reviews pledges and records completed donations.
5. Requests close when the required number of pledges is reached or when the request expires.

A pledge is an expression of intent to donate. It is **not** a confirmed donation.

## For donors

### 1. Create your account

1. Open the [WinterDrop website](https://d2f86xionti4tm.cloudfront.net).
2. Select **Create a donor account**.
3. Enter an email address you can access and choose a password.
4. Check your inbox for the verification code.
5. Enter the code on WinterDrop, then sign in.

Your password must be at least 10 characters and include at least one uppercase letter, one lowercase letter and one number. It does not need a special character. Avoid spaces at the beginning or end.

### 2. Set up your donor profile

1. Open **My donor profile**.
2. Select your blood group.
3. Enter a phone number in international format if you want to receive SMS alerts (for example, `+919876543210`).
4. Select the SMS-consent checkbox only if you agree to receive urgent alerts at that number.
5. Select **Use my current location** and allow location access, or enter your latitude and longitude yourself.
6. Select **Save donor profile**.

Your location is used to calculate distance from a blood bank request. It is stored for matching and is not shown in the public request summary.

### 3. Find and pledge for a request

1. Open **Urgent requests**.
2. Select **Refresh** to load the latest requests.
3. Review the blood group, blood bank, pledged count and expiry time.
4. Select **Pledge a donation slot** on a request that matches your profile and is within its stated radius.

You can pledge only once for the same request. A request may stop accepting pledges when its target is reached or when it expires. Contact the blood bank directly for appointment details and confirmation.

### 4. SMS alerts

SMS alerts are sent only to donors who have provided a valid phone number and explicitly consented. Delivery depends on messaging availability and the blood bank's configured notification service, so SMS is not guaranteed. Check the **Urgent requests** page for current requests.

You can withdraw SMS consent by changing the setting in **My donor profile** and saving the profile.

## For blood banks

Blood bank access is restricted to accounts approved by the WinterDrop administrator. Creating an ordinary account does not automatically grant permission to publish requests.

Once your institution's account has been verified and enabled:

1. Sign in using the approved account.
2. Open **Blood bank**.
3. Under **Create an urgent request**, select the required blood group.
4. Enter the registered blood bank or hospital name.
5. Enter the number of units needed (1–50) and the matching radius (1–25 km).
6. Enter the blood bank's latitude and longitude, or use the current location of the device at the blood bank.
7. Select **Publish urgent request**.

Requests are created with a maximum lifetime of 24 hours. The blood bank dashboard shows requests, pledge counts and donor pledges. Blood bank staff can use **Confirm donor** after the donation has actually been completed and verified by the institution.

If your institution needs access, contact the WinterDrop project team to request verification. Do not create an account pretending to represent a blood bank or hospital.

## Understanding request statuses and counts

- **OPEN** — The request is accepting eligible pledges.
- **FILLED** — The required number of pledges has been reached.
- **EXPIRED** — The request has passed its expiry time.
- **Pledged units** — Donors who have reserved/pledged; this is not the number of completed donations.
- **Confirmed donations** — Donations that blood bank staff have marked as completed.

## Important health and safety information

WinterDrop is a coordination tool. It does not determine whether a person is medically eligible to donate, establish blood compatibility, perform testing, reserve blood inventory, or guarantee that a donor will attend.

Blood group information in a donor profile is supplied by the user and must be checked by qualified blood bank staff. The blood bank is responsible for donor eligibility screening, compatibility testing, clinical decisions and recording completed donations under its own procedures.

Do not rely on WinterDrop for emergency dispatch or as a substitute for contacting a hospital or blood bank directly. For an urgent medical need, contact the treating hospital and the appropriate local emergency services.

## Privacy and account safety

- Provide only information needed to use the service.
- Share your phone number for SMS alerts only if you choose to consent.
- Allow location access only when you are comfortable using it for donor matching.
- Never share your password or email verification code.
- Sign out when using a shared device.

## Troubleshooting

**I did not receive a verification code.** Check your spam/junk folder, confirm that the email address is correct, and try again. Make sure you are using the same email address you entered during registration.

**WinterDrop says my password is invalid.** Use at least 10 characters, including uppercase, lowercase and a number. Do not put a space at the beginning or end.

**I cannot see a request.** Save your donor profile first. The donor feed is filtered by exact blood-group match and the request's distance radius. Also check that the request is still open and has not expired.

**My location was not detected.** Allow location access in your browser and make sure you are using the HTTPS WinterDrop website. You can enter latitude and longitude manually instead.

**I cannot publish a blood bank request.** Only accounts enabled for the verified `BLOOD_BANKS` role can publish requests. Contact the WinterDrop project team if your institution should have access.

**I did not receive an SMS.** SMS delivery is not guaranteed. Confirm that you saved a valid international-format phone number and opted in to SMS alerts. Continue checking the website for requests.

---

*WinterDrop is an MVP for coordinating blood donation pledges. It is not a medical service, blood bank, emergency service or substitute for professional clinical judgement.*

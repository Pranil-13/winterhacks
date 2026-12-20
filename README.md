<<<<<<< HEAD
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
=======
# WinterDrop — Every Drop Matters

WinterDrop is a community blood-request coordination portal. A person can create an account, complete a profile, request blood for themselves or someone they care for, and see responses from matching registered donors. Donors can express interest or decline a request. When a donor accepts, the person who created the request receives an alert and can accept or decline that offer.

**Live website:** https://d2f86xionti4tm.cloudfront.net

> **Important health and safety notice:** WinterDrop is a coordination MVP, not a medical provider, emergency service or clinical decision system. A donor's self-reported blood group is only an initial matching filter. It does not establish medical eligibility or transfusion compatibility. Licensed blood-bank professionals must perform all screening, testing, compatibility checks and donation procedures. A home visit option means preliminary sample collection or coordination only, where a licensed provider offers it; it is never a home blood-donation service. Actual donation and transfusion must take place under authorized clinical supervision.

## Create an account

1. Open the WinterDrop website and choose **Create an account**.
2. Enter your email and a password that meets the displayed requirements.
3. Complete your personal profile: name, age, gender, self-reported blood group, phone number and structured address.
4. Choose whether you may donate, request blood, or both.
5. Verify your email using the code sent by Cognito, then sign in.
6. After signing in, open **Profile** in the top-right corner to review or update your details. Use the same menu to log out.

The address form uses Address line 1, Address line 2, landmark, city, state, PIN/postal code and country. The public donor/request feed does not display a person's full street address or phone number.

## Request blood

1. Sign in and complete your profile. Make sure **I can create blood requests** is enabled in Profile.
2. Open **Request blood**.
3. Select the blood group needed, number of units and urgency. Recipient age and non-sensitive coordination notes are optional.
4. Enter the address where coordination is needed, then submit.
5. Track your request under **My requests**. When a matching donor selects **I'm interested**, WinterDrop records that response and sends an in-app alert to you.
6. Review the donor's offer. Choose **Accept & choose visit** or **Decline offer**.
7. When accepting, select one of the available follow-up options and a preferred date/time window:
   - Home visit for preliminary sample collection, only where a licensed provider offers it.
   - Appointment at a registered blood centre.
   - Hospital coordination.
8. The appointment remains pending until an authorized lab technician accepts it. If a technician declines, you can choose another visit option or time.

Declining a donor's offer does not remove the request for other donors. It only records your decision about that particular offer.

## Respond to nearby requests as a donor

1. In Profile, enable **I may be available to donate** and **Show me in matching results when available**.
2. Keep your self-reported blood group and address current.
3. Open **Find blood requests**. WinterDrop shows open requests with the same self-reported blood group and matching postal code/city.
4. Choose **I'm interested** to send an offer to the requester, or **Decline** to remove that request from your own action queue.
5. A declined request remains available to other matching donors. Your decision does not cancel the request.

**Location matching limitation:** The current address-only MVP matches on PIN/postal code + city + state. This is not an exact 5 km geospatial radius. Do not treat it as route distance or a guarantee of proximity. A geocoding provider would be needed for precise address-to-coordinate distance calculations.

## Alerts and appointments

- Open **Alerts** to see donor responses, appointment updates and other in-app notifications.
- Unread alerts can be marked as read.
- Open **Appointments** to view follow-up requests and their status.
- An assigned technician can see the full address and contact number only after accepting the appointment.

SMS is disabled by default. In-app alerts work independently of SMS consent and SMS availability.

## Blood-bank and technician verification

Ordinary users can self-register and create personal blood requests. Blood banks and lab technicians have additional permissions that are not self-selectable:

- A blood-bank representative submits an institution application and uploads registration evidence (PDF, PNG or JPEG, maximum 5 MB).
- An administrator reviews the application and grants the `BLOOD_BANKS` role only after verifying the institution.
- A lab technician receives the `LAB_TECHS` role only after an administrator verifies their authorization and affiliation with a licensed provider.

The upload feature is for institution registration evidence only. Do not upload patient records, donor medical records, test reports or unrelated identity documents.

## Profile and privacy

Your Profile contains your name, age, gender, self-reported blood group, phone number, address, request/donor preferences and SMS consent. Keep the information current. The complete street address and contact number are shared only with the account owner and, for a home/field appointment, the assigned verified technician after accepting the assignment.

## Common statuses

- **OPEN:** matching donors can respond.
- **MATCHED:** the requester has accepted the required number of donor offers.
- **EXPIRED:** the request passed its expiry time.
- **DONOR_ACCEPTED:** a donor expressed interest; the requester still needs to decide.
- **DECLINED_BY_DONOR:** that donor declined; the request remains available to other donors.
- **REQUESTER_ACCEPTED:** the requester accepted that donor's offer and created a follow-up appointment request.
- **REQUESTED:** a technician appointment is waiting for acceptance.
- **TECH_ACCEPTED:** a verified technician accepted the appointment.
- **TECH_DECLINED:** a technician could not take the appointment; the requester can reschedule.

An accepted donor offer or appointment is not proof that blood was donated. Medical screening and the actual donation are handled by the licensed blood centre or hospital.

## Need help?

For account or application-verification problems, contact the WinterDrop project operator. For an urgent medical need, contact a licensed blood bank or emergency service directly; do not wait for an app response.
>>>>>>> efcc4ac (debugged)

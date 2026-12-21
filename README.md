# WinterDrop — Every Drop Matters

WinterDrop is a location-aware blood-donation coordination platform that helps **verified blood banks reach nearby, available potential donors** when specific blood groups are urgently needed.

**Live website:** https://d2f86xionti4tm.cloudfront.net  
**AWS region:** `ap-south-1` (Mumbai)

## Demo video
Update: The YouTube takedown was resolved after the appeal. Here is the unlisted youtube video link -> https://www.youtube.com/watch?v=Y2oAwFRM1zU


The original YouTube demo was taken down after the platform flagged the dummy addresses and phone numbers used during the demonstration as a potential privacy violation. We have therefore uploaded the videos to Google Drive.

- **3-minute demo (sped-up version):** The original walkthrough is approximately 5 minutes long. This edited version is sped up to fit the 3-minute video limit specified in the instructions. [Watch the 3-minute demo](https://drive.google.com/file/d/1fM3DI5HWNok-l1IEWHtRo1sP9i45cwnl/view).
- **5-minute demo (closer to original playback speed):** A longer version of the same walkthrough, with less speed-up for a more comfortable viewing experience. [Watch the 5-minute demo](https://drive.google.com/file/d/1-t1UUJ0zKNavZZVZ7xgvLXXpRF_-d88Z/view?usp=sharing).

> **Important:** WinterDrop is a hackathon MVP for donor outreach and coordination. It is not a blood bank, medical provider, emergency service or clinical decision system. A pledge is not a completed donation or proof of medical eligibility. Qualified blood-bank professionals must perform donor screening, compatibility testing, clinical decisions and donation confirmation. For an emergency, contact the treating hospital and appropriate emergency services directly.

## Why winter?

Blood demand continues throughout the year, but donor mobilisation and donation-camp schedules can be disrupted during colder months and year-end holidays. Reports and blood-donation organisations in different parts of India have documented this challenge:

- **South Dinajpur, West Bengal — 7 January 2026:** A report attributed to *Millennium Post* described severe shortages at Balurghat District Hospital and Gangarampur Subdivisional Hospital during extreme cold. It reported fewer donation camps after local clubs and social organisations reduced activity, and that some potential donors avoided outdoor events because they feared falling ill. [Read the report](https://medicalbuyer.co.in/severe-blood-shortage-hits-two-govt-hospitals-in-south-dinajpur/).
- **Malerkotla, Punjab — 27–28 February 2024:** *The Tribune* reported that blood banks were nearing exhaustion of buffer stocks after a steep decline in voluntary donors during severe cold in north India. The article described the situation in Malerkotla; it should not be read as a claim about every blood bank in Punjab. [Read the report](https://www.tribuneindia.com/news/punjab/with-weather-clearing-surgeries-set-to-increase-medical-staff-gear-up-595251/).
- **Bengaluru, Karnataka — Sankalp India Foundation:** The organisation's account of winter 2018–19 describes the last week of December and first week of January as challenging, when college examinations and winter vacations coincided with continuing blood needs. Sankalp reported organising 52 drives between November and January and collecting 2,745 units. [Read Sankalp's account](https://www.sankalpindia.net/news/how-planning-mitigated-winter-blood-shortage).

These examples are evidence of local and seasonal disruptions, not a claim that every region experiences the same shortage every winter. WinterDrop aims to make it easier for verified institutions to reach potential donors when mobilisation becomes difficult.

## How WinterDrop works

1. A person registers as a donor and verifies their email address.
2. The donor completes a profile with a self-reported blood group, availability, location and optional SMS consent.
3. A blood-bank representative applies for institutional access and submits verification documents.
4. A WinterDrop administrator reviews the application. Only approved institutions receive the `BLOOD_BANKS` role.
5. A verified blood bank publishes an urgent request with the required blood group, number of units, location, matching radius and expiry time.
6. WinterDrop identifies potential donors using blood-group, availability and location filters, then creates targeted in-app notifications. Optional SMS is attempted only when enabled and consented.
7. Donors may pledge a slot or decline. Blood-bank staff review pledges and confirm a donation only after it has actually taken place.
8. Requests stop accepting pledges when the target is reached or the request expires.

## For donors

### Create an account

1. Open the [WinterDrop website](https://d2f86xionti4tm.cloudfront.net/) and choose **Create a donor account**.
2. Enter an email address you can access and choose a password that meets the on-screen requirements.
3. Verify your email using the code sent by Amazon Cognito.
4. Sign in and open **My donor profile**.
5. Select your self-reported blood group, add your location and set whether you are available to receive requests.
6. Add a phone number and enable SMS consent only if you want SMS alerts and the service is enabled.
7. Save your profile. Open **Urgent requests** to view requests matching your profile.

### View and pledge for a request

1. Open **Urgent requests** and refresh the list.
2. Review the blood group, blood bank, distance, pledged count and expiry time.
3. If you are available and the request matches your profile, select **Pledge a donation slot**.
4. View your reservation under **My pledges**. You may cancel an unconfirmed pledge where the option is available.

A request may stop accepting pledges when its target is reached or its expiry time passes. Contact the blood bank for appointment details and follow its instructions for screening and donation.

## For blood banks and hospitals

Blood-bank access is restricted to institutions approved by a WinterDrop administrator. Creating an ordinary user account does not automatically grant permission to publish requests.

1. Create an account and verify the email address.
2. Open **Register a blood bank**.
3. Enter the institution's name, registration/licence details, address and contact information.
4. Upload the requested registration evidence through the private document-upload flow.
5. Submit the application for administrator review.
6. After approval, sign out and sign in again. The **Blood bank** workspace will be available to the approved account.
7. Create an urgent request by specifying the required blood group, units, location, matching radius and expiry.
8. Monitor pledges and use **Confirm donor** only after the donation has actually been completed and verified by the institution.

## Request statuses and counts

- **OPEN** — The request is accepting eligible pledges.
- **FILLED** — The target number of pledges has been reached. This does not mean the donations are completed.
- **EXPIRED** — The request has passed its expiry time.
- **Pledged units** — Donors who have reserved or pledged a slot.
- **Confirmed donations** — Donations that authorised blood-bank staff have recorded as completed.

## AWS architecture

WinterDrop uses AWS managed and serverless services:

| AWS service | Role in WinterDrop |
|---|---|
| **Amazon Cognito** | Email-based sign-up, verification, sign-in and user groups (`DONORS`, `BLOOD_BANKS`, `ADMINS`). |
| **AWS Amplify JavaScript v6** | Connects the React frontend to Cognito authentication. |
| **Amazon API Gateway** | REST API entry point; protected routes use a Cognito authorizer. |
| **AWS Lambda** | Python backend for API operations, notification processing and request expiry. |
| **Amazon DynamoDB** | Stores donor profiles, requests, reservations, bank applications and in-app notifications. |
| **Amazon S3** | Stores the static frontend build and private blood-bank verification documents in separate buckets. |
| **Amazon CloudFront** | Delivers the website over HTTPS from a private S3 origin. |
| **Amazon SQS** | Queues notification work so request creation is not blocked by notification processing; failed messages can move to a dead-letter queue. |
| **Amazon SNS** | Optional SMS delivery for donors who explicitly consent; SMS is disabled by default until messaging setup is complete. |
| **Amazon EventBridge** | Triggers the request-expiry worker on a schedule. |
| **Amazon CloudWatch** | Stores Lambda execution logs for monitoring and troubleshooting. |
| **AWS SAM / CloudFormation** | Defines, provisions and updates the AWS infrastructure as code. |

### High-level request flow

```text
Donor / Blood-bank user
        |
        v
React + TypeScript website
        |
        +---- Amazon Cognito (sign-in and identity)
        |
        v
Amazon API Gateway (Cognito JWT authorizer)
        |
        v
Python AWS Lambda
        |
        +---- Amazon DynamoDB (profiles, requests, reservations)
        |
        +---- Amazon SQS --> Notification Lambda --> DynamoDB alerts
        |                                      \--> Amazon SNS (optional SMS)
        |
        +---- EventBridge schedule --> Expiry Lambda --> DynamoDB

Website delivery: Private Amazon S3 bucket --> CloudFront --> HTTPS browser
Verification documents: Browser --> short-lived presigned S3 upload --> private S3 bucket
```

## Privacy and safety

- The public request feed should not expose a donor's full address, phone number or precise location.
- SMS is optional and must require explicit donor consent.
- Blood-bank verification documents are stored in a private S3 bucket and accessed through short-lived authorised links.
- Blood-group and distance matching are preliminary outreach filters only. They do not prove transfusion compatibility or donor eligibility.
- Blood-bank professionals remain responsible for donor screening, blood grouping, compatibility testing, collection, storage and confirmation of completed donations.
- Do not enter real patient medical records or use this MVP to manage a real emergency.

## Current MVP boundaries

- Matching uses the donor's self-reported blood group, availability and location as preliminary filters; it is not a clinical compatibility engine.
- Location matching uses the coordinates recorded in donor and request profiles and straight-line distance calculations, not road travel time.
- In-app notifications are the primary alert channel. SMS delivery is optional and is not guaranteed; it requires the appropriate AWS and Indian messaging configuration.
- The project is a hackathon MVP. A real-world rollout requires institutional verification procedures, privacy and retention controls, security review, operational support and clinical/regulatory oversight.

## References: winter blood-donation disruptions in India

1. *Millennium Post* attribution, “Severe blood shortage hits two govt hospitals in South Dinajpur,” 7 January 2026. [Article](https://medicalbuyer.co.in/severe-blood-shortage-hits-two-govt-hospitals-in-south-dinajpur/).
2. *The Tribune*, “Malerkotla: With weather clearing, surgeries set to increase, medical staff gear up,” 28 February 2024. [Article](https://www.tribuneindia.com/news/punjab/with-weather-clearing-surgeries-set-to-increase-medical-staff-gear-up-595251/).
3. Sankalp India Foundation, “How planning mitigated winter blood shortage?” [Organisation's account](https://www.sankalpindia.net/news/how-planning-mitigated-winter-blood-shortage).
4. Sankalp India Foundation, “When to Conduct A Blood Donation Camp?” [Organisation guidance](https://www.sankalpindia.net/when-conduct-blood-donation-camp).

---

**WinterDrop — Every Drop Matters.**

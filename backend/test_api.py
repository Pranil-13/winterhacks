"""API handler tests with mocked AWS clients; run with python -m unittest discover -s backend -v."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from datetime import timedelta
from decimal import Decimal
from unittest.mock import Mock, patch
from botocore.exceptions import ClientError

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")

sys.path.insert(0, os.path.dirname(__file__))
import app


def event(path, method="GET", user="user-1", groups=None, body=None, claims_extra=None):
    claims = {"sub": user, "email": "test@example.com", "cognito:username": "test@example.com"}
    if groups is not None:
        claims["cognito:groups"] = groups
    if claims_extra:
        claims.update(claims_extra)
    return {
        "path": path,
        "httpMethod": method,
        "headers": {"Origin": "http://localhost:5173"},
        "requestContext": {"authorizer": {"claims": claims}},
        "body": json.dumps(body) if body is not None else None,
    }


def unpack(result):
    return result["statusCode"], json.loads(result["body"])


class FakeTable:
    name = "test-table"

    def __init__(self, get_items=None, query_items=None):
        self.get_items = list(get_items or [])
        self.query_items = list(query_items or [])
        self.put_calls = []
        self.update_calls = []
        self.query_calls = []

    def get_item(self, **kwargs):
        if self.get_items:
            value = self.get_items.pop(0)
            return value
        return {"Item": None}

    def put_item(self, **kwargs):
        self.put_calls.append(kwargs)
        return {}

    def update_item(self, **kwargs):
        self.update_calls.append(kwargs)
        return {}

    def query(self, **kwargs):
        self.query_calls.append(kwargs)
        return {"Items": self.query_items, "LastEvaluatedKey": None}


class WinterDropApiTests(unittest.TestCase):
    def test_api_lambda_has_dynamodb_transaction_iam_permissions(self):
        # Regression guard: ordinary DynamoDBCrudPolicy does not grant the
        # TransactWriteItems API action used by pledge/cancel/confirm endpoints.
        template = (Path(__file__).resolve().parent.parent / "template.yaml").read_text(encoding="utf-8")
        self.assertIn("Action: dynamodb:TransactWriteItems", template)
        for table in ("DonorsTable", "RequestsTable", "ReservationsTable", "ResponsesTable", "LabVisitsTable", "NotificationsTable"):
            self.assertIn(f"!GetAtt {table}.Arn", template)

    def test_health_is_public_and_returns_ok(self):
        status, payload = unpack(app.handler({"path": "/health", "httpMethod": "GET"}, None))
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])

    def test_api_root_is_a_public_health_response(self):
        status, payload = unpack(app.handler({"path": "/", "httpMethod": "GET"}, None))
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["service"], "WinterDrop")

    def test_unknown_route_returns_404_not_server_error(self):
        status, payload = unpack(app.handler(event("/not-a-route"), None))
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"], "Route not found")

    def test_identity_accepts_cognito_groups_as_string_and_list(self):
        self.assertEqual(app.identity(event("/", groups="DONORS,BLOOD_BANKS"))[1], ["DONORS", "BLOOD_BANKS"])
        self.assertEqual(app.identity(event("/", groups=["ADMINS"]))[1], ["ADMINS"])

    def test_bank_route_rejects_non_bank_user(self):
        status, payload = unpack(app.handler(event("/banks/requests", groups=["DONORS"]), None))
        self.assertEqual(status, 403)
        self.assertIn("BLOOD_BANKS", payload["error"])

    def test_save_donor_rejects_invalid_coordinates(self):
        with patch.object(app, "DONORS", FakeTable()):
            status, payload = unpack(app.handler(event("/donors", "POST", body={"bloodGroup": "O-", "latitude": 95, "longitude": 70}), None))
        self.assertEqual(status, 400)
        self.assertIn("latitude", payload["error"])

    def test_save_donor_persists_profile_with_decimal_coordinates(self):
        table = FakeTable(get_items=[{"Item": {}}])
        body = {"bloodGroup": "O-", "latitude": 21.17, "longitude": 72.83, "phone": "+919876543210", "consentSms": True, "available": True}
        with patch.object(app, "DONORS", table):
            status, payload = unpack(app.handler(event("/donors", "POST", body=body), None))
        self.assertEqual(status, 200)
        saved = table.put_calls[0]["Item"]
        self.assertIsInstance(saved["latitude"], Decimal)
        self.assertEqual(saved["bloodGroup"], "O-")
        self.assertTrue(saved["consentSms"])
        self.assertEqual(payload["message"], "Donor profile saved")

    def test_save_donor_rejects_sms_consent_without_phone(self):
        table = FakeTable(get_items=[{"Item": {}}])
        with patch.object(app, "DONORS", table):
            status, payload = unpack(app.handler(event("/donors", "POST", body={"bloodGroup": "A+", "latitude": 21.1, "longitude": 72.8, "consentSms": True}), None))
        self.assertEqual(status, 400)
        self.assertIn("phone", payload["error"])

    def test_get_donor_profile_reads_only_current_user(self):
        table = FakeTable(get_items=[{"Item": {"userId": "user-1", "bloodGroup": "B+"}}])
        with patch.object(app, "DONORS", table):
            status, payload = unpack(app.handler(event("/donors/me"), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["bloodGroup"], "B+")

    def test_request_feed_matches_group_and_radius_and_adds_distance(self):
        donor = {"userId": "user-1", "bloodGroup": "O-", "available": True, "latitude": Decimal("21.17"), "longitude": Decimal("72.83")}
        request = {"requestId": "r1", "bloodGroup": "O-", "latitude": Decimal("21.171"), "longitude": Decimal("72.83"), "radiusKm": Decimal("5"), "unitsRequired": 2, "unitsPledged": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2)), "hospital": "Test Bank"}
        donors = FakeTable(get_items=[{"Item": donor}])
        requests = FakeTable(query_items=[request])
        with patch.object(app, "DONORS", donors), patch.object(app, "REQUESTS", requests), patch.object(app, "RESPONSES", FakeTable()):
            status, payload = unpack(app.handler(event("/requests"), None))
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["requests"]), 1)
        self.assertGreater(payload["requests"][0]["distanceKm"], 0)
        self.assertNotIn("latitude", payload["requests"][0])

    def test_request_feed_excludes_wrong_group_and_out_of_radius(self):
        donor = {"userId": "user-1", "bloodGroup": "A+", "available": True, "latitude": Decimal("21.17"), "longitude": Decimal("72.83")}
        wrong_group = {"requestId": "r1", "bloodGroup": "O-", "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "radiusKm": 5, "unitsRequired": 2, "unitsPledged": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2))}
        donors = FakeTable(get_items=[{"Item": donor}])
        requests = FakeTable(query_items=[wrong_group])
        with patch.object(app, "DONORS", donors), patch.object(app, "REQUESTS", requests), patch.object(app, "RESPONSES", FakeTable()):
            status, payload = unpack(app.handler(event("/requests"), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["requests"], [])

    def test_bank_request_list_uses_bank_gsi_and_returns_array(self):
        requests = FakeTable(query_items=[{"requestId": "r1", "bankUserId": "bank-1", "bloodGroup": "O-", "latitude": Decimal("21.1"), "unitsRequired": 2}])
        with patch.object(app, "REQUESTS", requests):
            status, payload = unpack(app.handler(event("/banks/requests", groups=["BLOOD_BANKS"], user="bank-1"), None))
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["requests"]), 1)
        self.assertEqual(requests.query_calls[0]["IndexName"], "BankCreatedIndex")
        self.assertNotIn("latitude", payload["requests"][0])

    def test_donor_reservation_history_uses_donor_index(self):
        reservations = FakeTable(query_items=[{"requestId": "r1", "donorId": "user-1", "status": "PLEDGED", "createdAt": "2026-12-20T10:00:00Z"}])
        requests = FakeTable(get_items=[{"Item": {"requestId": "r1", "bloodGroup": "O-", "latitude": 21.1}}])
        with patch.object(app, "RESERVATIONS", reservations), patch.object(app, "REQUESTS", requests):
            status, payload = unpack(app.handler(event("/reservations/me"), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["reservations"][0]["status"], "PLEDGED")
        self.assertEqual(reservations.query_calls[0]["IndexName"], "DonorReservationsIndex")
        self.assertNotIn("latitude", payload["reservations"][0]["request"])

    def test_personal_request_requires_a_completed_user_profile(self):
        donors = FakeTable(get_items=[{"Item": None}])
        body = {"bloodGroup": "O-", "unitsRequired": 1, "address": {"addressLine1": "12 Main Road", "city": "Ahmedabad", "state": "Gujarat", "postalCode": "380001"}}
        with patch.object(app, "DONORS", donors):
            status, payload = unpack(app.handler(event("/requests", "POST", groups=[], body=body), None))
        self.assertEqual(status, 403)
        self.assertIn("profile", payload["error"])

    def test_create_request_validates_hospital_name(self):
        status, payload = unpack(app.handler(event("/requests", "POST", groups=["BLOOD_BANKS"], body={"bloodGroup": "O-", "unitsRequired": 2, "latitude": 21.1, "longitude": 72.8}), None))
        self.assertEqual(status, 400)
        self.assertIn("name", payload["error"])

    def test_create_request_writes_item_and_queues_notification(self):
        requests = FakeTable()
        queue = Mock()
        body = {"bloodGroup": "O-", "unitsRequired": 2, "latitude": 21.17, "longitude": 72.83, "hospital": "Demo Blood Bank", "bankName": "Demo Blood Bank", "radiusKm": 5, "hoursOpen": 4}
        with patch.object(app, "REQUESTS", requests), patch.object(app, "SQS", queue), patch.object(app, "NOTIFICATION_QUEUE_URL", "https://sqs.test/queue"):
            status, payload = unpack(app.handler(event("/requests", "POST", user="bank-1", groups=["BLOOD_BANKS"], body=body), None))
        self.assertEqual(status, 201)
        self.assertEqual(len(requests.put_calls), 1)
        self.assertTrue(payload["notificationsQueued"])
        self.assertEqual(queue.send_message.call_count, 1)

    def test_bank_upload_url_rejects_unsupported_extension(self):
        status, payload = unpack(app.handler(event("/banks/applications/upload-url", "POST", body={"fileName": "proof.exe", "contentType": "application/octet-stream", "sizeBytes": 100}), None))
        self.assertEqual(status, 400)
        self.assertIn("PDF", payload["error"])

    def test_bank_upload_url_returns_presigned_post(self):
        s3 = Mock()
        s3.generate_presigned_post.return_value = {"url": "https://s3.test", "fields": {"key": "bank-verification/user-1/a/proof.pdf"}}
        with patch.object(app, "S3", s3), patch.object(app, "BANK_DOCUMENTS_BUCKET", "private-bank-docs"):
            status, payload = unpack(app.handler(event("/banks/applications/upload-url", "POST", body={"fileName": "proof.pdf", "contentType": "application/pdf", "sizeBytes": 1000}), None))
        self.assertEqual(status, 200)
        self.assertTrue(payload["fileKey"].startswith("bank-verification/user-1/"))
        s3.generate_presigned_post.assert_called_once()

    def test_bank_application_requires_own_document_key(self):
        with patch.object(app, "BANK_DOCUMENTS_BUCKET", "private-bank-docs"):
            status, payload = unpack(app.handler(event("/banks/applications", "POST", body={"bankName": "Demo", "registrationNumber": "REG-1", "address": "Somewhere", "contactPhone": "+919876543210", "documentKey": "bank-verification/another-user/file.pdf"}), None))
        self.assertEqual(status, 400)
        self.assertIn("document", payload["error"].lower())

    def test_bank_application_persists_after_document_exists(self):
        apps = FakeTable(query_items=[])
        s3 = Mock()
        s3.head_object.return_value = {"ContentLength": 100, "ContentType": "application/pdf"}
        body = {"bankName": "Demo Blood Bank", "registrationNumber": "REG-123", "address": "Surat", "contactPhone": "+919876543210", "documentKey": "bank-verification/user-1/abc/proof.pdf"}
        with patch.object(app, "BANK_DOCUMENTS_BUCKET", "private-docs"), patch.object(app, "S3", s3), patch.object(app, "BANK_APPLICATIONS", apps):
            status, payload = unpack(app.handler(event("/banks/applications", "POST", body=body), None))
        self.assertEqual(status, 201)
        self.assertEqual(apps.put_calls[0]["Item"]["status"], "PENDING")
        self.assertNotIn("documentKey", payload["application"])

    def test_duplicate_pending_bank_application_is_rejected(self):
        apps = FakeTable(query_items=[{"status": "PENDING"}])
        s3 = Mock()
        s3.head_object.return_value = {"ContentLength": 100, "ContentType": "application/pdf"}
        body = {"bankName": "Demo Blood Bank", "registrationNumber": "REG-123", "address": "Surat", "contactPhone": "+919876543210", "documentKey": "bank-verification/user-1/abc/proof.pdf"}
        with patch.object(app, "BANK_DOCUMENTS_BUCKET", "private-docs"), patch.object(app, "S3", s3), patch.object(app, "BANK_APPLICATIONS", apps):
            status, payload = unpack(app.handler(event("/banks/applications", "POST", body=body), None))
        self.assertEqual(status, 409)
        self.assertIn("already", payload["error"])

    def test_admin_list_requires_admin_group(self):
        status, payload = unpack(app.handler(event("/admin/bank-applications", groups=["DONORS"]), None))
        self.assertEqual(status, 403)

    def test_admin_approval_grants_cognito_group(self):
        apps = FakeTable(get_items=[{"Item": {"applicationId": "app-1", "status": "PENDING", "cognitoUsername": "bank@example.com"}}])
        cognito = Mock()
        with patch.object(app, "BANK_APPLICATIONS", apps), patch.object(app, "COGNITO", cognito), patch.object(app, "USER_POOL_ID", "ap-south-1_test"):
            status, payload = unpack(app.handler(event("/admin/bank-applications/app-1/approve", "POST", user="admin-1", groups=["ADMINS"], body={}), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "APPROVED")
        cognito.admin_add_user_to_group.assert_called_once_with(UserPoolId="ap-south-1_test", Username="bank@example.com", GroupName="BLOOD_BANKS")

    def test_admin_reject_updates_application(self):
        apps = FakeTable(get_items=[{"Item": {"applicationId": "app-1", "status": "PENDING", "cognitoUsername": "bank@example.com"}}])
        with patch.object(app, "BANK_APPLICATIONS", apps):
            status, payload = unpack(app.handler(event("/admin/bank-applications/app-1/reject", "POST", groups=["ADMINS"], body={}), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "REJECTED")

    def test_claim_validates_donor_profile_and_transaction(self):
        request_item = {"requestId": "req-1", "bloodGroup": "O-", "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "radiusKm": Decimal("5"), "unitsRequired": 2, "unitsPledged": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=4))}
        donor = {"userId": "user-1", "bloodGroup": "O-", "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "available": True}
        requests = FakeTable(get_items=[{"Item": request_item}, {"Item": {**request_item, "unitsPledged": 1}}])
        donors = FakeTable(get_items=[{"Item": donor}])
        db = Mock()
        db.meta.client.transact_write_items.return_value = {}
        with patch.object(app, "REQUESTS", requests), patch.object(app, "DONORS", donors), patch.object(app, "DYNAMODB", db):
            status, payload = unpack(app.handler(event("/requests/req-1/claim", "POST", body={}), None))
        self.assertEqual(status, 201)
        self.assertIn("reservation", payload)
        db.meta.client.transact_write_items.assert_called_once()

    def test_claim_rejects_out_of_radius_donor(self):
        request_item = {"requestId": "req-1", "bloodGroup": "O-", "latitude": Decimal("19.07"), "longitude": Decimal("72.87"), "radiusKm": Decimal("1"), "unitsRequired": 2, "unitsPledged": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=4))}
        donor = {"userId": "user-1", "bloodGroup": "O-", "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "available": True}
        with patch.object(app, "REQUESTS", FakeTable(get_items=[{"Item": request_item}])), patch.object(app, "DONORS", FakeTable(get_items=[{"Item": donor}])):
            status, payload = unpack(app.handler(event("/requests/req-1/claim", "POST", body={}), None))
        self.assertEqual(status, 403)
        self.assertIn("outside", payload["error"])

    def test_claim_rejects_wrong_blood_group(self):
        request_item = {"requestId": "req-1", "bloodGroup": "O-", "latitude": 21.17, "longitude": 72.83, "radiusKm": 5, "unitsRequired": 1, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2))}
        donor = {"userId": "user-1", "bloodGroup": "A+", "latitude": 21.17, "longitude": 72.83, "available": True}
        with patch.object(app, "REQUESTS", FakeTable(get_items=[{"Item": request_item}])), patch.object(app, "DONORS", FakeTable(get_items=[{"Item": donor}])):
            status, payload = unpack(app.handler(event("/requests/req-1/claim", "POST", body={}), None))
        self.assertEqual(status, 403)

    def test_cancel_uses_transaction(self):
        request_item = {"requestId": "req-1", "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2))}
        requests = FakeTable(get_items=[{"Item": request_item}])
        db = Mock()
        with patch.object(app, "REQUESTS", requests), patch.object(app, "DYNAMODB", db):
            status, payload = unpack(app.handler(event("/requests/req-1/cancel", "POST", body={}), None))
        self.assertEqual(status, 200)
        db.meta.client.transact_write_items.assert_called_once()

    def test_confirm_requires_blood_bank_role(self):
        status, payload = unpack(app.handler(event("/requests/req-1/confirm", "POST", groups=["DONORS"], body={"donorId": "d1"}), None))
        self.assertEqual(status, 403)

    def test_confirm_records_transaction(self):
        db = Mock()
        with patch.object(app, "DYNAMODB", db):
            status, payload = unpack(app.handler(event("/requests/req-1/confirm", "POST", groups=["BLOOD_BANKS"], user="bank-1", body={"donorId": "donor-1"}), None))
        self.assertEqual(status, 200)
        db.meta.client.transact_write_items.assert_called_once()

    def test_cors_origin_is_echoed_only_when_allowlisted(self):
        with patch.object(app, "ALLOWED_ORIGINS", {"https://winterdrop.example", "http://localhost:5173"}):
            result = app.response(200, {"ok": True}, {"headers": {"Origin": "http://localhost:5173"}})
        self.assertEqual(result["headers"]["Access-Control-Allow-Origin"], "http://localhost:5173")


    def test_bank_application_rejects_uploaded_content_type_mismatch(self):
        apps = FakeTable(query_items=[])
        s3 = Mock()
        s3.head_object.return_value = {"ContentLength": 100, "ContentType": "application/octet-stream"}
        body = {"bankName": "Demo Blood Bank", "registrationNumber": "REG-123", "address": "Surat", "contactPhone": "+919876543210", "documentKey": "bank-verification/user-1/abc/proof.pdf"}
        with patch.object(app, "BANK_DOCUMENTS_BUCKET", "private-docs"), patch.object(app, "S3", s3), patch.object(app, "BANK_APPLICATIONS", apps):
            status, payload = unpack(app.handler(event("/banks/applications", "POST", body=body), None))
        self.assertEqual(status, 400)
        self.assertIn("uploaded file", payload["error"].lower())
        self.assertEqual(apps.put_calls, [])

    def test_admin_document_url_requires_admin_and_returns_presigned_url(self):
        apps = FakeTable(get_items=[{"Item": {"applicationId": "app-1", "documentKey": "bank-verification/u1/doc.pdf"}}])
        s3 = Mock()
        s3.generate_presigned_url.return_value = "https://s3.example/signed"
        with patch.object(app, "BANK_APPLICATIONS", apps), patch.object(app, "S3", s3), patch.object(app, "BANK_DOCUMENTS_BUCKET", "private-docs"):
            status, payload = unpack(app.handler(event("/admin/bank-applications/app-1/document-url", "GET", groups=["ADMINS"]), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["url"], "https://s3.example/signed")

    def test_notification_worker_skips_closed_request(self):
        request = {"requestId": "r1", "status": "FILLED", "expiresAt": app.iso(app.now() + timedelta(hours=1)), "unitsPledged": 1, "unitsRequired": 1}
        with patch.object(app, "REQUESTS", FakeTable(get_items=[{"Item": request}])), patch.object(app, "notify_matches") as notify:
            result = app.notification_handler({"Records": [{"body": json.dumps({"requestId": "r1"})}]}, None)
        self.assertEqual(result["processed"], 1)
        notify.assert_not_called()

    def test_notification_worker_notifies_for_open_unexpired_request(self):
        request = {"requestId": "r1", "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=1)), "unitsPledged": 0, "unitsRequired": 1}
        with patch.object(app, "REQUESTS", FakeTable(get_items=[{"Item": request}])), patch.object(app, "notify_matches") as notify:
            result = app.notification_handler({"Records": [{"body": json.dumps({"requestId": "r1"})}]}, None)
        self.assertEqual(result["processed"], 1)
        notify.assert_called_once_with(request)

    def test_expirer_marks_expired_open_request(self):
        expired = {"requestId": "r1", "status": "OPEN", "expiresAt": app.iso(app.now() - timedelta(minutes=1))}
        table = FakeTable(query_items=[expired])
        with patch.object(app, "REQUESTS", table):
            result = app.expire_handler({}, None)
        self.assertEqual(result["expired"], 1)
        self.assertEqual(len(table.update_calls), 1)

    def test_expirer_reconciles_fully_pledged_request_left_open(self):
        filled_but_open = {"requestId": "r-filled", "status": "OPEN", "unitsRequired": 2, "unitsPledged": 2, "expiresAt": app.iso(app.now() + timedelta(hours=1))}
        table = FakeTable(query_items=[filled_but_open])
        with patch.object(app, "REQUESTS", table):
            result = app.expire_handler({}, None)
        self.assertEqual(result["filled"], 1)
        self.assertEqual(len(table.update_calls), 1)
        self.assertEqual(table.update_calls[0]["ExpressionAttributeValues"][":target"], "FILLED")
        self.assertIn("unitsPledged >= unitsRequired", table.update_calls[0]["ConditionExpression"])

    def test_claim_transaction_rechecks_donor_profile(self):
        request_item = {"requestId": "req-1", "bloodGroup": "O-", "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "radiusKm": Decimal("5"), "unitsRequired": 2, "unitsPledged": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=4))}
        donor = {"userId": "user-1", "bloodGroup": "O-", "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "available": True}
        requests = FakeTable(get_items=[{"Item": request_item}, {"Item": {**request_item, "unitsPledged": 1}}])
        donors = FakeTable(get_items=[{"Item": donor}])
        db = Mock()
        with patch.object(app, "REQUESTS", requests), patch.object(app, "DONORS", donors), patch.object(app, "DYNAMODB", db):
            status, _ = unpack(app.handler(event("/requests/req-1/claim", "POST", body={}), None))
        self.assertEqual(status, 201)
        tx = db.meta.client.transact_write_items.call_args.kwargs["TransactItems"]
        self.assertEqual(len(tx), 3)
        self.assertIn("ConditionCheck", tx[2])
        condition = tx[2]["ConditionCheck"]
        self.assertIn("latitude=:lat", condition["ConditionExpression"])
        self.assertIn("longitude=:lon", condition["ConditionExpression"])
        self.assertEqual(condition["ExpressionAttributeValues"][":lat"], {"N": "21.17"})
        self.assertEqual(condition["ExpressionAttributeValues"][":lon"], {"N": "72.83"})

    def test_unapproved_origin_is_not_reflected(self):
        with patch.object(app, "ALLOWED_ORIGINS", {"https://winterdrop.example", "http://localhost:5173"}):
            result = app.response(200, {"ok": True}, {"headers": {"Origin": "https://attacker.example"}})
        self.assertEqual(result["headers"]["Access-Control-Allow-Origin"], "null")


    def test_notify_matches_creates_idempotent_in_app_alert_when_sms_disabled(self):
        donor = {"userId": "donor-1", "bloodGroup": "O-", "available": True, "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "consentSms": False}
        donors = FakeTable(query_items=[donor])
        notifications = FakeTable()
        request = {"requestId": "req-1", "bloodGroup": "O-", "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "radiusKm": Decimal("5"), "unitsRequired": 1, "unitsPledged": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2)), "hospital": "Demo Blood Bank"}
        with patch.object(app, "DONORS", donors), patch.object(app, "NOTIFICATIONS", notifications), patch.object(app, "ENABLE_SMS", False):
            count = app.notify_matches(request)
        self.assertEqual(count, 1)
        saved = notifications.put_calls[0]["Item"]
        self.assertEqual(saved["donorId"], "donor-1")
        self.assertEqual(saved["status"], "UNREAD")
        self.assertEqual(saved["notificationId"], "req-1--donor-1")

    def test_notification_retry_does_not_send_duplicate_sms(self):
        donor = {
            "userId": "donor-1", "bloodGroup": "O-", "available": True,
            "latitude": Decimal("21.17"), "longitude": Decimal("72.83"),
            "consentSms": True, "phone": "+919876543210",
        }
        donors = FakeTable(query_items=[donor])
        notifications = Mock()
        notifications.put_item.side_effect = ClientError(
            {"Error": {"Code": "ConditionalCheckFailedException", "Message": "Already exists"}},
            "PutItem",
        )
        sns = Mock()
        request = {
            "requestId": "req-duplicate", "bloodGroup": "O-",
            "latitude": Decimal("21.17"), "longitude": Decimal("72.83"),
            "radiusKm": Decimal("5"), "unitsRequired": 1, "unitsPledged": 0,
            "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2)),
            "hospital": "Demo Blood Bank",
        }
        with patch.object(app, "DONORS", donors), patch.object(app, "NOTIFICATIONS", notifications), \
             patch.object(app, "SNS", sns), patch.object(app, "ENABLE_SMS", True):
            count = app.notify_matches(request)
        self.assertEqual(count, 0)
        sns.publish.assert_not_called()

    def test_request_feed_skips_legacy_donor_with_invalid_coordinates(self):
        donor = {"userId": "user-1", "bloodGroup": "O-", "available": True, "latitude": "invalid", "longitude": 72.83}
        request = {
            "requestId": "r1", "bloodGroup": "O-", "latitude": Decimal("21.17"),
            "longitude": Decimal("72.83"), "radiusKm": Decimal("5"),
            "unitsRequired": 1, "unitsPledged": 0, "status": "OPEN",
            "expiresAt": app.iso(app.now() + timedelta(hours=2)),
        }
        with patch.object(app, "DONORS", FakeTable(get_items=[{"Item": donor}])), \
             patch.object(app, "REQUESTS", FakeTable(query_items=[request])):
            status, payload = unpack(app.handler(event("/requests"), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["requests"], [])

    def test_notify_matches_skips_out_of_radius_and_unavailable_donors(self):
        donors = FakeTable(query_items=[
            {"userId": "far", "bloodGroup": "O-", "available": True, "latitude": Decimal("19.07"), "longitude": Decimal("72.87")},
            {"userId": "off", "bloodGroup": "O-", "available": False, "latitude": Decimal("21.17"), "longitude": Decimal("72.83")},
        ])
        notifications = FakeTable()
        request = {"requestId": "req-1", "bloodGroup": "O-", "latitude": Decimal("21.17"), "longitude": Decimal("72.83"), "radiusKm": Decimal("1"), "unitsRequired": 1, "unitsPledged": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2))}
        with patch.object(app, "DONORS", donors), patch.object(app, "NOTIFICATIONS", notifications), patch.object(app, "ENABLE_SMS", False):
            count = app.notify_matches(request)
        self.assertEqual(count, 0)
        self.assertEqual(notifications.put_calls, [])

    def test_notification_feed_queries_only_current_donor(self):
        notifications = FakeTable(query_items=[{"notificationId": "n1", "userId": "user-1", "donorId": "user-1", "status": "UNREAD"}])
        with patch.object(app, "NOTIFICATIONS", notifications):
            status, payload = unpack(app.handler(event("/notifications/me"), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["notifications"][0]["userId"], "user-1")
        self.assertEqual(notifications.query_calls[0]["IndexName"], "UserCreatedIndex")

    def test_notification_read_cannot_be_changed_by_another_donor(self):
        notifications = FakeTable(get_items=[{"Item": {"notificationId": "r1--other", "donorId": "other", "status": "UNREAD"}}])
        with patch.object(app, "NOTIFICATIONS", notifications):
            status, payload = unpack(app.handler(event("/notifications/r1--other/read", "POST", user="user-1", body={}), None))
        self.assertEqual(status, 404)
        self.assertEqual(notifications.update_calls, [])

    def test_notification_read_updates_only_owner_record(self):
        notifications = FakeTable(get_items=[{"Item": {"notificationId": "r1--user-1", "donorId": "user-1", "status": "UNREAD"}}])
        with patch.object(app, "NOTIFICATIONS", notifications):
            status, payload = unpack(app.handler(event("/notifications/r1--user-1/read", "POST", user="user-1", body={}), None))
        self.assertEqual(status, 200)
        self.assertEqual(len(notifications.update_calls), 1)


    def test_profile_saves_demographics_and_structured_address(self):
        table = FakeTable(get_items=[{"Item": {}}])
        body = {
            "fullName": "Aarav Mehta", "age": 24, "gender": "MAN", "bloodGroup": "B+",
            "phone": "+919876543210", "canDonate": True, "canRequest": True,
            "address": {"addressLine1": "12 River Road", "addressLine2": "Flat 4", "landmark": "Near Park", "city": "Ahmedabad", "state": "Gujarat", "postalCode": "380001", "country": "India"},
        }
        with patch.object(app, "DONORS", table):
            status, payload = unpack(app.handler(event("/profile", "POST", body=body), None))
        self.assertEqual(status, 200)
        saved = table.put_calls[0]["Item"]
        self.assertEqual(saved["fullName"], "Aarav Mehta")
        self.assertEqual(saved["age"], 24)
        self.assertEqual(saved["address"]["addressLine1"], "12 River Road")
        self.assertNotIn("latitude", saved)
        self.assertEqual(payload["message"], "Profile saved successfully")

    def test_profile_rejects_invalid_postal_code(self):
        body = {"fullName": "Test User", "age": 25, "gender": "MAN", "bloodGroup": "O-", "phone": "+919876543210", "canDonate": True, "canRequest": True, "address": {"addressLine1": "12 Road", "city": "Ahmedabad", "state": "Gujarat", "postalCode": "!"}}
        with patch.object(app, "DONORS", FakeTable(get_items=[{"Item": None}])):
            status, payload = unpack(app.handler(event("/profile", "POST", body=body), None))
        self.assertEqual(status, 400)
        self.assertIn("postal code", payload["error"])

    def test_personal_request_creation_uses_address_and_owner_index(self):
        profile = {"userId": "user-1", "fullName": "Aarav Mehta", "canRequest": True}
        donors = FakeTable(get_items=[{"Item": profile}])
        requests = FakeTable()
        sqs = Mock()
        body = {"bloodGroup": "O-", "unitsRequired": 2, "hoursOpen": 12, "urgency": "URGENT", "address": {"addressLine1": "12 Road", "city": "Ahmedabad", "state": "Gujarat", "postalCode": "380001"}, "notes": "Needed for a planned procedure"}
        with patch.object(app, "DONORS", donors), patch.object(app, "REQUESTS", requests), patch.object(app, "SQS", sqs), patch.object(app, "NOTIFICATION_QUEUE_URL", "https://sqs.test/queue"):
            status, payload = unpack(app.handler(event("/requests", "POST", user="user-1", body=body), None))
        self.assertEqual(status, 201)
        item = requests.put_calls[0]["Item"]
        self.assertEqual(item["requesterUserId"], "user-1")
        self.assertEqual(item["locationKey"], "380001|ahmedabad|gujarat")
        self.assertEqual(item["status"], "OPEN")
        self.assertTrue(payload["notificationsQueued"])

    def test_donor_accept_notifies_request_owner(self):
        donor = {"userId": "donor-1", "fullName": "Donor One", "bloodGroup": "O-", "canDonate": True, "available": True, "locationKey": "380001|ahmedabad|gujarat"}
        request_item = {"requestId": "r1", "requesterUserId": "requester-1", "bloodGroup": "O-", "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2)), "locationKey": "380001|ahmedabad|gujarat", "acceptedCount": 0, "unitsRequired": 1}
        responses = FakeTable()
        notifications = FakeTable()
        db = Mock()
        with patch.object(app, "DONORS", FakeTable(get_items=[{"Item": donor}])), patch.object(app, "REQUESTS", FakeTable(get_items=[{"Item": request_item}])), patch.object(app, "RESPONSES", responses), patch.object(app, "DYNAMODB", db), patch.object(app, "NOTIFICATIONS", notifications):
            status, payload = unpack(app.handler(event("/requests/r1/respond", "POST", user="donor-1", body={"decision": "ACCEPT"}), None))
        self.assertEqual(status, 201)
        transaction = db.meta.client.transact_write_items.call_args.kwargs["TransactItems"]
        self.assertEqual(len(transaction), 4)
        self.assertEqual(transaction[0]["Put"]["Item"]["status"], {"S": "DONOR_ACCEPTED"})
        self.assertIn("acceptedCount < unitsRequired", transaction[1]["ConditionCheck"]["ConditionExpression"])
        self.assertIn("locationKey=:location", transaction[2]["ConditionCheck"]["ConditionExpression"])
        alert = transaction[3]["Put"]["Item"]
        self.assertEqual(alert["userId"], {"S": "requester-1"})
        self.assertEqual(alert["notificationType"], {"S": "REQUEST_ACCEPTED"})
        self.assertEqual(notifications.put_calls, [])

    def test_donor_decline_is_persisted_and_removed_from_feed(self):
        donor = {"userId": "donor-1", "fullName": "Donor One", "bloodGroup": "O-", "canDonate": True, "available": True, "locationKey": "380001|ahmedabad|gujarat"}
        request_item = {"requestId": "r1", "requesterUserId": "requester-1", "bloodGroup": "O-", "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2)), "locationKey": "380001|ahmedabad|gujarat", "acceptedCount": 0, "unitsRequired": 1}
        responses = FakeTable()
        db = Mock()
        with patch.object(app, "DONORS", FakeTable(get_items=[{"Item": donor}])), patch.object(app, "REQUESTS", FakeTable(get_items=[{"Item": request_item}])), patch.object(app, "RESPONSES", responses), patch.object(app, "DYNAMODB", db):
            status, payload = unpack(app.handler(event("/requests/r1/respond", "POST", user="donor-1", body={"decision": "DECLINE"}), None))
        self.assertEqual(status, 201)
        transaction = db.meta.client.transact_write_items.call_args.kwargs["TransactItems"]
        self.assertEqual(len(transaction), 3)
        self.assertEqual(transaction[0]["Put"]["Item"]["status"], {"S": "DECLINED_BY_DONOR"})

    def test_requester_accept_creates_lab_visit_transaction(self):
        request_item = {"requestId": "r1", "requesterUserId": "requester-1", "bloodGroup": "O-", "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2)), "acceptedCount": 0, "unitsRequired": 1, "address": {"addressLine1": "12 Road", "city": "Ahmedabad", "state": "Gujarat", "postalCode": "380001"}}
        donor_response = {"requestId": "r1", "responderId": "donor-1", "status": "DONOR_ACCEPTED", "responderName": "Donor One"}
        db = Mock()
        notifications = FakeTable()
        body = {"decision": "ACCEPT", "visitType": "HOME_SAMPLE_COLLECTION", "visitDate": (app.now() + timedelta(days=1)).date().isoformat(), "visitWindow": "08:00-11:00"}
        requester_profile = {"userId": "requester-1", "fullName": "Requester One", "phone": "+919876543210"}
        with patch.object(app, "DONORS", FakeTable(get_items=[{"Item": requester_profile}])), patch.object(app, "REQUESTS", FakeTable(get_items=[{"Item": request_item}])), patch.object(app, "RESPONSES", FakeTable(get_items=[{"Item": donor_response}])), patch.object(app, "LAB_VISITS", Mock(name="lab-visits")), patch.object(app, "DYNAMODB", db), patch.object(app, "NOTIFICATIONS", notifications):
            status, payload = unpack(app.handler(event("/requests/r1/responses/donor-1/decision", "POST", user="requester-1", body=body), None))
        self.assertEqual(status, 200)
        self.assertEqual(db.meta.client.transact_write_items.call_count, 1)
        transaction = db.meta.client.transact_write_items.call_args.kwargs["TransactItems"]
        self.assertEqual(transaction[2]["Put"]["Item"]["requesterPhone"]["S"], "+919876543210")
        self.assertEqual(len(notifications.put_calls), 2)

    def test_lab_tech_can_accept_requested_visit(self):
        visit = {"visitId": "v1", "requestId": "r1", "requesterUserId": "requester-1", "status": "REQUESTED"}
        table = Mock()
        table.update_item.return_value = {"Attributes": visit}
        notifications = FakeTable()
        with patch.object(app, "LAB_VISITS", table), patch.object(app, "NOTIFICATIONS", notifications):
            status, payload = unpack(app.handler(event("/lab-visits/v1/decision", "POST", user="tech-1", groups=["LAB_TECHS"], body={"decision": "ACCEPT"}), None))
        self.assertEqual(status, 200)
        self.assertEqual(table.update_item.call_args.kwargs["ExpressionAttributeValues"][":status"], "TECH_ACCEPTED")
        self.assertEqual(notifications.put_calls[0]["Item"]["userId"], "requester-1")


    def test_lab_tech_decline_does_not_write_empty_gsi_key(self):
        visit = {"visitId": "v1", "requestId": "r1", "requesterUserId": "requester-1", "status": "TECH_DECLINED"}
        table = Mock()
        table.update_item.return_value = {"Attributes": visit}
        notifications = FakeTable()
        with patch.object(app, "LAB_VISITS", table), patch.object(app, "NOTIFICATIONS", notifications):
            status, payload = unpack(app.handler(event("/lab-visits/v1/decision", "POST", user="tech-1", groups=["LAB_TECHS"], body={"decision": "DECLINE"}), None))
        self.assertEqual(status, 200)
        kwargs = table.update_item.call_args.kwargs
        self.assertNotIn("technicianId", kwargs["UpdateExpression"])
        self.assertNotIn(":tech", kwargs["ExpressionAttributeValues"])
        self.assertEqual(kwargs["ExpressionAttributeValues"][":status"], "TECH_DECLINED")

    def test_requester_can_reschedule_technician_declined_visit(self):
        visit = {"visitId": "v1", "requestId": "r1", "requesterUserId": "requester-1", "status": "TECH_DECLINED", "visitType": "HOME_SAMPLE_COLLECTION"}
        table = FakeTable(get_items=[{"Item": visit}])
        body = {"visitType": "BLOOD_CENTRE_APPOINTMENT", "visitDate": (app.now() + timedelta(days=2)).date().isoformat(), "visitWindow": "11:00-14:00"}
        with patch.object(app, "LAB_VISITS", table):
            status, payload = unpack(app.handler(event("/lab-visits/v1/reschedule", "POST", user="requester-1", body=body), None))
        self.assertEqual(status, 200)
        update = table.update_calls[0]
        self.assertIn("REMOVE technicianId", update["UpdateExpression"])
        self.assertEqual(update["ExpressionAttributeValues"][":requested"], "REQUESTED")
        self.assertEqual(update["ExpressionAttributeValues"][":type"], "BLOOD_CENTRE_APPOINTMENT")

    def test_requester_cannot_reschedule_another_users_visit(self):
        visit = {"visitId": "v1", "requestId": "r1", "requesterUserId": "owner-1", "status": "TECH_DECLINED"}
        with patch.object(app, "LAB_VISITS", FakeTable(get_items=[{"Item": visit}])):
            status, payload = unpack(app.handler(event("/lab-visits/v1/reschedule", "POST", user="attacker", body={"visitType": "BLOOD_CENTRE_APPOINTMENT", "visitDate": (app.now() + timedelta(days=2)).date().isoformat(), "visitWindow": "11:00-14:00"}), None))
        self.assertEqual(status, 404)

    def test_request_feed_matches_structured_postal_address_without_coordinates(self):
        donor = {"userId": "user-1", "bloodGroup": "O-", "available": True, "canDonate": True, "locationKey": "380001|ahmedabad|gujarat"}
        request = {"requestId": "r-address", "bloodGroup": "O-", "locationKey": "380001|ahmedabad|gujarat", "city": "Ahmedabad", "state": "Gujarat", "postalCode": "380001", "unitsRequired": 1, "acceptedCount": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2))}
        with patch.object(app, "DONORS", FakeTable(get_items=[{"Item": donor}])), patch.object(app, "REQUESTS", FakeTable(query_items=[request])), patch.object(app, "RESPONSES", FakeTable()):
            status, payload = unpack(app.handler(event("/requests"), None))
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["requests"]), 1)
        self.assertEqual(payload["requests"][0]["locationMatch"], "Same PIN code and city")
        self.assertNotIn("address", payload["requests"][0])


    def test_request_feed_excludes_requester_own_request(self):
        user = {"userId": "user-1", "bloodGroup": "O-", "available": True, "canDonate": True, "locationKey": "380001|ahmedabad|gujarat"}
        own_request = {"requestId": "own", "requesterUserId": "user-1", "bloodGroup": "O-", "locationKey": "380001|ahmedabad|gujarat", "unitsRequired": 1, "acceptedCount": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2))}
        with patch.object(app, "DONORS", FakeTable(get_items=[{"Item": user}])), patch.object(app, "REQUESTS", FakeTable(query_items=[own_request])), patch.object(app, "RESPONSES", FakeTable()):
            status, payload = unpack(app.handler(event("/requests", user="user-1"), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["requests"], [])

    def test_notification_fanout_skips_request_owner(self):
        owner = {"userId": "requester-1", "bloodGroup": "O-", "available": True, "canDonate": True, "locationKey": "380001|ahmedabad|gujarat"}
        other = {"userId": "donor-1", "bloodGroup": "O-", "available": True, "canDonate": True, "locationKey": "380001|ahmedabad|gujarat"}
        donors = FakeTable(query_items=[owner, other])
        notifications = FakeTable()
        request = {"requestId": "r-self", "requesterUserId": "requester-1", "bloodGroup": "O-", "locationKey": "380001|ahmedabad|gujarat", "unitsRequired": 1, "unitsPledged": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2))}
        with patch.object(app, "DONORS", donors), patch.object(app, "NOTIFICATIONS", notifications), patch.object(app, "ENABLE_SMS", False):
            count = app.notify_matches(request)
        self.assertEqual(count, 1)
        self.assertEqual([item["Item"]["donorId"] for item in notifications.put_calls], ["donor-1"])

    def test_declined_request_is_not_shown_again_to_same_donor(self):
        donor = {"userId": "user-1", "bloodGroup": "O-", "available": True, "canDonate": True, "locationKey": "380001|ahmedabad|gujarat"}
        request = {"requestId": "r1", "bloodGroup": "O-", "locationKey": "380001|ahmedabad|gujarat", "unitsRequired": 1, "acceptedCount": 0, "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2))}
        responses = FakeTable(get_items=[{"Item": {"requestId": "r1", "responderId": "user-1", "status": "DECLINED_BY_DONOR"}}])
        with patch.object(app, "DONORS", FakeTable(get_items=[{"Item": donor}])), patch.object(app, "REQUESTS", FakeTable(query_items=[request])), patch.object(app, "RESPONSES", responses):
            status, payload = unpack(app.handler(event("/requests"), None))
        self.assertEqual(status, 200)
        self.assertEqual(payload["requests"], [])

    def test_technician_queue_does_not_expose_home_address_before_acceptance(self):
        lab_visits = FakeTable(query_items=[{"visitId": "v1", "requestId": "r1", "requesterUserId": "u1", "visitType": "HOME_SAMPLE_COLLECTION", "visitDate": "2026-12-21", "visitWindow": "08:00-11:00", "status": "REQUESTED", "addressJson": "private-address"}])
        with patch.object(app, "LAB_VISITS", lab_visits):
            status, payload = unpack(app.handler(event("/lab-visits/queue", user="tech-1", groups=["LAB_TECHS"]), None))
        self.assertEqual(status, 200)
        self.assertNotIn("address", payload["visits"][0])
        self.assertNotIn("addressJson", payload["visits"][0])
        self.assertNotIn("requesterUserId", payload["visits"][0])
        self.assertNotIn("donorId", payload["visits"][0])
        self.assertNotIn("requesterPhone", payload["visits"][0])

    def test_assigned_technician_receives_address_and_contact_after_acceptance(self):
        visit = {"visitId": "v1", "requestId": "r1", "requesterUserId": "u1", "donorId": "d1", "requesterName": "Requester", "requesterPhone": "+919876543210", "visitType": "HOME_SAMPLE_COLLECTION", "visitDate": "2026-12-22", "visitWindow": "08:00-11:00", "status": "TECH_ACCEPTED", "addressJson": json.dumps({"addressLine1": "12 Main Road", "city": "Ahmedabad", "state": "Gujarat", "postalCode": "380001"})}
        visits = FakeTable(query_items=[visit])
        with patch.object(app, "LAB_VISITS", visits):
            status, payload = unpack(app.handler(event("/lab-visits/assigned", user="tech-1", groups=["LAB_TECHS"]), None))
        self.assertEqual(status, 200)
        assigned = payload["visits"][0]
        self.assertEqual(assigned["requesterPhone"], "+919876543210")
        self.assertEqual(assigned["address"]["addressLine1"], "12 Main Road")
        self.assertNotIn("donorId", assigned)
        self.assertNotIn("requesterUserId", assigned)

    def test_requester_can_decline_donor_offer_without_creating_visit(self):
        request_item = {"requestId": "r1", "requesterUserId": "requester-1", "bloodGroup": "O-", "status": "OPEN", "expiresAt": app.iso(app.now() + timedelta(hours=2)), "acceptedCount": 0, "unitsRequired": 1}
        response_item = {"requestId": "r1", "responderId": "donor-1", "status": "DONOR_ACCEPTED"}
        responses = FakeTable(get_items=[{"Item": request_item}, {"Item": response_item}])
        notifications = FakeTable()
        with patch.object(app, "REQUESTS", responses), patch.object(app, "RESPONSES", responses), patch.object(app, "NOTIFICATIONS", notifications):
            status, payload = unpack(app.handler(event("/requests/r1/responses/donor-1/decision", "POST", user="requester-1", body={"decision": "DECLINE"}), None))
        self.assertEqual(status, 200)
        self.assertEqual(len(responses.update_calls), 1)
        self.assertEqual(notifications.put_calls[0]["Item"]["userId"], "donor-1")

    def test_template_contains_user_response_lab_visit_and_technician_resources(self):
        template = (Path(__file__).resolve().parent.parent / "template.yaml").read_text(encoding="utf-8")
        for value in ("ResponsesTable", "LabVisitsTable", "RequesterCreatedIndex", "UserCreatedIndex", "LAB_TECHS"):
            self.assertIn(value, template)
        # CloudFormation rejects a malformed GSI entry; this guards against an
        # accidental duplicate list item with only IndexName and no KeySchema.
        self.assertEqual(template.count("- IndexName: RequesterCreatedIndex"), 2)
        request_gsi = template.split("RequestsTable:", 1)[1].split("ReservationsTable:", 1)[0]
        self.assertIn("- AttributeName: requesterUserId", request_gsi)
        self.assertIn("KeyType: HASH", request_gsi)


if __name__ == "__main__":
    unittest.main(verbosity=2)

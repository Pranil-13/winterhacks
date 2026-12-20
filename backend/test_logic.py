<<<<<<< HEAD
"""Offline tests: run with `python -m unittest -v` from backend/."""
import os
os.environ.setdefault('AWS_DEFAULT_REGION','ap-south-1')
os.environ.setdefault('AWS_ACCESS_KEY_ID','testing')
os.environ.setdefault('AWS_SECRET_ACCESS_KEY','testing')
os.environ.setdefault('DONORS_TABLE','test-donors')
os.environ.setdefault('REQUESTS_TABLE','test-requests')
os.environ.setdefault('RESERVATIONS_TABLE','test-reservations')
import unittest
import json
from decimal import Decimal
from unittest.mock import patch
from app import distance_km, BLOOD_GROUPS, valid_coords, E164, public_request, identity, handler, dec

class LogicTests(unittest.TestCase):
    def test_same_point_is_zero(self):
        self.assertAlmostEqual(distance_km(21.1702,72.8311,21.1702,72.8311),0,places=5)
    def test_short_distance(self):
        self.assertLess(distance_km(21.1702,72.8311,21.1710,72.8311),1)
    def test_known_distance_is_symmetric(self):
        a=distance_km(21.1702,72.8311,19.0760,72.8777)
        b=distance_km(19.0760,72.8777,21.1702,72.8311)
        self.assertAlmostEqual(a,b,places=8)
    def test_blood_groups(self):
        self.assertEqual(len(BLOOD_GROUPS),8)
    def test_coordinate_validation(self):
        self.assertTrue(valid_coords(21.17,72.83))
        self.assertFalse(valid_coords(91,72.83))
        self.assertFalse(valid_coords('bad',72.83))
        self.assertFalse(valid_coords(float('nan'),72.83))
    def test_phone_e164_validation(self):
        self.assertRegex('+919876543210',E164)
        self.assertNotRegex('9876543210',E164)
    def test_public_request_removes_private_fields(self):
        item={'requestId':'r1','bloodGroup':'O-','latitude':21.1,'longitude':72.8,'bankUserId':'secret','unitsRequired':2}
        safe=public_request(item)
        self.assertNotIn('latitude',safe); self.assertNotIn('bankUserId',safe)
        self.assertEqual(safe['bloodGroup'],'O-')
    def test_cognito_groups_as_string_and_list(self):
        self.assertEqual(identity({'requestContext':{'authorizer':{'claims':{'sub':'u1','cognito:groups':'DONORS,BLOOD_BANKS'}}}})[1],['DONORS','BLOOD_BANKS'])
        self.assertEqual(identity({'requestContext':{'authorizer':{'claims':{'sub':'u1','cognito:groups':['ADMINS']}}}})[1],['ADMINS'])

    def test_decimal_radius_is_dynamodb_safe(self):
        self.assertIsInstance(dec(5.5), Decimal)
        self.assertEqual(dec(5.5), Decimal('5.5'))

    def test_blood_bank_requests_route_returns_paginated_items(self):
        class FakeRequestsTable:
            def scan(self, **kwargs):
                return {'Items': [{'requestId': 'r1', 'bankUserId': 'bank-1', 'status': 'OPEN'}]}

        event = {
            'httpMethod': 'GET',
            'path': '/banks/requests',
            'requestContext': {'authorizer': {'claims': {
                'sub': 'bank-1', 'cognito:groups': 'BLOOD_BANKS'
            }}},
        }
        with patch('app.requests', FakeRequestsTable()):
            result = handler(event, None)
        self.assertEqual(result['statusCode'], 200)
        body = json.loads(result['body'])
        self.assertEqual(body['requests'][0]['requestId'], 'r1')

if __name__=='__main__': unittest.main()
=======
"""Pure validation and utility tests for WinterDrop."""
import os
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")

import unittest
from decimal import Decimal
import app


class LogicTests(unittest.TestCase):
    def test_distance_same_point_zero(self):
        self.assertAlmostEqual(app.distance_km(21.1702, 72.8311, 21.1702, 72.8311), 0, places=6)

    def test_distance_short_pair(self):
        self.assertLess(app.distance_km(21.1702, 72.8311, 21.1710, 72.8311), 1)

    def test_distance_symmetric(self):
        first = app.distance_km(21.1702, 72.8311, 19.0760, 72.8777)
        second = app.distance_km(19.0760, 72.8777, 21.1702, 72.8311)
        self.assertAlmostEqual(first, second, places=8)

    def test_blood_groups_count(self):
        self.assertEqual(len(app.BLOOD_GROUPS), 8)

    def test_valid_coordinates(self):
        self.assertTrue(app.valid_coords(21.17, 72.83))
        self.assertFalse(app.valid_coords(91, 72.83))
        self.assertFalse(app.valid_coords("bad", 72.83))
        self.assertFalse(app.valid_coords(float("nan"), 72.83))
        self.assertFalse(app.valid_coords(float("inf"), 72.83))

    def test_e164_validation(self):
        self.assertRegex("+919876543210", app.E164)
        self.assertNotRegex("9876543210", app.E164)
        self.assertNotRegex("+0123456789", app.E164)

    def test_decimal_conversion(self):
        self.assertEqual(app.decimal_value(5.5), Decimal("5.5"))

    def test_public_request_removes_private_fields(self):
        public = app.public_request({"requestId": "r1", "bloodGroup": "O-", "latitude": 21.1, "longitude": 72.8, "bankUserId": "secret", "unitsRequired": 2})
        self.assertNotIn("latitude", public)
        self.assertNotIn("longitude", public)
        self.assertNotIn("bankUserId", public)
        self.assertEqual(public["bloodGroup"], "O-")

    def test_identity_groups_string(self):
        event = {"requestContext": {"authorizer": {"claims": {"sub": "u1", "cognito:groups": "DONORS,BLOOD_BANKS"}}}}
        self.assertEqual(app.identity(event)[1], ["DONORS", "BLOOD_BANKS"])

    def test_identity_groups_list(self):
        event = {"requestContext": {"authorizer": {"claims": {"sub": "u1", "cognito:groups": ["ADMINS"]}}}}
        self.assertEqual(app.identity(event)[1], ["ADMINS"])

    def test_integer_validation_rejects_fraction(self):
        with self.assertRaises(ValueError):
            app.bounded_int(2.5, 1, 50, "Units")

    def test_integer_validation_rejects_nan(self):
        with self.assertRaises(ValueError):
            app.bounded_int(float("nan"), 1, 50, "Units")

    def test_response_serializes_decimal(self):
        response = app.response(200, {"value": Decimal("2.25")})
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(response["body"], '{"value": 2.25}')


if __name__ == "__main__":
    unittest.main(verbosity=2)
>>>>>>> efcc4ac (debugged)

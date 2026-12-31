import json
import os
import unittest
from unittest.mock import patch
import handler
import mail


class ClosedSeasonTests(unittest.TestCase):
    def test_closed_api_never_reads_or_writes_private_records(self):
        with patch.dict(
            os.environ, {"SEASON_CLOSED": "true", "EMAIL_ENABLED": "true"}
        ), patch(
            "handler.store",
            side_effect=AssertionError("Private store must not be accessed"),
        ):
            for method, path in [
                ("POST", "/bookings"),
                ("POST", "/recovery"),
                ("GET", "/bookings/old-link"),
                ("POST", "/bookings/old-link/cancel"),
                ("GET", "/admin/overview"),
                ("POST", "/admin/shifts"),
            ]:
                response = handler.handler(
                    {"requestContext": {"http": {"method": method}}, "rawPath": path},
                    None,
                )
                self.assertEqual(response["statusCode"], 410)
                self.assertEqual(json.loads(response["body"])["code"], "season_closed")
            response = handler.handler(
                {"requestContext": {"http": {"method": "GET"}}, "rawPath": "/schedule"},
                None,
            )
            self.assertEqual(json.loads(response["body"])["shifts"], [])
            self.assertFalse(mail.enabled())
            self.assertEqual(mail.handler({}, None), {"sent": 0})

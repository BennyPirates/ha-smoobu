"""Tests for the Smoobu API client and occupancy calculation."""

from __future__ import annotations

import base64
import hashlib
import hmac
import sys
import types
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

# Load the library module without importing Home Assistant's integration
# package initializer. The test suite intentionally covers pure API logic.
COMPONENT = Path(__file__).parents[1] / "custom_components" / "smoobu"
package = types.ModuleType("custom_components.smoobu")
package.__path__ = [str(COMPONENT)]
sys.modules["custom_components"] = types.ModuleType("custom_components")
sys.modules["custom_components.smoobu"] = package

from custom_components.smoobu.api import (  # noqa: E402
    Reservation,
    SmoobuClient,
    build_signature,
    calculate_occupancy,
)


class SignatureTests(unittest.TestCase):
    def test_signature_matches_canonical_hmac(self):
        query = {"to": "2026-08-31", "from": "2026-08-01"}
        timestamp = "2026-08-21T12:00:00Z"
        nonce = "550e8400-e29b-41d4-a716-446655440000"
        body = b""

        actual = build_signature(
            "get",
            "/api/reservations",
            query,
            timestamp,
            nonce,
            body,
            "usr_live_test",
            "secret",
        )
        canonical = "\n".join(
            (
                "GET",
                "/api/reservations",
                "from=2026-08-01&to=2026-08-31",
                timestamp,
                nonce,
                hashlib.sha256(body).hexdigest(),
                "usr_live_test",
            )
        )
        expected = base64.b64encode(
            hmac.new(b"secret", canonical.encode(), hashlib.sha256).digest()
        ).decode()
        self.assertEqual(actual, expected)


class OccupancyTests(unittest.TestCase):
    def setUp(self):
        self.current = Reservation(
            id=10,
            apartment_id=42,
            arrival=date(2026, 8, 20),
            departure=date(2026, 8, 25),
            kind="reservation",
            blocked=False,
            guest_name="Current Guest",
            adults=2,
            children=2,
        )
        self.upcoming = Reservation(
            id=11,
            apartment_id=42,
            arrival=date(2026, 9, 1),
            departure=date(2026, 9, 4),
            kind="reservation",
            blocked=False,
            guest_name="Next Guest",
            adults=2,
            children=0,
        )

    def test_current_reservation_makes_apartment_occupied(self):
        result = calculate_occupancy(
            [self.upcoming, self.current], 42, date(2026, 8, 21)
        )

        self.assertTrue(result.occupied)
        self.assertEqual(result.current_reservation, self.current)
        self.assertEqual(result.next_departure, date(2026, 8, 25))
        self.assertEqual(result.current_reservation.guest_count, 4)
        self.assertEqual(
            [reservation.id for reservation in result.upcoming_reservations], [10, 11]
        )

    def test_departure_date_is_vacant_and_next_arrival_is_exposed(self):
        result = calculate_occupancy(
            [self.current, self.upcoming], 42, date(2026, 8, 25)
        )

        self.assertFalse(result.occupied)
        self.assertIsNone(result.current_reservation)
        self.assertEqual(result.next_arrival, date(2026, 9, 1))
        self.assertEqual(result.next_departure, date(2026, 9, 4))

    def test_cancellations_blocked_bookings_and_other_apartments_are_ignored(self):
        ignored = [
            Reservation(
                1, 42, date(2026, 8, 20), date(2026, 8, 25), "cancellation", False
            ),
            Reservation(
                2, 42, date(2026, 8, 20), date(2026, 8, 25), "reservation", True
            ),
            Reservation(
                3, 99, date(2026, 8, 20), date(2026, 8, 25), "reservation", False
            ),
        ]

        result = calculate_occupancy(ignored, 42, date(2026, 8, 21))

        self.assertFalse(result.occupied)
        self.assertIsNone(result.next_arrival)


class FakeResponse:
    def __init__(self, payload):
        self.status = 200
        self._payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None

    async def json(self, content_type=None):
        return self._payload


class FakeSession:
    def __init__(self, payloads):
        self.payloads = iter(payloads)
        self.calls = []

    def get(self, url, *, params, headers):
        self.calls.append((url, params, headers))
        return FakeResponse(next(self.payloads))


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_signed_reservation_query_paginates(self):
        session = FakeSession(
            [
                {
                    "page_count": 2,
                    "bookings": [
                        {
                            "id": 10,
                            "type": "reservation",
                            "arrival": "2026-08-20",
                            "departure": "2026-08-25",
                            "apartment": {"id": 42, "name": "Apartment"},
                            "guest-name": "Harry Potter",
                            "guestId": 156,
                            "adults": 2,
                            "children": 2,
                        }
                    ],
                },
                {
                    "page_count": 2,
                    "bookings": [
                        {
                            "id": 11,
                            "type": "reservation",
                            "arrival": "2026-09-01",
                            "departure": "2026-09-04",
                            "apartment": {"id": 42, "name": "Apartment"},
                            "guest-name": "Hermione Granger",
                            "adults": 1,
                            "children": 0,
                        }
                    ],
                },
            ]
        )
        client = SmoobuClient(session, "usr_live_test", "secret")

        with (
            patch(
                "custom_components.smoobu.api._timestamp",
                return_value="2026-08-21T12:00:00Z",
            ),
            patch(
                "custom_components.smoobu.api.uuid.uuid4",
                return_value="550e8400-e29b-41d4-a716-446655440000",
            ),
        ):
            reservations = await client.async_get_reservations(42, date(2026, 8, 21))

        self.assertEqual([reservation.id for reservation in reservations], [10, 11])
        self.assertEqual(reservations[0].guest_name, "Harry Potter")
        self.assertEqual(reservations[0].guest_id, 156)
        self.assertEqual(reservations[0].guest_count, 4)
        self.assertEqual(len(session.calls), 2)
        url, query, headers = session.calls[0]
        self.assertEqual(url, "https://login.smoobu.com/api/reservations")
        self.assertEqual(query["page"], "1")
        self.assertEqual(query["apartmentId"], "42")
        self.assertEqual(
            headers["X-Signature"],
            build_signature(
                "GET",
                "/api/reservations",
                query,
                "2026-08-21T12:00:00Z",
                "550e8400-e29b-41d4-a716-446655440000",
                b"",
                "usr_live_test",
                "secret",
            ),
        )

    async def test_guest_record_and_messages_are_read(self):
        session = FakeSession(
            [
                {
                    "id": 156,
                    "firstName": "Harry",
                    "lastName": "Potter",
                    "emails": ["harry@example.test"],
                    "telephoneNumbers": ["+49123456789"],
                    "notes": "Late arrival",
                },
                {
                    "page_count": 1,
                    "messages": [
                        {
                            "id": 1,
                            "subject": "Welcome",
                            "message": "Welcome to the apartment",
                            "type": 2,
                            "createdAt": "2026-11-16 15:22:06",
                        }
                    ],
                },
            ]
        )
        client = SmoobuClient(session, "usr_live_test", "secret")

        guest = await client.async_get_guest(156)
        messages = await client.async_get_messages(10)

        self.assertEqual(guest.display_name, "Harry Potter")
        self.assertEqual(guest.emails, ("harry@example.test",))
        self.assertEqual(messages[0].subject, "Welcome")
        self.assertEqual(messages[0].message_type, 2)
        self.assertEqual(messages[0].created_at, "2026-11-16 15:22:06")
        self.assertEqual(
            session.calls[1][0],
            "https://login.smoobu.com/api/reservations/10/messages",
        )


if __name__ == "__main__":
    unittest.main()

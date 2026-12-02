"""Async Smoobu API client and reservation-domain helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

try:
    from aiohttp import ClientError
except ImportError:  # pragma: no cover - Home Assistant supplies aiohttp.

    class ClientError(Exception):
        """Fallback used when pure library tests run without Home Assistant."""


from .const import (
    APARTMENTS_PATH,
    API_BASE_URL,
    GUESTS_PATH,
    MESSAGES_PATH,
    RESERVATIONS_PATH,
)


class SmoobuError(Exception):
    """Base error for Smoobu communication or response parsing."""


class SmoobuAuthError(SmoobuError):
    """Authentication was rejected by Smoobu."""


@dataclass(frozen=True, slots=True)
class Apartment:
    """An apartment returned by Smoobu."""

    id: int
    name: str


@dataclass(frozen=True, slots=True)
class Guest:
    """A Smoobu guest record with contact details when available."""

    id: int
    first_name: str | None = None
    last_name: str | None = None
    company_name: str | None = None
    emails: tuple[str, ...] = ()
    telephone_numbers: tuple[str, ...] = ()
    notes: str | None = None

    @property
    def display_name(self) -> str:
        """Return the guest's best available display name."""
        name = " ".join(part for part in (self.first_name, self.last_name) if part)
        return name or self.company_name or "Guest"


@dataclass(frozen=True, slots=True)
class Reservation:
    """The non-sensitive reservation fields needed by Home Assistant."""

    id: int
    apartment_id: int
    arrival: date
    departure: date
    kind: str
    blocked: bool
    guest_id: int | None = None
    guest_name: str | None = None
    adults: int = 0
    children: int = 0

    @property
    def guest_count(self) -> int:
        """Return the total number of adults and children."""
        return self.adults + self.children


@dataclass(frozen=True, slots=True)
class OccupancyData:
    """Derived apartment occupancy and automation dates."""

    occupied: bool
    current_reservation: Reservation | None
    next_arrival: date | None
    next_departure: date | None
    upcoming_reservations: tuple[Reservation, ...] = ()
    guest_records: tuple[Guest, ...] = ()
    messages: tuple[Message, ...] = ()

    @property
    def focus_reservation(self) -> Reservation | None:
        """Return the active reservation, or the next one while vacant."""
        return self.current_reservation or (
            self.upcoming_reservations[0] if self.upcoming_reservations else None
        )

    @property
    def focus_guest(self) -> Guest | None:
        """Return the guest belonging to the active/next reservation."""
        reservation = self.focus_reservation
        if reservation is None:
            return None
        for candidate, guest in zip(
            self.upcoming_reservations, self.guest_records, strict=False
        ):
            if candidate.id == reservation.id:
                return guest
        return None


@dataclass(frozen=True, slots=True)
class Message:
    """A read-only reservation message."""

    id: int
    subject: str | None = None
    text: str | None = None
    message_type: int | None = None
    created_at: str | None = None


def build_signature(
    method: str,
    path: str,
    query: Mapping[str, str],
    timestamp: str,
    nonce: str,
    body: bytes,
    api_key: str,
    api_secret: str,
) -> str:
    """Create the HMAC-SHA256 signature required by Smoobu."""
    query_string = urlencode(sorted(query.items()))
    body_hash = hashlib.sha256(body).hexdigest()
    canonical = "\n".join(
        (
            method.upper(),
            path,
            query_string,
            timestamp,
            nonce,
            body_hash,
            api_key,
        )
    )
    digest = hmac.new(
        api_secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256
    ).digest()
    return base64.b64encode(digest).decode("ascii")


def _timestamp() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_date(value: Any) -> date:
    if not isinstance(value, str):
        raise SmoobuError("Smoobu returned a reservation without a valid date")
    try:
        return date.fromisoformat(value[:10])
    except ValueError as error:
        raise SmoobuError(
            "Smoobu returned a reservation with an invalid date"
        ) from error


def _int_value(value: Any, description: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise SmoobuError(f"Smoobu returned an invalid {description}") from error


def _optional_int(value: Any) -> int:
    """Parse an optional guest-count field without failing the reservation."""
    if value in (None, ""):
        return 0
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def _parse_reservation(payload: Mapping[str, Any]) -> Reservation:
    apartment = payload.get("apartment")
    if not isinstance(apartment, Mapping):
        raise SmoobuError("Smoobu returned a reservation without an apartment")
    guest_name = (
        payload.get("guest-name")
        or payload.get("guest_name")
        or payload.get("guestName")
    )
    if guest_name is not None:
        guest_name = str(guest_name).strip() or None
    return Reservation(
        id=_int_value(payload.get("id"), "reservation id"),
        apartment_id=_int_value(apartment.get("id"), "apartment id"),
        arrival=_parse_date(payload.get("arrival")),
        departure=_parse_date(payload.get("departure")),
        kind=str(payload.get("type", "reservation")),
        blocked=bool(payload.get("is-blocked-booking", False)),
        guest_id=_optional_int_or_none(
            payload.get("guestId", payload.get("guest_id", payload.get("guest-id")))
        ),
        guest_name=guest_name,
        adults=_optional_int(payload.get("adults")),
        children=_optional_int(payload.get("children")),
    )


def calculate_occupancy(
    reservations: list[Reservation], apartment_id: int, today: date
) -> OccupancyData:
    """Calculate occupancy using Smoobu's date-based rental interval."""
    relevant = sorted(
        (
            reservation
            for reservation in reservations
            if reservation.apartment_id == apartment_id
            and reservation.kind != "cancellation"
            and not reservation.blocked
            and reservation.departure > reservation.arrival
        ),
        key=lambda reservation: (reservation.arrival, reservation.id),
    )
    current = next(
        (
            reservation
            for reservation in relevant
            if reservation.arrival <= today < reservation.departure
        ),
        None,
    )
    future = next(
        (reservation for reservation in relevant if reservation.arrival >= today), None
    )
    upcoming = tuple(
        reservation
        for reservation in relevant
        if (reservation.arrival <= today < reservation.departure)
        or reservation.arrival >= today
    )[:3]
    if current:
        departure = current.departure
    elif future:
        departure = future.departure
    else:
        departure = None
    return OccupancyData(
        occupied=current is not None,
        current_reservation=current,
        next_arrival=future.arrival if future else None,
        next_departure=departure,
        upcoming_reservations=upcoming,
    )


def _optional_int_or_none(value: Any) -> int | None:
    """Parse an optional identifier without treating it as a guest count."""
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _string_tuple(value: Any) -> tuple[str, ...]:
    """Convert a Smoobu string list into a safe immutable tuple."""
    if not isinstance(value, list):
        return ()
    return tuple(str(item).strip() for item in value if str(item).strip())


def _parse_guest(payload: Mapping[str, Any], guest_id: int) -> Guest:
    """Parse a Smoobu guest response."""
    return Guest(
        id=_optional_int_or_none(payload.get("id")) or guest_id,
        first_name=str(payload["firstName"]).strip()
        if payload.get("firstName")
        else None,
        last_name=str(payload["lastName"]).strip() if payload.get("lastName") else None,
        company_name=str(payload["companyName"]).strip()
        if payload.get("companyName")
        else None,
        emails=_string_tuple(payload.get("emails")),
        telephone_numbers=_string_tuple(payload.get("telephoneNumbers")),
        notes=str(payload["notes"]).strip() if payload.get("notes") else None,
    )


def _message_created_at(payload: Mapping[str, Any]) -> str | None:
    """Return the message timestamp; Smoobu sends it as ``createdAt``."""
    for key in ("createdAt", "created_at", "created-at"):
        if value := payload.get(key):
            return str(value).strip() or None
    return None


def _parse_message(payload: Mapping[str, Any]) -> Message:
    """Parse one Smoobu reservation message."""
    return Message(
        id=_int_value(payload.get("id"), "message id"),
        subject=str(payload["subject"]).strip() if payload.get("subject") else None,
        text=(
            str(payload.get("message") or payload.get("text_content") or "").strip()
            or None
        ),
        message_type=_optional_int_or_none(payload.get("type")),
        created_at=_message_created_at(payload),
    )


class SmoobuClient:
    """Small read-only client for the Smoobu HMAC API."""

    def __init__(
        self,
        session: Any,
        api_key: str,
        api_secret: str,
        base_url: str = API_BASE_URL,
    ) -> None:
        self._session = session
        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")

    async def _get_json(
        self, path: str, query: Mapping[str, str] | None = None
    ) -> Mapping[str, Any]:
        query = query or {}
        timestamp = _timestamp()
        nonce = str(uuid.uuid4())
        body = b""
        headers = {
            "X-API-Key": self._api_key,
            "X-Timestamp": timestamp,
            "X-Nonce": nonce,
            "X-Signature": build_signature(
                "GET",
                path,
                query,
                timestamp,
                nonce,
                body,
                self._api_key,
                self._api_secret,
            ),
        }
        try:
            async with self._session.get(
                f"{self._base_url}{path}", params=query, headers=headers
            ) as response:
                if response.status == 401:
                    raise SmoobuAuthError("Smoobu rejected the API credentials")
                if response.status >= 400:
                    raise SmoobuError(f"Smoobu returned HTTP {response.status}")
                payload = await response.json(content_type=None)
        except (ClientError, TimeoutError) as error:
            raise SmoobuError("Unable to connect to Smoobu") from error
        if not isinstance(payload, Mapping):
            raise SmoobuError("Smoobu returned an unexpected response")
        return payload

    async def async_get_apartments(self) -> list[Apartment]:
        payload = await self._get_json(APARTMENTS_PATH)
        raw_apartments = payload.get("apartments", payload.get("data", []))
        if not isinstance(raw_apartments, list):
            raise SmoobuError("Smoobu returned an unexpected apartment list")
        apartments: list[Apartment] = []
        for raw in raw_apartments:
            if not isinstance(raw, Mapping):
                continue
            apartments.append(
                Apartment(
                    id=_int_value(raw.get("id"), "apartment id"),
                    name=str(raw.get("name") or f"Apartment {raw.get('id')}"),
                )
            )
        return apartments

    async def async_get_reservations(
        self, apartment_id: int, today: date
    ) -> list[Reservation]:
        query: dict[str, str] = {
            "apartmentId": str(apartment_id),
            "excludeBlocked": "true",
            "from": (today - timedelta(days=1)).isoformat(),
            "pageSize": "100",
            "showCancellation": "false",
            "to": (today + timedelta(days=366)).isoformat(),
        }
        reservations: list[Reservation] = []
        page = 1
        while True:
            payload = await self._get_json(
                RESERVATIONS_PATH, {**query, "page": str(page)}
            )
            raw_bookings = payload.get("bookings", [])
            if not isinstance(raw_bookings, list):
                raise SmoobuError("Smoobu returned an unexpected reservation list")
            reservations.extend(
                _parse_reservation(raw)
                for raw in raw_bookings
                if isinstance(raw, Mapping)
            )
            page_count = _int_value(payload.get("page_count", page), "page count")
            if page >= page_count:
                return reservations
            page += 1

    async def async_get_guest(self, guest_id: int) -> Guest:
        """Fetch one guest record."""
        payload = await self._get_json(f"{GUESTS_PATH}/{guest_id}")
        raw_guest = payload.get("guest", payload)
        if not isinstance(raw_guest, Mapping):
            raise SmoobuError("Smoobu returned an unexpected guest record")
        return _parse_guest(raw_guest, guest_id)

    async def async_get_messages(self, reservation_id: int) -> list[Message]:
        """Fetch the complete read-only conversation for a reservation."""
        path = MESSAGES_PATH.format(reservation_id=reservation_id)
        messages: list[Message] = []
        page = 1
        while True:
            payload = await self._get_json(
                path,
                {"page": str(page), "onlyRelatedToGuest": "false"},
            )
            raw_messages = payload.get("messages", [])
            if not isinstance(raw_messages, list):
                raise SmoobuError("Smoobu returned an unexpected message list")
            messages.extend(
                _parse_message(raw) for raw in raw_messages if isinstance(raw, Mapping)
            )
            page_count = _int_value(
                payload.get("page_count", page), "message page count"
            )
            if page >= page_count:
                return messages
            page += 1

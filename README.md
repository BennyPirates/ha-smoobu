# Smoobu for Home Assistant

Home Assistant custom integration for Smoobu reservations. It exposes whether
the selected apartment is rented out, guest records and messages for the
focused reservation, and the current and next two reservations.

## Install with HACS

[![Open your Home Assistant instance and add this repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=BennyPirates&repository=ha-smoobu&category=integration)

1. In HACS, add `https://github.com/BennyPirates/ha-smoobu` as a custom
   repository with category **Integration**.
2. Download **Smoobu** and restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and select
   **Smoobu**.
4. Enter the Smoobu HMAC Label and Secret, then select the apartment.

Create the HMAC credentials in Smoobu under **Settings → Advanced → API Keys**.
The Secret is shown only once by Smoobu. Never put either credential in
GitHub, issue reports, or configuration backups that are not protected.

## Renewing credentials

If Smoobu rejects the stored Label and Secret (expired or revoked key), Home
Assistant shows a **Reauthenticate** prompt for the Smoobu entry. Create a new
key in Smoobu and enter it there; the entry reloads with the new credentials
and all entities keep their IDs. To swap credentials proactively, use
**Reconfigure** in the entry's menu.

## Entities

- `binary_sensor.<apartment>_occupied`: on while an active reservation covers
  the current date.
- `sensor.<apartment>_rental_status`: `Rented out` or `Vacant` for display.
- `sensor.<apartment>_guests`: current guests from the active Smoobu reservation;
  or guests from the next reservation when vacant. Adults, children, guest
  name, and reservation ID are attributes.
- `sensor.<apartment>_guest`: the guest record for the active reservation, or
  next reservation when vacant. Contact details and reservation dates are
  attributes.
- `sensor.<apartment>_upcoming_reservations`: number of current/future stays;
  the `reservations` attribute contains up to three names, guest records,
  arrival dates, departure dates, and guest counts.
- `sensor.<apartment>_messages`: number of messages in the focused reservation
  conversation. The `messages` attribute contains the latest 20 messages.
- `sensor.<apartment>_next_arrival`: next reservation arrival date/time.
- `sensor.<apartment>_next_departure`: current reservation departure date/time.

Cancelled reservations and Smoobu blocked bookings are ignored. Occupancy uses
the date interval `[arrival, departure)`, so the apartment is considered vacant
on the departure date. This integration only reads guest records and messages;
it does not send messages or modify bookings.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
ruff format --check .
ruff check .
python -m unittest discover -s tests -v
```

## License

MIT. See [LICENSE](LICENSE).

# Smoobu for Home Assistant

Home Assistant custom integration for Smoobu reservations. It exposes whether
the selected apartment is occupied and provides the next arrival and departure
timestamps for automations.

## Install with HACS

[![Open your Home Assistant instance and add this repository to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=BennyPirates&repository=ha-smoobu&category=integration)

1. In HACS, add `https://github.com/BennyPirates/ha-smoobu` as a custom
   repository with category **Integration**.
2. Download **Smoobu** and restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and select
   **Smoobu**.
4. Enter the Smoobu HMAC API key and secret, then select the apartment.

Create the HMAC credentials in Smoobu under **Settings → Advanced → API Keys**.
The API secret is shown only once by Smoobu. Never put either credential in
GitHub, issue reports, or configuration backups that are not protected.

## Entities

- `binary_sensor.<apartment>_occupied`: on while an active reservation covers
  the current date.
- `sensor.<apartment>_next_arrival`: next reservation arrival date/time.
- `sensor.<apartment>_next_departure`: current reservation departure date/time.

Cancelled reservations and Smoobu blocked bookings are ignored. Occupancy uses
the date interval `[arrival, departure)`, so the apartment is considered vacant
on the departure date.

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

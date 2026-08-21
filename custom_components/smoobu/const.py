"""Constants for the Smoobu integration."""

DOMAIN = "smoobu"
API_BASE_URL = "https://login.smoobu.com"
RESERVATIONS_PATH = "/api/reservations"
APARTMENTS_PATH = "/api/apartments"
GUESTS_PATH = "/api/guests"
MESSAGES_PATH = "/api/reservations/{reservation_id}/messages"

CONF_API_KEY = "api_key"
CONF_API_SECRET = "api_secret"
CONF_APARTMENT_ID = "apartment_id"
CONF_APARTMENT_NAME = "apartment_name"

DEFAULT_SCAN_INTERVAL = 15
PLATFORMS = ["binary_sensor", "sensor"]

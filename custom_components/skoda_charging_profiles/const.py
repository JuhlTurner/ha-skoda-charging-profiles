"""Constants for the Škoda Charging Profiles integration."""

from datetime import timedelta

DOMAIN = "skoda_charging_profiles"
OFFICIAL_SKODA_DOMAIN = "skoda"
CONF_VIN = "vin"
MYSKODA_URL = "https://go.skoda.eu/api-keys"

UPDATE_INTERVAL = timedelta(minutes=15)
WAKE_REFRESH_DELAY = 90
PROFILE_REFRESH_DELAY = 30
CHARGE_MODE_REFRESH_DELAY = 30
WAKE_DATA_MAX_AGE = 120
MIN_COMMAND_REQUESTS_REMAINING = 2

SERVICE_GET_PROFILES = "get_profiles"
SERVICE_UPDATE_PROFILE = "update_profile"
SERVICE_REFRESH = "refresh"

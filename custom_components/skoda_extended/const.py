"""Constants for the Škoda Extended integration."""

from datetime import timedelta

DOMAIN = "skoda_extended"
OFFICIAL_SKODA_DOMAIN = "skoda"
CONF_VIN = "vin"
MYSKODA_URL = "https://go.skoda.eu/api-keys"

UPDATE_INTERVAL = timedelta(minutes=15)
WAKE_REFRESH_DELAY = 90
PROFILE_REFRESH_DELAY = 30
WAKE_DATA_MAX_AGE = 120
MIN_COMMAND_REQUESTS_REMAINING = 2

SERVICE_GET_CHARGING_PROFILES = "get_charging_profiles"
SERVICE_UPDATE_CHARGING_PROFILE = "update_charging_profile"
SERVICE_REFRESH_DATA = "refresh_data"

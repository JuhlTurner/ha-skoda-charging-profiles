"""The Škoda Charging Profiles integration."""

from homeassistant.const import CONF_API_KEY, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import SkodaChargingProfilesApi
from .const import CONF_VIN, DOMAIN
from .coordinator import (
    SkodaChargingProfilesConfigEntry,
    SkodaChargingProfilesData,
    SkodaChargingProfilesUpdateCoordinator,
)
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.SELECT, Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: SkodaChargingProfilesConfigEntry
) -> None:
    """Set up one vehicle from a config entry."""
    vin: str = entry.data[CONF_VIN]
    api_key: str = entry.data[CONF_API_KEY]
    api = SkodaChargingProfilesApi(
        api_key=api_key,
        session=async_get_clientsession(hass),
    )
    coordinator = SkodaChargingProfilesUpdateCoordinator(
        hass=hass,
        entry=entry,
        api=api,
        vin=vin,
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = SkodaChargingProfilesData(
        api=api,
        coordinator=coordinator,
        vin=vin,
    )
    await hass.config_entries.async_forward_entry_setups(entry, _PLATFORMS)


async def async_unload_entry(
    hass: HomeAssistant, entry: SkodaChargingProfilesConfigEntry
) -> None:
    """Unload a config entry and cancel its pending refresh."""
    entry.runtime_data.coordinator.async_cancel_scheduled_refresh()
    await hass.config_entries.async_unload_platforms_or_raise(entry, _PLATFORMS)

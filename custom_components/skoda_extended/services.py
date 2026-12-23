"""Actions for the Škoda Extended integration."""

from typing import Any

import voluptuous as vol
from homeassistant.const import CommonServiceArgument
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import service
from homeassistant.helpers.selector import ConfigEntrySelector

from .const import (
    DOMAIN,
    SERVICE_GET_CHARGING_PROFILES,
    SERVICE_REFRESH_DATA,
    SERVICE_UPDATE_CHARGING_PROFILE,
)
from .coordinator import SkodaExtendedConfigEntry, SkodaExtendedData

_TIME = vol.All(cv.string, vol.Match(r"^([01]\d|2[0-3]):[0-5]\d$"))
_DAYS = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
_SLOT_NUMBER = vol.All(vol.Coerce(int), vol.Range(min=1))
_CONFIG_ENTRY = vol.Required(CommonServiceArgument.CONFIG_ENTRY_ID)
_CONFIG_ENTRY_SELECTOR = ConfigEntrySelector({"integration": DOMAIN})


def _slot(fields: dict[Any, Any]) -> vol.All:
    return vol.All(
        vol.Schema(
            {
                vol.Exclusive("id", "slot"): _SLOT_NUMBER,
                vol.Exclusive("number", "slot"): _SLOT_NUMBER,
                **fields,
            }
        ),
        cv.has_at_least_one_key("id", "number"),
    )


GET_CHARGING_PROFILES_SCHEMA = vol.Schema({_CONFIG_ENTRY: _CONFIG_ENTRY_SELECTOR})

REFRESH_DATA_SCHEMA = vol.Schema(
    {
        _CONFIG_ENTRY: _CONFIG_ENTRY_SELECTOR,
        vol.Optional("wake", default=False): cv.boolean,
    }
)

UPDATE_CHARGING_PROFILE_SCHEMA = vol.Schema(
    {
        _CONFIG_ENTRY: _CONFIG_ENTRY_SELECTOR,
        vol.Required("profile_id"): _SLOT_NUMBER,
        vol.Optional("target_state_of_charge"): vol.All(
            vol.Coerce(int), vol.In(range(50, 101, 10))
        ),
        vol.Optional("minimum_state_of_charge"): vol.All(
            vol.Coerce(int), vol.In(range(0, 101, 10))
        ),
        vol.Optional("minimum_state_of_charge_enabled"): cv.boolean,
        vol.Optional("maximum_charging_current"): vol.In(["MAXIMUM", "REDUCED"]),
        vol.Optional("auto_unlock_plug_when_charged"): cv.boolean,
        vol.Optional("preferred_charging_times"): [
            _slot(
                {
                    vol.Optional("enabled"): cv.boolean,
                    vol.Optional("start"): _TIME,
                    vol.Optional("end"): _TIME,
                }
            )
        ],
        vol.Optional("timers"): [
            _slot(
                {
                    vol.Optional("enabled"): cv.boolean,
                    vol.Optional("time"): _TIME,
                    vol.Exclusive("days", "schedule"): vol.All(
                        cv.ensure_list, vol.Length(min=1), [vol.In(_DAYS)]
                    ),
                    vol.Exclusive("one_off_day", "schedule"): vol.In(_DAYS),
                }
            )
        ],
    }
)


def _runtime_data(call: ServiceCall) -> SkodaExtendedData:
    entry: SkodaExtendedConfigEntry = service.async_get_config_entry(
        call.hass,
        DOMAIN,
        call.data[CommonServiceArgument.CONFIG_ENTRY_ID],
    )
    if not hasattr(entry, "runtime_data"):
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="not_loaded",
        )
    return entry.runtime_data


async def _async_get_charging_profiles(call: ServiceCall) -> ServiceResponse:
    """Return fresh charging profiles for a config entry."""
    return await _runtime_data(call).coordinator.async_read_charging_profiles()


async def _async_update_charging_profile(call: ServiceCall) -> None:
    """Update one charging profile without replacing unrelated fields."""
    changes = {
        key: value
        for key, value in call.data.items()
        if key not in (CommonServiceArgument.CONFIG_ENTRY_ID, "profile_id")
    }
    if not changes:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_profile_changes",
        )
    await _runtime_data(call).coordinator.async_update_profile(
        call.data["profile_id"], changes
    )


async def _async_refresh_data(call: ServiceCall) -> None:
    """Refresh immediately, optionally using the wake-up workaround first."""
    coordinator = _runtime_data(call).coordinator
    if call.data["wake"]:
        await coordinator.async_wake_and_refresh()
    else:
        await coordinator.async_refresh_data()


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration actions."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_CHARGING_PROFILES,
        _async_get_charging_profiles,
        schema=GET_CHARGING_PROFILES_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UPDATE_CHARGING_PROFILE,
        _async_update_charging_profile,
        schema=UPDATE_CHARGING_PROFILE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH_DATA,
        _async_refresh_data,
        schema=REFRESH_DATA_SCHEMA,
    )

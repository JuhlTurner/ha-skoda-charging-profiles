"""Charge-mode select for the Škoda Charging Profiles integration."""

from typing import override

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from skoda_public_api.models.enums import ChargeMode

from .coordinator import (
    SkodaChargingProfilesConfigEntry,
    SkodaChargingProfilesUpdateCoordinator,
)
from .entity import SkodaChargingProfilesEntity

PARALLEL_UPDATES = 1

_CHARGE_MODE_OPTIONS: dict[ChargeMode, str] = {
    ChargeMode.MANUAL: "manual",
    ChargeMode.TIMER: "timer",
    ChargeMode.TIMER_CHARGING_WITH_CLIMATISATION: "timer_with_climatisation",
    ChargeMode.PREFERRED_CHARGING_TIMES: "preferred_charging_times",
    ChargeMode.ONLY_OWN_CURRENT: "only_own_current",
    ChargeMode.IMMEDIATE_DISCHARGING: "immediate_discharging",
    ChargeMode.HOME_STORAGE_CHARGING: "home_storage_charging",
}

_OPTION_CHARGE_MODES: dict[str, ChargeMode] = {
    option: mode for mode, option in _CHARGE_MODE_OPTIONS.items()
}


def _charge_mode_options(
    coordinator: SkodaChargingProfilesUpdateCoordinator,
) -> list[str]:
    """Return the selectable options among the modes the vehicle reports."""
    charging = coordinator.data.vehicle_response.vehicle.charging
    settings = charging.settings if charging else None
    available = settings.available_charge_modes if settings else None
    return [
        option
        for mode, option in _CHARGE_MODE_OPTIONS.items()
        if available is None or mode in available
    ]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SkodaChargingProfilesConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the charge-mode select when the vehicle supports it."""
    coordinator = entry.runtime_data.coordinator
    if coordinator.supports_set_charge_mode() and _charge_mode_options(coordinator):
        async_add_entities([ChargeModeSelect(coordinator)])


class ChargeModeSelect(SkodaChargingProfilesEntity, SelectEntity):
    """Select the charge mode among the modes the vehicle supports."""

    _attr_translation_key = "charge_mode"
    _attr_icon = "mdi:car-electric"

    def __init__(self, coordinator: SkodaChargingProfilesUpdateCoordinator) -> None:
        """Initialize the select with the vehicle's available charge modes."""
        super().__init__(coordinator, "charge_mode")

    @property
    def options(self) -> list[str]:
        """Return the currently available charge mode options.

        The vehicle's availableChargeModes list changes dynamically (e.g.
        PREFERRED_CHARGING_TIMES only appears when a charging plan is active),
        so options are recomputed on every coordinator update.
        """
        return _charge_mode_options(self.coordinator)

    @property
    def current_option(self) -> str | None:
        """Return the current charge mode as a select option."""
        charging = self.coordinator.data.vehicle_response.vehicle.charging
        settings = charging.settings if charging else None
        mode = settings.preferred_charge_mode if settings else None
        return _CHARGE_MODE_OPTIONS.get(mode)

    @override
    async def async_select_option(self, option: str) -> None:
        """Send the selected charge mode to the vehicle."""
        await self.coordinator.async_set_charge_mode(_OPTION_CHARGE_MODES[option])

"""Charging-profile sensor for the Škoda Charging Profiles integration."""

from copy import deepcopy
from typing import Any, override

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from skoda_public_api.models.enums import VehicleCapability

from .coordinator import SkodaChargingProfilesConfigEntry, SkodaChargingProfilesUpdateCoordinator
from .entity import SkodaChargingProfilesEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SkodaChargingProfilesConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the charging-profile sensor when the vehicle supports it."""
    coordinator = entry.runtime_data.coordinator
    response = coordinator.data.vehicle_response
    if VehicleCapability.CHARGING_PROFILES in response.supported_capabilities():
        async_add_entities([ChargingProfilesSensor(coordinator)])


class ChargingProfilesSensor(SkodaChargingProfilesEntity, SensorEntity):
    """Expose all raw charging profiles as sensor attributes."""

    _attr_translation_key = "charging_profiles"
    _attr_icon = "mdi:ev-station"
    _attr_native_unit_of_measurement = "profiles"

    def __init__(self, coordinator: SkodaChargingProfilesUpdateCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, "charging_profiles")

    @property
    def native_value(self) -> int | None:
        """Return the number of saved charging profiles."""
        profiles = self.coordinator.data.charging_profiles
        if profiles is None or not isinstance(profiles.get("profiles"), list):
            return None
        return len(profiles["profiles"])

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return complete profiles and API quota metadata."""
        profiles = self.coordinator.data.charging_profiles
        if profiles is None:
            return None
        attributes = deepcopy(profiles)
        attributes.update(
            {
                "api_requests_remaining": self.coordinator.data.rate_limit_remaining,
                "api_rate_limit_reset": self.coordinator.data.rate_limit_reset,
                "api_key_expires_at": self.coordinator.data.api_key_expires_at,
            }
        )
        return attributes

    @override
    @property
    def available(self) -> bool:
        """Return whether the latest response contains profile data."""
        return super().available and self.native_value is not None

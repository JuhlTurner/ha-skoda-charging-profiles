"""Refresh buttons for the Škoda Charging Profiles integration."""

from typing import override

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SkodaChargingProfilesConfigEntry, SkodaChargingProfilesUpdateCoordinator
from .entity import SkodaChargingProfilesEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SkodaChargingProfilesConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up refresh and supported wake buttons."""
    coordinator = entry.runtime_data.coordinator
    entities: list[SkodaChargingProfilesEntity] = [RefreshButton(coordinator)]
    if coordinator.supports_wake():
        entities.append(WakeButton(coordinator))
    async_add_entities(entities)


class RefreshButton(SkodaChargingProfilesEntity, ButtonEntity):
    """Poll the vehicle immediately without sending a vehicle command."""

    _attr_translation_key = "refresh"
    _attr_icon = "mdi:refresh"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SkodaChargingProfilesUpdateCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator, "refresh")

    @override
    @property
    def available(self) -> bool:
        """Keep the button available so polling can be retried."""
        return True

    @override
    async def async_press(self) -> None:
        """Refresh the vehicle data."""
        await self.coordinator.async_refresh_data()


class WakeButton(SkodaChargingProfilesEntity, ButtonEntity):
    """Wake the vehicle with a no-op charge-mode command, then poll."""

    _attr_translation_key = "wake_and_refresh"
    _attr_icon = "mdi:car-connected"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SkodaChargingProfilesUpdateCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator, "wake_and_refresh")

    @override
    @property
    def available(self) -> bool:
        """Keep the button available so waking can be retried."""
        return True

    @override
    async def async_press(self) -> None:
        """Wake the vehicle and schedule a fresh poll."""
        await self.coordinator.async_wake_and_refresh()

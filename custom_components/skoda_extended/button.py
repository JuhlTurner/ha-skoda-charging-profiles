"""Refresh buttons for the Škoda Extended integration."""

from typing import override

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SkodaExtendedConfigEntry, SkodaExtendedUpdateCoordinator
from .entity import SkodaExtendedEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SkodaExtendedConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up refresh and supported wake buttons."""
    coordinator = entry.runtime_data.coordinator
    entities: list[SkodaExtendedEntity] = [SkodaRefreshButton(coordinator)]
    if coordinator.supports_wake():
        entities.append(SkodaWakeButton(coordinator))
    async_add_entities(entities)


class SkodaRefreshButton(SkodaExtendedEntity, ButtonEntity):
    """Poll the vehicle immediately without sending a vehicle command."""

    _attr_translation_key = "refresh_data"
    _attr_icon = "mdi:refresh"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SkodaExtendedUpdateCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator, "refresh_data")

    @override
    @property
    def available(self) -> bool:
        """Keep the button available so polling can be retried."""
        return True

    @override
    async def async_press(self) -> None:
        """Refresh the vehicle data."""
        await self.coordinator.async_refresh_data()


class SkodaWakeButton(SkodaExtendedEntity, ButtonEntity):
    """Wake the vehicle with a no-op charge-mode command, then poll."""

    _attr_translation_key = "wake_and_refresh"
    _attr_icon = "mdi:car-connected"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SkodaExtendedUpdateCoordinator) -> None:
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

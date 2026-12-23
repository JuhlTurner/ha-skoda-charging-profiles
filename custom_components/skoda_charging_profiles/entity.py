"""Base entity for the Škoda Charging Profiles integration."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import OFFICIAL_SKODA_DOMAIN
from .coordinator import SkodaChargingProfilesUpdateCoordinator


class SkodaChargingProfilesEntity(CoordinatorEntity[SkodaChargingProfilesUpdateCoordinator]):
    """An entity attached to the same device as the official integration."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SkodaChargingProfilesUpdateCoordinator, key: str) -> None:
        """Initialize an entity with a stable VIN-based unique ID."""
        super().__init__(coordinator)
        self.vin = coordinator.vin
        self._attr_unique_id = f"{self.vin}_{key}"
        vehicle = coordinator.data.vehicle_response.vehicle
        self._attr_device_info = DeviceInfo(
            identifiers={(OFFICIAL_SKODA_DOMAIN, self.vin)},
            name=vehicle.name or f"Škoda {self.vin}",
            manufacturer="Škoda Auto",
            serial_number=self.vin,
        )

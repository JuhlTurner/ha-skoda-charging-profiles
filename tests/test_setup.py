"""Integration-level setup tests using Home Assistant's entity platforms."""

from pathlib import Path
from types import MappingProxyType
from typing import Any
from unittest.mock import Mock

from homeassistant import config_entries, loader
from homeassistant import setup as ha_setup
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry, entity_platform, entity_registry
from skoda_public_api.models.vehicle import VehicleResponse

import custom_components.skoda_charging_profiles as integration
from custom_components.skoda_charging_profiles.api import SkodaVehicleData

from .conftest import VIN


async def test_config_entry_sets_up_all_entities(
    tmp_path: Path,
    monkeypatch: Any,
    raw_vehicle: dict[str, Any],
) -> None:
    """All entities finish platform setup with valid Home Assistant references."""

    class FakeApi:
        rate_limit_remaining = 10
        rate_limit_reset = 3600
        api_key_expires_at = None

        def __init__(self, api_key: str, session: Mock) -> None:
            pass

        async def async_get_vehicle(
            self, vin: str, include: list[str] | None = None
        ) -> SkodaVehicleData:
            return SkodaVehicleData(
                response=VehicleResponse.model_validate(raw_vehicle),
                raw=raw_vehicle,
            )

        async def async_set_charge_mode(self, vin: str, mode: Any) -> None:
            pass

        async def async_update_charging_profile(
            self, vin: str, profile: dict[str, Any]
        ) -> None:
            pass

    async def skip_requirements(*args: Any) -> None:
        pass

    monkeypatch.setattr(integration, "SkodaChargingProfilesApi", FakeApi)
    monkeypatch.setattr(integration, "async_get_clientsession", lambda hass: Mock())
    monkeypatch.setattr(config_entries, "async_process_deps_reqs", skip_requirements)
    monkeypatch.setattr(ha_setup, "async_process_deps_reqs", skip_requirements)

    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "custom_components").symlink_to(
        Path(__file__).parents[1] / "custom_components",
        target_is_directory=True,
    )
    (config_dir / "configuration.yaml").touch()

    hass = HomeAssistant(str(config_dir))
    loader.async_setup(hass)
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await hass.config_entries.async_initialize()
    device_registry.async_setup(hass)
    await device_registry.async_load(hass)
    await entity_registry.async_load(hass)
    entry = ConfigEntry(
        data={"vin": VIN, "api_key": "test-key"},
        discovery_keys=MappingProxyType({}),
        domain="skoda_charging_profiles",
        entry_id="test-entry",
        minor_version=1,
        options={},
        source="user",
        subentries_data=[],
        title="Test vehicle",
        unique_id=VIN,
        version=1,
    )

    try:
        await hass.config_entries.async_add(entry)
        await hass.async_block_till_done()

        assert entry.state is ConfigEntryState.LOADED
        registry = entity_registry.async_get(hass)
        registered = [
            entity
            for entity in registry.entities.values()
            if entity.config_entry_id == entry.entry_id
        ]
        assert len(registered) == 3

        platforms = entity_platform.async_get_platforms(hass, "skoda_charging_profiles")
        entities = [
            entity for platform in platforms for entity in platform.entities.values()
        ]
        assert len(entities) == 3
        assert all(entity.hass is hass for entity in entities)
    finally:
        await hass.async_stop()

"""Tests for profile commands and the wake-up workaround."""

import asyncio
import time
from copy import deepcopy
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from skoda_public_api.models.enums import ChargeMode
from skoda_public_api.models.vehicle import VehicleResponse

from custom_components.skoda_charging_profiles.api import SkodaVehicleData
from custom_components.skoda_charging_profiles.const import (
    CHARGE_MODE_REFRESH_DELAY,
    PROFILE_REFRESH_DELAY,
    WAKE_REFRESH_DELAY,
)
from custom_components.skoda_charging_profiles.coordinator import (
    SkodaChargingProfilesState,
    SkodaChargingProfilesUpdateCoordinator,
)
from custom_components.skoda_charging_profiles.profiles import extract_charging_profiles

from .conftest import VIN


class FakeApi:
    """In-memory API double returning fresh raw vehicle data."""

    def __init__(self, raw_vehicle: dict[str, Any]) -> None:
        self.raw_vehicle = deepcopy(raw_vehicle)
        self.response = VehicleResponse.model_validate(deepcopy(raw_vehicle))
        self.rate_limit_remaining = 10
        self.rate_limit_reset = 3600
        self.api_key_expires_at = None
        self.includes: list[list[str] | None] = []
        self.updated_profiles: list[dict[str, Any]] = []
        self.charge_modes: list[ChargeMode] = []

    async def async_get_vehicle(
        self, vin: str, include: list[str] | None = None
    ) -> SkodaVehicleData:
        self.includes.append(include)
        return SkodaVehicleData(
            response=self.response,
            raw=deepcopy(self.raw_vehicle),
        )

    async def async_update_charging_profile(
        self, vin: str, profile: dict[str, Any]
    ) -> None:
        self.updated_profiles.append(deepcopy(profile))

    async def async_set_charge_mode(self, vin: str, mode: ChargeMode) -> None:
        self.charge_modes.append(mode)


def make_state(raw_vehicle: dict[str, Any]) -> SkodaChargingProfilesState:
    """Build coordinator state from a raw response."""
    return SkodaChargingProfilesState(
        vin=VIN,
        vehicle_response=VehicleResponse.model_validate(deepcopy(raw_vehicle)),
        charging_profiles=extract_charging_profiles(raw_vehicle),
        rate_limit_remaining=10,
        rate_limit_reset=3600,
        api_key_expires_at=None,
    )


def make_coordinator(
    api: FakeApi, raw_vehicle: dict[str, Any]
) -> SkodaChargingProfilesUpdateCoordinator:
    """Build a coordinator without starting Home Assistant's polling scheduler."""
    coordinator = object.__new__(SkodaChargingProfilesUpdateCoordinator)
    coordinator.api = api
    coordinator.vin = VIN
    coordinator.data = make_state(raw_vehicle)
    coordinator._last_successful_update = time.monotonic()
    coordinator._cancel_refresh = None
    coordinator._wake_lock = asyncio.Lock()
    coordinator._profile_lock = asyncio.Lock()
    coordinator.async_update_listeners = Mock()
    coordinator._schedule_follow_up_refresh = Mock()
    return coordinator


def test_native_coordinator_schedule_method_is_not_overridden() -> None:
    """Entity listeners can still use Home Assistant's native scheduler."""
    assert (
        SkodaChargingProfilesUpdateCoordinator._schedule_refresh
        is DataUpdateCoordinator._schedule_refresh
    )


async def test_update_profile_fetches_and_sends_complete_fresh_profile(
    raw_vehicle: dict[str, Any],
) -> None:
    """A stale cached profile never overwrites newer app-side changes."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    api.raw_vehicle["vehicle"]["chargingProfiles"]["profiles"][0]["settings"][
        "targetStateOfChargeInPercent"
    ] = 70

    await coordinator.async_update_profile(1, {"target_state_of_charge": 90})

    assert api.includes == [["chargingProfiles"]]
    assert len(api.updated_profiles) == 1
    sent = api.updated_profiles[0]
    assert sent["settings"]["targetStateOfChargeInPercent"] == 90
    assert sent["settings"]["futureSetting"] == {"nested": True}
    assert sent["preferredChargingTimes"][0]["futureSlotField"] == "keep"
    assert sent["timers"][0]["futureTimerField"] == "keep"
    assert sent["futureProfileField"] == {"keep": True}
    coordinator._schedule_follow_up_refresh.assert_called_once_with(
        PROFILE_REFRESH_DELAY
    )
    assert coordinator.data.charging_profiles["profiles"][0] == sent


async def test_update_profile_checks_quota_before_writing(
    raw_vehicle: dict[str, Any],
) -> None:
    """A read leaving too little quota prevents the update and follow-up poll."""
    api = FakeApi(raw_vehicle)
    api.rate_limit_remaining = 1
    coordinator = make_coordinator(api, raw_vehicle)

    with pytest.raises(HomeAssistantError) as raised:
        await coordinator.async_update_profile(1, {"target_state_of_charge": 90})

    assert raised.value.translation_key == "rate_limit_exceeded"
    assert api.updated_profiles == []
    coordinator._schedule_follow_up_refresh.assert_not_called()


async def test_update_profile_rejects_missing_slot(
    raw_vehicle: dict[str, Any],
) -> None:
    """An invalid slot is rejected before a write is sent."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    with pytest.raises(HomeAssistantError) as raised:
        await coordinator.async_update_profile(
            1, {"preferred_charging_times": [{"number": 2, "enabled": True}]}
        )
    assert raised.value.translation_key == "invalid_profile_update"
    assert api.updated_profiles == []


async def test_read_profiles_returns_fresh_independent_data(
    raw_vehicle: dict[str, Any],
) -> None:
    """The read action returns fresh data without exposing the cached object."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    result = await coordinator.async_read_charging_profiles()
    result["profiles"][0]["name"] = "Changed locally"
    assert coordinator.data.charging_profiles["profiles"][0]["name"] == "Home"
    assert api.includes == [["chargingProfiles"]]


async def test_wake_resends_current_mode_and_schedules_refresh(
    raw_vehicle: dict[str, Any],
) -> None:
    """Wake-up is a no-op charge-mode command followed by a 90-second poll."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    await coordinator.async_wake_and_refresh()
    assert api.charge_modes == [ChargeMode.TIMER]
    coordinator._schedule_follow_up_refresh.assert_called_once_with(WAKE_REFRESH_DELAY)
    coordinator.async_update_listeners.assert_not_called()


async def test_wake_refreshes_stale_mode_first(raw_vehicle: dict[str, Any]) -> None:
    """A stale cached mode is refreshed before it can be sent back."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    coordinator._last_successful_update = 0
    coordinator.async_refresh_data = AsyncMock()
    await coordinator.async_wake_and_refresh()
    coordinator.async_refresh_data.assert_awaited_once_with()
    assert api.charge_modes == [ChargeMode.TIMER]


async def test_wake_requires_explicit_operation(raw_vehicle: dict[str, Any]) -> None:
    """The integration does not guess wake support for a vehicle."""
    raw_vehicle["vehicle"]["operations"] = []
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    with pytest.raises(HomeAssistantError) as raised:
        await coordinator.async_wake_and_refresh()
    assert raised.value.translation_key == "wake_not_supported"
    assert api.charge_modes == []


async def test_wake_requires_known_mode(raw_vehicle: dict[str, Any]) -> None:
    """An unknown mode is never sent as a wake-up command."""
    raw_vehicle["vehicle"]["charging"]["settings"]["preferredChargeMode"] = "UNKNOWN"
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    with pytest.raises(HomeAssistantError) as raised:
        await coordinator.async_wake_and_refresh()
    assert raised.value.translation_key == "wake_mode_unavailable"
    assert api.charge_modes == []


async def test_wake_checks_quota(raw_vehicle: dict[str, Any]) -> None:
    """Wake-up is refused when the command and follow-up poll would exceed quota."""
    api = FakeApi(raw_vehicle)
    api.rate_limit_remaining = 1
    coordinator = make_coordinator(api, raw_vehicle)
    with pytest.raises(HomeAssistantError) as raised:
        await coordinator.async_wake_and_refresh()
    assert raised.value.translation_key == "rate_limit_exceeded"
    assert api.charge_modes == []


async def test_set_charge_mode_sends_command_and_schedules_refresh(
    raw_vehicle: dict[str, Any],
) -> None:
    """A mode change is sent once, cached, and confirmed by a later poll."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    await coordinator.async_set_charge_mode(ChargeMode.MANUAL)
    assert api.charge_modes == [ChargeMode.MANUAL]
    coordinator._schedule_follow_up_refresh.assert_called_once_with(
        CHARGE_MODE_REFRESH_DELAY
    )
    settings = coordinator.data.vehicle_response.vehicle.charging.settings
    assert settings.preferred_charge_mode is ChargeMode.MANUAL
    coordinator.async_update_listeners.assert_called_once_with()


async def test_set_charge_mode_rejects_unavailable_mode(
    raw_vehicle: dict[str, Any],
) -> None:
    """A mode the vehicle does not list is refused before any command."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    with pytest.raises(HomeAssistantError) as raised:
        await coordinator.async_set_charge_mode(ChargeMode.PREFERRED_CHARGING_TIMES)
    assert raised.value.translation_key == "charge_mode_not_supported"
    assert api.charge_modes == []
    coordinator._schedule_follow_up_refresh.assert_not_called()


async def test_set_charge_mode_rejects_unknown_mode(
    raw_vehicle: dict[str, Any],
) -> None:
    """The UNKNOWN fallback is never sent to the vehicle."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    with pytest.raises(HomeAssistantError) as raised:
        await coordinator.async_set_charge_mode(ChargeMode.UNKNOWN)
    assert raised.value.translation_key == "charge_mode_not_supported"
    assert api.charge_modes == []


async def test_set_charge_mode_allows_known_mode_when_none_listed(
    raw_vehicle: dict[str, Any],
) -> None:
    """A vehicle that reports no mode list still accepts known modes."""
    del raw_vehicle["vehicle"]["charging"]["settings"]["availableChargeModes"]
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    await coordinator.async_set_charge_mode(ChargeMode.PREFERRED_CHARGING_TIMES)
    assert api.charge_modes == [ChargeMode.PREFERRED_CHARGING_TIMES]


async def test_set_charge_mode_checks_quota(raw_vehicle: dict[str, Any]) -> None:
    """A mode change is refused when quota cannot cover command and poll."""
    api = FakeApi(raw_vehicle)
    api.rate_limit_remaining = 1
    coordinator = make_coordinator(api, raw_vehicle)
    with pytest.raises(HomeAssistantError) as raised:
        await coordinator.async_set_charge_mode(ChargeMode.MANUAL)
    assert raised.value.translation_key == "rate_limit_exceeded"
    assert api.charge_modes == []

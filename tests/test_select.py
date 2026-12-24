"""Tests for the charge-mode select entity."""

from typing import Any
from unittest.mock import Mock

from skoda_public_api.models.enums import ChargeMode

from custom_components.skoda_charging_profiles.select import (
    ChargeModeSelect,
    async_setup_entry,
)

from .conftest import VIN
from .test_coordinator import FakeApi, make_coordinator, make_state


def test_options_are_limited_to_available_modes(raw_vehicle: dict[str, Any]) -> None:
    """Only modes the vehicle reports are offered."""
    coordinator = make_coordinator(FakeApi(raw_vehicle), raw_vehicle)
    select = ChargeModeSelect(coordinator)
    assert select.options == ["manual", "timer"]
    assert select.unique_id == f"{VIN}_charge_mode"


def test_options_fall_back_to_all_known_modes(raw_vehicle: dict[str, Any]) -> None:
    """A vehicle without a mode list offers every known mode."""
    del raw_vehicle["vehicle"]["charging"]["settings"]["availableChargeModes"]
    coordinator = make_coordinator(FakeApi(raw_vehicle), raw_vehicle)
    select = ChargeModeSelect(coordinator)
    assert select.options == [
        "manual",
        "timer",
        "timer_with_climatisation",
        "preferred_charging_times",
        "only_own_current",
        "immediate_discharging",
        "home_storage_charging",
    ]


def test_current_option_reflects_preferred_charge_mode(
    raw_vehicle: dict[str, Any],
) -> None:
    """The select shows the mode reported by the vehicle."""
    coordinator = make_coordinator(FakeApi(raw_vehicle), raw_vehicle)
    select = ChargeModeSelect(coordinator)
    assert select.current_option == "timer"


def test_current_option_is_none_for_unknown_mode(
    raw_vehicle: dict[str, Any],
) -> None:
    """An unknown mode maps to no option instead of a raw API value."""
    raw_vehicle["vehicle"]["charging"]["settings"]["preferredChargeMode"] = "UNKNOWN"
    coordinator = make_coordinator(FakeApi(raw_vehicle), raw_vehicle)
    select = ChargeModeSelect(coordinator)
    assert select.current_option is None


async def test_select_option_sends_charge_mode(raw_vehicle: dict[str, Any]) -> None:
    """Selecting an option sends the matching mode and updates the cache."""
    api = FakeApi(raw_vehicle)
    coordinator = make_coordinator(api, raw_vehicle)
    select = ChargeModeSelect(coordinator)
    await select.async_select_option("manual")
    assert api.charge_modes == [ChargeMode.MANUAL]
    assert select.current_option == "manual"


async def test_setup_adds_select_when_supported(raw_vehicle: dict[str, Any]) -> None:
    """The select is created when the vehicle supports setChargeMode."""
    coordinator = make_coordinator(FakeApi(raw_vehicle), raw_vehicle)
    entry = Mock()
    entry.runtime_data.coordinator = coordinator
    added: list[ChargeModeSelect] = []
    await async_setup_entry(Mock(), entry, added.extend)
    assert len(added) == 1


async def test_setup_skips_vehicle_without_set_charge_mode(
    raw_vehicle: dict[str, Any],
) -> None:
    """No select is created when the vehicle lacks the operation."""
    raw_vehicle["vehicle"]["operations"] = []
    coordinator = make_coordinator(FakeApi(raw_vehicle), raw_vehicle)
    entry = Mock()
    entry.runtime_data.coordinator = coordinator
    added: list[ChargeModeSelect] = []
    await async_setup_entry(Mock(), entry, added.extend)
    assert added == []


def test_options_update_dynamically_when_available_modes_change(
    raw_vehicle: dict[str, Any],
) -> None:
    """Options reflect the latest availableChargeModes after a coordinator update."""
    coordinator = make_coordinator(FakeApi(raw_vehicle), raw_vehicle)
    select = ChargeModeSelect(coordinator)
    assert select.options == ["manual", "timer"]

    raw_vehicle["vehicle"]["charging"]["settings"]["availableChargeModes"] = [
        "MANUAL",
        "TIMER",
        "PREFERRED_CHARGING_TIMES",
    ]
    coordinator.data = make_state(raw_vehicle)
    assert select.options == ["manual", "timer", "preferred_charging_times"]

    raw_vehicle["vehicle"]["charging"]["settings"]["availableChargeModes"] = ["MANUAL"]
    coordinator.data = make_state(raw_vehicle)
    assert select.options == ["manual"]

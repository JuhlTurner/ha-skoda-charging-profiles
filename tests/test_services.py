"""Tests for action schemas and handlers."""

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError

from custom_components.skoda_charging_profiles import services


def test_update_schema_accepts_nested_changes() -> None:
    """The action schema accepts preferred times and departure timers."""
    data = services.UPDATE_CHARGING_PROFILE_SCHEMA(
        {
            "config_entry_id": "entry",
            "profile_id": 1,
            "target_state_of_charge": 90,
            "preferred_charging_times": [
                {"number": 1, "start": "22:00", "end": "06:00"}
            ],
            "timers": [{"id": 21, "days": ["MONDAY", "FRIDAY"]}],
        }
    )
    assert data["profile_id"] == 1
    assert data["preferred_charging_times"][0]["start"] == "22:00"


@pytest.mark.parametrize(
    "change",
    [
        {"target_state_of_charge": 101},
        {"target_state_of_charge": 85},
        {"preferred_charging_times": [{"number": 1, "start": "25:00"}]},
        {"timers": [{"number": 1, "days": ["NOT_A_DAY"]}]},
        {"timers": [{"number": 1, "days": ["MONDAY"], "one_off_day": "FRIDAY"}]},
    ],
)
def test_update_schema_rejects_invalid_changes(change: dict[str, Any]) -> None:
    """Invalid ranges, times, weekdays, and schedule combinations fail validation."""
    with pytest.raises(vol.Invalid):
        services.UPDATE_CHARGING_PROFILE_SCHEMA(
            {"config_entry_id": "entry", "profile_id": 1, **change}
        )


async def test_update_handler_requires_a_change() -> None:
    """An action with only a target profile does not call the API."""
    call = SimpleNamespace(data={"config_entry_id": "entry", "profile_id": 1})
    with pytest.raises(ServiceValidationError):
        await services._async_update_charging_profile(call)


async def test_update_handler_filters_target_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only actual profile changes reach the coordinator."""
    coordinator = SimpleNamespace(async_update_profile=AsyncMock())
    runtime = SimpleNamespace(coordinator=coordinator)
    monkeypatch.setattr(services, "_runtime_data", lambda call: runtime)
    call = SimpleNamespace(
        data={
            "config_entry_id": "entry",
            "profile_id": 3,
            "target_state_of_charge": 80,
        }
    )
    await services._async_update_charging_profile(call)
    coordinator.async_update_profile.assert_awaited_once_with(
        3, {"target_state_of_charge": 80}
    )


@pytest.mark.parametrize("wake", [False, True])
async def test_refresh_handler_selects_requested_behavior(
    monkeypatch: pytest.MonkeyPatch, wake: bool
) -> None:
    """The refresh action selects immediate polling or wake-and-refresh."""
    coordinator = SimpleNamespace(
        async_refresh_data=AsyncMock(),
        async_wake_and_refresh=AsyncMock(),
    )
    runtime = SimpleNamespace(coordinator=coordinator)
    monkeypatch.setattr(services, "_runtime_data", lambda call: runtime)
    call = SimpleNamespace(data={"wake": wake})
    await services._async_refresh_data(call)
    assert coordinator.async_wake_and_refresh.await_count == int(wake)
    assert coordinator.async_refresh_data.await_count == int(not wake)

"""Tests for raw charging-profile transformations."""

from copy import deepcopy
from typing import Any

import pytest

from custom_components.skoda_charging_profiles.models import ChargingProfile
from custom_components.skoda_charging_profiles.profiles import (
    apply_profile_changes,
    extract_charging_profiles,
    find_profile,
)


def test_apply_changes_preserves_complete_profile(
    raw_profile: dict[str, Any],
) -> None:
    """Only requested values change, including during model serialization."""
    original = deepcopy(raw_profile)
    updated = apply_profile_changes(
        raw_profile,
        {
            "target_state_of_charge": 90,
            "minimum_state_of_charge": 20,
            "minimum_state_of_charge_enabled": False,
            "maximum_charging_current": "REDUCED",
            "auto_unlock_plug_when_charged": True,
        },
    )

    assert raw_profile == original
    assert updated["settings"]["targetStateOfChargeInPercent"] == 90
    assert updated["settings"]["maxChargingCurrent"] == "REDUCED"
    assert updated["settings"]["autoUnlockPlugWhenCharged"] == "PERMANENT"
    assert updated["settings"]["minBatteryStateOfCharge"] == {
        "enabled": False,
        "minimumBatteryStateOfChargeInPercent": 20,
        "futureMinimumField": "keep",
    }
    assert updated["futureProfileField"] == {"keep": True}
    assert updated["settings"]["futureSetting"] == {"nested": True}

    serialized = ChargingProfile.model_validate(updated).model_dump(
        mode="json", by_alias=True, exclude_none=True
    )
    assert serialized == updated


def test_apply_preferred_charging_time_by_number(
    raw_profile: dict[str, Any],
) -> None:
    """Preferred charging times can be changed by their one-based position."""
    updated = apply_profile_changes(
        raw_profile,
        {
            "preferred_charging_times": [
                {"number": 1, "enabled": False, "start": "23:30", "end": "05:45"}
            ]
        },
    )
    slot = updated["preferredChargingTimes"][0]
    assert slot["enabled"] is False
    assert slot["startTime"] == "23:30"
    assert slot["endTime"] == "05:45"
    assert slot["futureSlotField"] == "keep"


def test_apply_timer_schedule_changes(raw_profile: dict[str, Any]) -> None:
    """Timer changes switch between recurring and one-off schedules."""
    recurring = apply_profile_changes(
        raw_profile,
        {"timers": [{"id": 21, "days": ["TUESDAY", "FRIDAY"], "time": "08:15"}]},
    )
    timer = recurring["timers"][0]
    assert timer["type"] == "RECURRING"
    assert timer["recurringOn"] == ["TUESDAY", "FRIDAY"]
    assert timer["time"] == "08:15"
    assert timer["futureTimerField"] == "keep"

    one_off = apply_profile_changes(
        recurring, {"timers": [{"number": 1, "one_off_day": "SUNDAY"}]}
    )
    timer = one_off["timers"][0]
    assert timer["type"] == "ONE_OFF"
    assert timer["oneOffDay"] == "SUNDAY"
    assert "recurringOn" not in timer


def test_profile_lookup(raw_vehicle: dict[str, Any]) -> None:
    """Raw profile extraction and lookup use the API's numeric IDs."""
    profiles = extract_charging_profiles(raw_vehicle)
    assert profiles is not None
    assert find_profile(profiles, 1)["name"] == "Home"
    assert find_profile(profiles, 99) is None


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"unknown": True},
        {"preferred_charging_times": [{"number": 2, "enabled": True}]},
        {"timers": [{"id": 99, "enabled": True}]},
    ],
)
def test_invalid_changes_are_rejected(
    raw_profile: dict[str, Any], changes: dict[str, Any]
) -> None:
    """Invalid or empty changes never return a partial profile."""
    with pytest.raises(ValueError):
        apply_profile_changes(raw_profile, changes)

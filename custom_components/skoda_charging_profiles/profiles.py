"""Helpers for reading and changing raw charging profiles."""

from copy import deepcopy
from typing import Any

PROFILE_CHANGE_KEYS = frozenset(
    {
        "target_state_of_charge",
        "minimum_state_of_charge",
        "minimum_state_of_charge_enabled",
        "maximum_charging_current",
        "auto_unlock_plug_when_charged",
        "preferred_charging_times",
        "timers",
    }
)


def extract_charging_profiles(raw_vehicle: dict[str, Any]) -> dict[str, Any] | None:
    """Extract the chargingProfiles object from a raw vehicle response."""
    vehicle = raw_vehicle.get("vehicle")
    if not isinstance(vehicle, dict):
        return None
    profiles = vehicle.get("chargingProfiles")
    return profiles if isinstance(profiles, dict) else None


def find_profile(profiles: dict[str, Any], profile_id: int) -> dict[str, Any] | None:
    """Find a raw charging profile by ID."""
    items = profiles.get("profiles")
    if not isinstance(items, list):
        return None
    return next(
        (
            item
            for item in items
            if isinstance(item, dict) and item.get("id") == profile_id
        ),
        None,
    )


def _find_slot(items: Any, change: dict[str, Any], label: str) -> dict[str, Any]:
    if not isinstance(items, list):
        raise ValueError(f"The charging profile has no {label}")
    if "id" in change:
        slot = next(
            (
                item
                for item in items
                if isinstance(item, dict) and item.get("id") == change["id"]
            ),
            None,
        )
        if slot is None:
            raise ValueError(
                f"The charging profile has no {label} with ID {change['id']}"
            )
        return slot
    number = change["number"]
    if number < 1 or number > len(items):
        raise ValueError(f"The charging profile has no {label} number {number}")
    slot = items[number - 1]
    if not isinstance(slot, dict):
        raise ValueError(f"The charging profile has an invalid {label} number {number}")
    return slot


def _apply_preferred_charging_times(
    profile: dict[str, Any], changes: list[dict[str, Any]]
) -> None:
    for change in changes:
        slot = _find_slot(
            profile.get("preferredChargingTimes"), change, "preferred charging time"
        )
        for source, target in (
            ("enabled", "enabled"),
            ("start", "startTime"),
            ("end", "endTime"),
        ):
            if source in change:
                slot[target] = change[source]


def _apply_timers(profile: dict[str, Any], changes: list[dict[str, Any]]) -> None:
    for change in changes:
        timer = _find_slot(profile.get("timers"), change, "timer")
        if "enabled" in change:
            timer["enabled"] = change["enabled"]
        if "time" in change:
            timer["time"] = change["time"]
        if "days" in change:
            timer["type"] = "RECURRING"
            timer["recurringOn"] = change["days"]
            timer.pop("oneOffDay", None)
        if "one_off_day" in change:
            timer["type"] = "ONE_OFF"
            timer["oneOffDay"] = change["one_off_day"]
            timer.pop("recurringOn", None)


def apply_profile_changes(
    profile: dict[str, Any], changes: dict[str, Any]
) -> dict[str, Any]:
    """Return a complete profile with only the requested fields changed."""
    if not changes:
        raise ValueError("Name at least one charging-profile setting to change")
    unknown = set(changes) - PROFILE_CHANGE_KEYS
    if unknown:
        raise ValueError(f"Unknown charging-profile settings: {sorted(unknown)}")

    updated = deepcopy(profile)
    settings = updated.setdefault("settings", {})
    if not isinstance(settings, dict):
        raise ValueError("The charging profile has invalid settings")

    if "target_state_of_charge" in changes:
        settings["targetStateOfChargeInPercent"] = changes["target_state_of_charge"]
    if "maximum_charging_current" in changes:
        settings["maxChargingCurrent"] = changes["maximum_charging_current"]
    if "auto_unlock_plug_when_charged" in changes:
        settings["autoUnlockPlugWhenCharged"] = (
            "PERMANENT" if changes["auto_unlock_plug_when_charged"] else "OFF"
        )

    minimum_changes = {
        key: changes[key]
        for key in (
            "minimum_state_of_charge",
            "minimum_state_of_charge_enabled",
        )
        if key in changes
    }
    if minimum_changes:
        minimum = settings.setdefault("minBatteryStateOfCharge", {})
        if not isinstance(minimum, dict):
            raise ValueError("The charging profile has invalid minimum-charge settings")
        if "minimum_state_of_charge" in minimum_changes:
            minimum["minimumBatteryStateOfChargeInPercent"] = minimum_changes[
                "minimum_state_of_charge"
            ]
        if "minimum_state_of_charge_enabled" in minimum_changes:
            minimum["enabled"] = minimum_changes["minimum_state_of_charge_enabled"]

    if "preferred_charging_times" in changes:
        _apply_preferred_charging_times(updated, changes["preferred_charging_times"])
    if "timers" in changes:
        _apply_timers(updated, changes["timers"])
    return updated

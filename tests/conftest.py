"""Shared fixtures for the Škoda Charging Profiles tests."""

from copy import deepcopy
from typing import Any

import pytest
from skoda_public_api.models.vehicle import VehicleResponse

VIN = "TMBJX7NY4PM054321"


@pytest.fixture
def raw_profile() -> dict[str, Any]:
    """Return a complete profile with unknown fields at every level."""
    return {
        "id": 1,
        "name": "Home",
        "settings": {
            "maxChargingCurrent": "MAXIMUM",
            "minBatteryStateOfCharge": {
                "enabled": True,
                "minimumBatteryStateOfChargeInPercent": 10,
                "futureMinimumField": "keep",
            },
            "targetStateOfChargeInPercent": 80,
            "autoUnlockPlugWhenCharged": "OFF",
            "futureSetting": {"nested": True},
        },
        "preferredChargingTimes": [
            {
                "id": 11,
                "enabled": True,
                "startTime": "22:00",
                "endTime": "06:00",
                "futureSlotField": "keep",
            }
        ],
        "timers": [
            {
                "id": 21,
                "enabled": False,
                "time": "07:00",
                "type": "RECURRING",
                "recurringOn": ["MONDAY"],
                "futureTimerField": "keep",
            }
        ],
        "futureProfileField": {"keep": True},
    }


@pytest.fixture
def raw_vehicle(raw_profile: dict[str, Any]) -> dict[str, Any]:
    """Return a raw vehicle response containing charging data and profiles."""
    return {
        "vehicle": {
            "vin": VIN,
            "name": "Test Enyaq",
            "charging": {
                "isVehicleInSavedLocation": True,
                "status": {"state": "READY_FOR_CHARGING"},
                "settings": {
                    "preferredChargeMode": "TIMER",
                    "availableChargeModes": ["MANUAL", "TIMER"],
                },
            },
            "chargingProfiles": {
                "profiles": [raw_profile],
                "currentVehiclePositionProfile": {
                    "id": 1,
                    "name": "Home",
                    "targetStateOfChargeInPercent": 80,
                },
                "carCapturedTimestamp": "2026-12-23T09:00:00Z",
            },
            "operations": [
                {"name": "setChargeMode"},
                {"name": "updateChargingProfile"},
            ],
        },
        "errors": [],
    }


@pytest.fixture
def vehicle_response(raw_vehicle: dict[str, Any]) -> VehicleResponse:
    """Return the parsed vehicle response."""
    return VehicleResponse.model_validate(deepcopy(raw_vehicle))

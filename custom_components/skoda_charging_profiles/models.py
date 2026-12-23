"""Models used by the Škoda Charging Profiles integration."""

from pydantic import ConfigDict, Field
from skoda_public_api.models.charging_profiles import (
    ChargingProfile as SkodaChargingProfile,
)
from skoda_public_api.models.charging_profiles import (
    ChargingProfileSettings as SkodaChargingProfileSettings,
)
from skoda_public_api.models.charging_profiles import (
    ChargingTime as SkodaChargingTime,
)
from skoda_public_api.models.charging_profiles import (
    MinBatteryStateOfCharge as SkodaMinBatteryStateOfCharge,
)
from skoda_public_api.models.charging_profiles import Timer as SkodaTimer


class MinBatteryStateOfCharge(SkodaMinBatteryStateOfCharge):
    """Minimum-charge settings that retain unknown fields."""

    model_config = ConfigDict(extra="allow")


class ChargingProfileSettings(SkodaChargingProfileSettings):
    """Profile settings that retain unknown fields."""

    model_config = ConfigDict(extra="allow")

    min_battery_state_of_charge: MinBatteryStateOfCharge | None = None


class ChargingTime(SkodaChargingTime):
    """A preferred charging time that retains unknown fields."""

    model_config = ConfigDict(extra="allow")


class Timer(SkodaTimer):
    """A departure timer that retains unknown fields."""

    model_config = ConfigDict(extra="allow")


class ChargingProfile(SkodaChargingProfile):
    """A complete charging profile that retains unknown fields at every level."""

    model_config = ConfigDict(extra="allow")

    settings: ChargingProfileSettings
    preferred_charging_times: list[ChargingTime]
    timers: list[Timer] = Field(default_factory=list)

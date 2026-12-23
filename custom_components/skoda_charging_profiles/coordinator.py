"""Data coordinator for the Škoda Charging Profiles integration."""

from __future__ import annotations

import asyncio
import logging
import time
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, override

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from skoda_public_api.api_layer.exceptions import (
    OpenApiAuthenticationError,
    OpenApiError,
    OpenApiTimeoutError,
)
from skoda_public_api.models.enums import ChargeMode, VehicleOperationName
from skoda_public_api.models.vehicle import VehicleResponse

from .api import SkodaChargingProfilesApi, SkodaVehicleData
from .const import (
    CHARGE_MODE_REFRESH_DELAY,
    DOMAIN,
    MIN_COMMAND_REQUESTS_REMAINING,
    PROFILE_REFRESH_DELAY,
    UPDATE_INTERVAL,
    WAKE_DATA_MAX_AGE,
    WAKE_REFRESH_DELAY,
)
from .profiles import (
    apply_profile_changes,
    extract_charging_profiles,
    find_profile,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class SkodaChargingProfilesState:
    """Vehicle data used by the extended entities."""

    vin: str
    vehicle_response: VehicleResponse
    charging_profiles: dict[str, Any] | None
    rate_limit_remaining: int | None
    rate_limit_reset: int | None
    api_key_expires_at: str | None


@dataclass
class SkodaChargingProfilesData:
    """Runtime data stored on the config entry."""

    api: SkodaChargingProfilesApi
    coordinator: SkodaChargingProfilesUpdateCoordinator
    vin: str


type SkodaChargingProfilesConfigEntry = ConfigEntry[SkodaChargingProfilesData]


def _command_error(err: OpenApiError) -> HomeAssistantError:
    if isinstance(err, OpenApiTimeoutError) or err.status_code == 504:
        key = "vehicle_not_responding"
    elif isinstance(err, OpenApiAuthenticationError):
        key = "invalid_auth"
    elif err.status_code == 422:
        key = "command_not_supported"
    elif err.status_code == 429:
        key = "rate_limit_exceeded"
    else:
        key = "command_failed"
    return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)


class SkodaChargingProfilesUpdateCoordinator(DataUpdateCoordinator[SkodaChargingProfilesState]):
    """Fetch vehicle data and run profile and refresh commands."""

    config_entry: SkodaChargingProfilesConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SkodaChargingProfilesConfigEntry,
        api: SkodaChargingProfilesApi,
        vin: str,
    ) -> None:
        """Initialize the coordinator."""
        self.api = api
        self.vin = vin
        self._last_successful_update: float | None = None
        self._cancel_refresh: CALLBACK_TYPE | None = None
        self._wake_lock = asyncio.Lock()
        self._profile_lock = asyncio.Lock()
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{vin}",
            update_interval=UPDATE_INTERVAL,
        )

    def _state_from_vehicle(self, data: SkodaVehicleData) -> SkodaChargingProfilesState:
        return SkodaChargingProfilesState(
            vin=self.vin,
            vehicle_response=data.response,
            charging_profiles=extract_charging_profiles(data.raw),
            rate_limit_remaining=self.api.rate_limit_remaining,
            rate_limit_reset=self.api.rate_limit_reset,
            api_key_expires_at=self.api.api_key_expires_at,
        )

    @override
    async def _async_update_data(self) -> SkodaChargingProfilesState:
        """Fetch the latest vehicle state from the API."""
        try:
            data = await self.api.async_get_vehicle(self.vin)
        except OpenApiAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="invalid_auth",
            ) from err
        except OpenApiError as err:
            raise UpdateFailed(
                f"Error communicating with the Škoda API for VIN {self.vin}: {err}"
            ) from err
        self._last_successful_update = time.monotonic()
        return self._state_from_vehicle(data)

    async def async_refresh_data(self) -> None:
        """Poll the vehicle immediately."""
        await self.async_request_refresh()
        if not self.last_update_success:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="refresh_failed",
            )

    def _set_cached_profiles(self, profiles: dict[str, Any]) -> None:
        if not self.data:
            return
        self.data = replace(
            self.data,
            charging_profiles=deepcopy(profiles),
            rate_limit_remaining=self.api.rate_limit_remaining,
            rate_limit_reset=self.api.rate_limit_reset,
            api_key_expires_at=self.api.api_key_expires_at,
        )
        self.async_update_listeners()

    async def async_read_charging_profiles(self) -> dict[str, Any]:
        """Read fresh charging profiles and update the cached sensor data."""
        try:
            data = await self.api.async_get_vehicle(
                self.vin, include=["chargingProfiles"]
            )
        except OpenApiError as err:
            raise _command_error(err) from err
        profiles = extract_charging_profiles(data.raw)
        if profiles is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="profiles_unavailable",
            )
        self._set_cached_profiles(profiles)
        return deepcopy(profiles)

    def _ensure_command_quota(self) -> None:
        remaining = self.api.rate_limit_remaining
        if remaining is not None and remaining < MIN_COMMAND_REQUESTS_REMAINING:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="rate_limit_exceeded",
            )

    async def async_update_profile(
        self, profile_id: int, changes: dict[str, Any]
    ) -> None:
        """Fetch, modify, and replace one complete charging profile."""
        async with self._profile_lock:
            try:
                data = await self.api.async_get_vehicle(
                    self.vin, include=["chargingProfiles"]
                )
            except OpenApiError as err:
                raise _command_error(err) from err

            profiles = extract_charging_profiles(data.raw)
            profile = find_profile(profiles or {}, profile_id)
            if profiles is None or profile is None:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="profile_not_found",
                    translation_placeholders={"profile_id": str(profile_id)},
                )

            try:
                updated = apply_profile_changes(profile, changes)
            except ValueError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_profile_update",
                    translation_placeholders={"error": str(err)},
                ) from err

            self._ensure_command_quota()
            try:
                await self.api.async_update_charging_profile(self.vin, updated)
            except OpenApiError as err:
                raise _command_error(err) from err
            except ValueError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_profile_update",
                    translation_placeholders={
                        "error": "The API client rejected the complete profile."
                    },
                ) from err

            updated_profiles = deepcopy(profiles)
            items = updated_profiles.get("profiles", [])
            updated_profiles["profiles"] = [
                updated
                if isinstance(item, dict) and item.get("id") == profile_id
                else item
                for item in items
            ]
            self._set_cached_profiles(updated_profiles)
            self._schedule_follow_up_refresh(PROFILE_REFRESH_DELAY)

    def supports_set_charge_mode(self) -> bool:
        """Return whether the vehicle explicitly supports setting its charge mode."""
        if not self.data:
            return False
        operations = self.data.vehicle_response.supported_operations()
        return (
            operations is not None
            and VehicleOperationName.SET_CHARGE_MODE in operations
        )

    def supports_wake(self) -> bool:
        """Return whether the wake-up workaround can be used."""
        return self.supports_set_charge_mode()

    def _set_cached_charge_mode(self, mode: ChargeMode) -> None:
        """Update the cached charge mode so entities reflect the command."""
        if not self.data:
            return
        response = deepcopy(self.data.vehicle_response)
        charging = response.vehicle.charging
        if charging is None or charging.settings is None:
            return
        charging.settings.preferred_charge_mode = mode
        self.data = replace(
            self.data,
            vehicle_response=response,
            rate_limit_remaining=self.api.rate_limit_remaining,
            rate_limit_reset=self.api.rate_limit_reset,
            api_key_expires_at=self.api.api_key_expires_at,
        )
        self.async_update_listeners()

    async def async_set_charge_mode(self, mode: ChargeMode) -> None:
        """Set the vehicle charge mode and schedule a confirmation poll."""
        if not self.data:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="refresh_failed",
            )
        charging = self.data.vehicle_response.vehicle.charging
        settings = charging.settings if charging else None
        available = settings.available_charge_modes if settings else None
        if mode is ChargeMode.UNKNOWN or (
            available is not None and mode not in available
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="charge_mode_not_supported",
            )
        self._ensure_command_quota()
        try:
            await self.api.async_set_charge_mode(self.vin, mode)
        except OpenApiError as err:
            raise _command_error(err) from err
        self._set_cached_charge_mode(mode)
        self._schedule_follow_up_refresh(CHARGE_MODE_REFRESH_DELAY)

    async def async_wake_and_refresh(self) -> None:
        """Re-send the current charge mode and poll after the vehicle wakes."""
        async with self._wake_lock:
            if (
                not self.data
                or self._last_successful_update is None
                or time.monotonic() - self._last_successful_update > WAKE_DATA_MAX_AGE
            ):
                await self.async_refresh_data()

            if not self.data:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="refresh_failed",
                )
            if not self.supports_wake():
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="wake_not_supported",
                )

            charging = self.data.vehicle_response.vehicle.charging
            settings = charging.settings if charging else None
            mode = settings.preferred_charge_mode if settings else None
            if mode is None or mode is ChargeMode.UNKNOWN:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="wake_mode_unavailable",
                )

            self._ensure_command_quota()
            try:
                await self.api.async_set_charge_mode(self.vin, mode)
            except OpenApiError as err:
                raise _command_error(err) from err
            self._schedule_follow_up_refresh(WAKE_REFRESH_DELAY)

    @callback
    def _schedule_follow_up_refresh(self, delay: int) -> None:
        self.async_cancel_scheduled_refresh()
        self._cancel_refresh = async_call_later(
            self.hass,
            delay,
            self._async_delayed_refresh,
        )

    @callback
    def async_cancel_scheduled_refresh(self) -> None:
        """Cancel a pending post-command refresh."""
        if self._cancel_refresh is not None:
            self._cancel_refresh()
            self._cancel_refresh = None

    async def _async_delayed_refresh(self, _now: datetime) -> None:
        self._cancel_refresh = None
        await self.async_request_refresh()

    @override
    async def async_shutdown(self) -> None:
        """Cancel pending work before shutting down the coordinator."""
        self.async_cancel_scheduled_refresh()
        await super().async_shutdown()

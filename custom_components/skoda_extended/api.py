"""API wrapper that retains raw charging-profile fields."""

from dataclasses import dataclass
from typing import Any

from aiohttp import ClientSession
from skoda_public_api.api_layer.exceptions import OpenApiResponseValidationError
from skoda_public_api.api_layer.open_api_client import OpenAPIClient
from skoda_public_api.models.enums import ChargeMode
from skoda_public_api.models.vehicle import VehicleResponse

from .models import ChargingProfile


@dataclass(frozen=True)
class SkodaVehicleData:
    """Parsed and raw data returned by the vehicle endpoint."""

    response: VehicleResponse
    raw: dict[str, Any]


class SkodaExtendedApi:
    """Small wrapper around the official public-API client."""

    def __init__(self, api_key: str, session: ClientSession) -> None:
        self._client = OpenAPIClient(api_key=api_key, session=session)

    @property
    def rate_limit_remaining(self) -> int | None:
        """Return the remaining request quota reported by the API."""
        return self._client.rate_limit_remaining

    @property
    def rate_limit_reset(self) -> int | None:
        """Return the quota reset reported by the API."""
        return self._client.rate_limit_reset

    @property
    def api_key_expires_at(self) -> str | None:
        """Return the API-key expiry reported by the API."""
        return self._client.api_key_expires_at

    async def async_get_vehicle(
        self, vin: str, include: list[str] | None = None
    ) -> SkodaVehicleData:
        """Get parsed and raw vehicle data while retaining response headers."""
        result = await self._client.rest_api.get_vehicle(vin, include=include)
        self._client.last_headers = result.headers
        if not isinstance(result.raw_json, dict):
            raise OpenApiResponseValidationError(
                "The vehicle response is not an object"
            )
        return SkodaVehicleData(response=result.result, raw=result.raw_json)

    async def async_set_charge_mode(self, vin: str, mode: ChargeMode) -> None:
        """Set the vehicle charge mode."""
        await self._client.set_charge_mode(vin, mode)

    async def async_update_charging_profile(
        self, vin: str, profile: dict[str, Any]
    ) -> None:
        """Replace a complete charging profile without dropping unknown fields."""
        parsed = ChargingProfile.model_validate(profile)
        await self._client.update_charging_profile(vin, parsed)

"""Config flow for the Škoda Charging Profiles integration."""

import logging
from collections.abc import Mapping
from typing import Any, override

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from skoda_public_api.api_layer.exceptions import (
    OpenApiAuthenticationError,
    OpenApiError,
    OpenApiForbiddenError,
    OpenApiRateLimitError,
    OpenApiServerError,
    OpenApiTimeoutError,
    OpenApiVehicleNotFoundError,
)
from skoda_public_api.models.vehicle import VehicleResponse

from .api import SkodaChargingProfilesApi
from .const import CONF_VIN, DOMAIN, MYSKODA_URL

_LOGGER = logging.getLogger(__name__)

API_KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

STEP_VEHICLE_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_VIN): str,
        probatio.Required(CONF_API_KEY): API_KEY_SELECTOR,
    }
)

STEP_REAUTH_DATA_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_API_KEY): API_KEY_SELECTOR}
)


class SkodaChargingProfilesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle setup and reauthentication for one vehicle."""

    VERSION = 1

    async def _test_credentials(self, vin: str, api_key: str) -> VehicleResponse:
        """Validate the VIN and API key with a vehicle request."""
        session = async_get_clientsession(self.hass)
        client = SkodaChargingProfilesApi(api_key=api_key, session=session)
        data = await client.async_get_vehicle(vin)
        return data.response

    async def _async_validate(
        self, vin: str, api_key: str
    ) -> tuple[VehicleResponse | None, str | None]:
        """Return a vehicle response or a translation key for the error."""
        try:
            return await self._test_credentials(vin, api_key), None
        except OpenApiTimeoutError:
            return None, "timeout_connect"
        except OpenApiAuthenticationError:
            return None, "invalid_auth"
        except OpenApiForbiddenError:
            return None, "access_forbidden"
        except OpenApiVehicleNotFoundError:
            return None, "vehicle_not_found"
        except OpenApiRateLimitError:
            return None, "rate_limit_exceeded"
        except OpenApiServerError:
            return None, "cannot_connect"
        except OpenApiError:
            return None, "api_error"
        except Exception:
            _LOGGER.exception("Unexpected error during vehicle verification")
            return None, "unknown"

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial VIN and API-key step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            vin = user_input[CONF_VIN].strip().upper()
            api_key = user_input[CONF_API_KEY].strip()
            if len(vin) != 17:
                errors[CONF_VIN] = "invalid_vin_length"
            else:
                await self.async_set_unique_id(vin)
                self._abort_if_unique_id_configured()
                vehicle_response, error = await self._async_validate(vin, api_key)
                if error:
                    errors["base"] = error
                else:
                    title = f"Škoda {vin}"
                    if vehicle_response and vehicle_response.vehicle.name:
                        title = f"Škoda {vehicle_response.vehicle.name}"
                    return self.async_create_entry(
                        title=title,
                        data={CONF_VIN: vin, CONF_API_KEY: api_key},
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_VEHICLE_DATA_SCHEMA,
            errors=errors,
            description_placeholders={"portal_url": MYSKODA_URL},
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication when the stored API key stops working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Prompt for and validate a replacement API key."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            _, error = await self._async_validate(reauth_entry.data[CONF_VIN], api_key)
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates={CONF_API_KEY: api_key},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "name": reauth_entry.title,
                "portal_url": MYSKODA_URL,
            },
        )

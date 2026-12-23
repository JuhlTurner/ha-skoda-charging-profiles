"""Tests for config-flow validation."""

from unittest.mock import AsyncMock, Mock

from skoda_public_api.api_layer.exceptions import OpenApiAuthenticationError

from custom_components.skoda_charging_profiles.config_flow import SkodaChargingProfilesConfigFlow


async def test_user_rejects_invalid_vin_length() -> None:
    """The initial form reports a field error without calling the API."""
    flow = object.__new__(SkodaChargingProfilesConfigFlow)
    flow.async_show_form = Mock(side_effect=lambda **kwargs: kwargs)
    flow._test_credentials = AsyncMock()

    result = await flow.async_step_user({"vin": "short", "api_key": "test-key"})

    assert result["errors"] == {"vin": "invalid_vin_length"}
    flow._test_credentials.assert_not_awaited()


async def test_authentication_error_has_translation_key() -> None:
    """An rejected API key maps to the reauthentication error message."""
    flow = object.__new__(SkodaChargingProfilesConfigFlow)
    flow._test_credentials = AsyncMock(side_effect=OpenApiAuthenticationError())
    response, error = await flow._async_validate("TMBJX7NY4PM054321", "bad-key")
    assert response is None
    assert error == "invalid_auth"

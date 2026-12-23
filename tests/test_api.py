"""Tests for the raw-field-preserving API wrapper."""

from typing import Any
from unittest.mock import Mock

import pytest
from skoda_public_api.models.enums import ChargeMode

from custom_components.skoda_charging_profiles.api import SkodaChargingProfilesApi


class FakeRestApi:
    """Capture commands through the transport shared by client 1.4 and 1.6."""

    def __init__(self) -> None:
        self.result: Any = 200
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    async def _make_command_request(
        self, method: str, path: str, json_data: dict[str, Any]
    ) -> Any:
        self.calls.append((method, path, json_data))
        return self.result


class FakeClient:
    """Provide only the client attributes used by the compatibility wrapper."""

    def __init__(self) -> None:
        self.rest_api = FakeRestApi()
        self.last_headers: dict[str, Any] = {}


@pytest.fixture
def api() -> tuple[SkodaChargingProfilesApi, FakeClient]:
    """Return an API wrapper with a capturing client."""
    wrapper = SkodaChargingProfilesApi(api_key="test-key", session=Mock())
    client = FakeClient()
    wrapper._client = client
    return wrapper, client


async def test_update_profile_preserves_nested_unknown_fields(
    api: tuple[SkodaChargingProfilesApi, FakeClient], raw_profile: dict[str, Any]
) -> None:
    """The raw JSON sent to the API retains every field."""
    wrapper, client = api
    await wrapper.async_update_charging_profile("TMBJX7NY4PM054321", raw_profile)

    assert client.rest_api.calls == [
        (
            "PUT",
            "/api/v1/vehicles/TMBJX7NY4PM054321/charging-profiles/1",
            raw_profile,
        )
    ]


async def test_set_charge_mode_uses_raw_payload(
    api: tuple[SkodaChargingProfilesApi, FakeClient],
) -> None:
    """The wake command does not require a newer high-level client method."""
    wrapper, client = api
    await wrapper.async_set_charge_mode("TMBJX7NY4PM054321", ChargeMode.TIMER)
    assert client.rest_api.calls == [
        (
            "PUT",
            "/api/v1/vehicles/TMBJX7NY4PM054321/charging/mode",
            {"chargeMode": "TIMER"},
        )
    ]


async def test_command_headers_are_updated_when_returned(
    api: tuple[SkodaChargingProfilesApi, FakeClient],
) -> None:
    """Client 1.6 response headers update the quota metadata."""
    wrapper, client = api
    client.rest_api.result = (200, {"ratelimit-remaining": "7"})
    await wrapper.async_set_charge_mode("TMBJX7NY4PM054321", ChargeMode.TIMER)
    assert client.last_headers == {"ratelimit-remaining": "7"}


async def test_legacy_status_only_result_preserves_headers(
    api: tuple[SkodaChargingProfilesApi, FakeClient],
) -> None:
    """Client 1.4's status-only result does not erase the last GET headers."""
    wrapper, client = api
    client.last_headers = {"ratelimit-remaining": "8"}
    await wrapper.async_set_charge_mode("TMBJX7NY4PM054321", ChargeMode.TIMER)
    assert client.last_headers == {"ratelimit-remaining": "8"}


async def test_unknown_charge_mode_is_rejected(
    api: tuple[SkodaChargingProfilesApi, FakeClient],
) -> None:
    """An unknown mode never produces a wake command."""
    wrapper, client = api
    with pytest.raises(ValueError):
        await wrapper.async_set_charge_mode("TMBJX7NY4PM054321", ChargeMode.UNKNOWN)
    assert client.rest_api.calls == []

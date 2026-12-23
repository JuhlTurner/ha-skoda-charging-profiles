"""Tests for the raw-field-preserving API wrapper."""

from typing import Any
from unittest.mock import Mock

import pytest
from skoda_public_api.models.enums import ChargeMode

from custom_components.skoda_extended.api import SkodaExtendedApi


class FakeClient:
    """Capture commands sent through the public client interface."""

    def __init__(self) -> None:
        self.updated_profile: Any = None
        self.updated_vin: str | None = None
        self.charge_mode: ChargeMode | None = None

    async def update_charging_profile(self, vin: str, profile: Any) -> None:
        self.updated_vin = vin
        self.updated_profile = profile

    async def set_charge_mode(self, vin: str, mode: ChargeMode) -> None:
        self.updated_vin = vin
        self.charge_mode = mode


@pytest.fixture
def api() -> tuple[SkodaExtendedApi, FakeClient]:
    """Return an API wrapper with a capturing client."""
    wrapper = SkodaExtendedApi(api_key="test-key", session=Mock())
    client = FakeClient()
    wrapper._client = client
    return wrapper, client


async def test_update_profile_preserves_nested_unknown_fields(
    api: tuple[SkodaExtendedApi, FakeClient], raw_profile: dict[str, Any]
) -> None:
    """The object sent to the public client retains every raw field."""
    wrapper, client = api
    await wrapper.async_update_charging_profile("TMBJX7NY4PM054321", raw_profile)

    assert client.updated_vin == "TMBJX7NY4PM054321"
    serialized = client.updated_profile.model_dump(
        mode="json", by_alias=True, exclude_none=True
    )
    assert serialized == raw_profile


async def test_set_charge_mode(api: tuple[SkodaExtendedApi, FakeClient]) -> None:
    """The wake command delegates the current mode to the public client."""
    wrapper, client = api
    await wrapper.async_set_charge_mode("TMBJX7NY4PM054321", ChargeMode.TIMER)
    assert client.charge_mode is ChargeMode.TIMER

"""Validate custom-integration metadata and translations."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "skoda_extended"

TEXT_EXTENSIONS = {".py", ".json", ".yaml", ".yml", ".txt", ".md"}


def test_manifest_and_translation_metadata() -> None:
    """The manifest, service descriptions, and translations are consistent."""
    manifest = json.loads((INTEGRATION / "manifest.json").read_text())
    translation = json.loads((INTEGRATION / "translations" / "en.json").read_text())
    service_yaml = yaml.safe_load((INTEGRATION / "services.yaml").read_text())

    assert manifest["domain"] == "skoda_extended"
    assert manifest["version"] == "0.1.1"
    assert manifest["requirements"] == ["skoda-public-api>=1.4.0,<1.7.0"]
    assert set(service_yaml) == set(translation["services"])
    assert set(service_yaml) == {
        "get_charging_profiles",
        "update_charging_profile",
        "refresh_data",
    }


def test_no_api_key_is_embedded() -> None:
    """Source and metadata files must not contain a MyŠkoda API key."""
    for path in INTEGRATION.rglob("*"):
        if (
            path.is_file()
            and "__pycache__" not in path.parts
            and path.suffix in TEXT_EXTENSIONS
        ):
            assert "msk_" not in path.read_text()

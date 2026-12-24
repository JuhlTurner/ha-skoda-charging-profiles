# Škoda Charging Profiles for Home Assistant

[![hacs][hacs-badge]][hacs]
[![Version][version-badge]][version]
[![License][license-badge]][license]

Škoda Charging Profiles is a companion custom integration for the official Home Assistant **Škoda** integration. It adds the charging-profile and refresh features that the official integration does not provide, without duplicating its sensors and controls. Its entities attach to the same vehicle device when the official integration is configured.

## Features

- **Charging profiles**: Read complete charging profiles, including preferred charging times and departure timers.
- **Safe updates**: Update a profile with a fresh read-modify-write cycle, preserving every unspecified and unknown API field.
- **Profile sensor**: Expose all profiles as attributes of a **Charging profiles** sensor.
- **Wake vehicle**: Manually wake a sleeping vehicle by re-sending its current charge mode, then poll after 90 seconds.
- **Charging mode**: Switch between charge now, departure timer, time interval, and the other modes the vehicle supports. Available options update dynamically as the vehicle's `availableChargeModes` changes (e.g. when a charging plan is activated).
- **Shared device**: Share the official Škoda vehicle device and support API-key reauthentication.

## Requirements

- Home Assistant 2026.12 or newer.
- A Škoda Connect vehicle supported by the official MyŠkoda Public API.
- The 17-character VIN and an API key from **MyŠkoda → Profile → Smart Home**.
- The official **Škoda** integration is recommended. Škoda Charging Profiles can also be configured on its own.

> [!NOTE]
> API keys are issued per vehicle. Polling and commands from both integrations share the vehicle's API quota. Škoda Charging Profiles polls every 15 minutes; the official integration has its own polling schedule.

The integration supports `skoda-public-api` 1.4.0 through 1.6.x, allowing it to share the client version installed by the official integration instead of replacing it.

## Installation

### HACS / Marketplace (recommended)

[![Open your Home Assistant instance and open the repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JuhlTurner&repository=ha-skoda-charging-profiles&category=integration)

Or manually:

1. Add `https://github.com/JuhlTurner/ha-skoda-charging-profiles` as a custom repository of type **Integration** in HACS.
2. Download **Škoda Charging Profiles**.
3. Restart Home Assistant.

### Manual

Copy `custom_components/skoda_charging_profiles` from this repository into the `custom_components` directory of your Home Assistant configuration, then restart Home Assistant.

## Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=skoda_charging_profiles)

Or go to **Settings → Devices & services → Add integration → Škoda Charging Profiles** and enter the vehicle VIN and API key. You can use the same VIN and key as the official integration or a separate key for the same vehicle.

The API key is stored in Home Assistant's config entry. It is never written to this repository or included in logs by this integration.

## Entities

| Entity | Type | Description |
|--------|------|-------------|
| **Charging profiles** | Sensor | The number of saved profiles. Attributes contain the complete raw `profiles` list, current-location profile, vehicle capture timestamp, and API quota metadata. |
| **Wake vehicle and refresh** | Button | Created when the vehicle explicitly lists `setChargeMode`. Re-sends the current mode and schedules a poll 90 seconds later. |
| **Charging mode** | Select | Created when the vehicle explicitly lists `setChargeMode`. Offers the modes reported in `availableChargeModes`, such as charge now (`MANUAL`), departure timer (`TIMER`), and time interval (`PREFERRED_CHARGING_TIMES`). Sends the selected mode and polls again after 30 seconds. Options update dynamically — some modes (e.g. `PREFERRED_CHARGING_TIMES`) only appear in `availableChargeModes` when a charging plan is active in the vehicle. |

## Actions

Replace `<config-entry-id>` with the Škoda Charging Profiles config entry ID. The config-entry selector in **Developer tools → Actions** fills this in for you.

### Read fresh profiles

```yaml
action: skoda_charging_profiles.get_profiles
data:
  config_entry_id: <config-entry-id>
response_variable: charging_profiles
```

The response contains the raw `profiles`, `currentVehiclePositionProfile`, and `carCapturedTimestamp` fields. This action makes a fresh API request and updates the sensor attributes.

### Update a profile

```yaml
action: skoda_charging_profiles.update_profile
data:
  config_entry_id: <config-entry-id>
  profile_id: 1
  target_state_of_charge: 80
  minimum_state_of_charge: 20
  minimum_state_of_charge_enabled: true
  maximum_charging_current: REDUCED
  auto_unlock_plug_when_charged: false
  preferred_charging_times:
    - number: 1
      enabled: true
      start: "22:00"
      end: "06:00"
  timers:
    - number: 1
      enabled: true
      time: "07:00"
      days:
        - MONDAY
        - FRIDAY
```

Only supplied fields are changed. Preferred charging times and timers can be selected by their API `id` or their one-based `number`. A one-off timer uses `one_off_day` instead of `days`. Target charge is 50–100% and minimum charge is 0–100%, both in steps of 10.

The action fetches the latest profile immediately before writing, sends the complete profile, updates the cached sensor data, and polls again after 30 seconds. It normally consumes three API requests. Close the MyŠkoda app while editing and verify the result; a fresh read reduces, but cannot eliminate, conflicts with concurrent app changes.

### Refresh data

```yaml
action: skoda_charging_profiles.refresh
data:
  config_entry_id: <config-entry-id>
  wake: false
```

Set `wake: true` to use the wake-up workaround before the delayed poll.

## Wake-up limitations and battery warning

> [!WARNING]
> Frequent wake-ups can drain the vehicle's **12 V battery**, and the vehicle may temporarily block remote access. Use the workaround only when fresh data is needed.

The public API has no true wake-up operation. The workaround is the one described by [Škoda Mate](https://steffenr.github.io/skoda-mate/how-it-works/wake-up): read the current charge mode if the cached data is over two minutes old, re-send that unchanged mode with `setChargeMode`, and read again after 90 seconds.

- Wake-up is **manual only**; this integration never wakes a vehicle automatically.
- It is available only when the vehicle explicitly supports `setChargeMode` and reports a known current mode.
- The integration refuses the command when the reported remaining quota cannot cover the command and follow-up read.

## Troubleshooting

### "Invalid or expired API key"
Your API key may have expired. Generate a new one in **MyŠkoda → Profile → Smart Home** and use the reauthentication flow.

### "Rate limit exceeded"
The vehicle's API quota is shared between all integrations and the MyŠkoda app. Wait for the quota to reset (usually hourly) before trying again.

### "Vehicle did not respond in time"
The vehicle may be asleep or in an area with poor connectivity. Try using the **Wake vehicle and refresh** button, or move the vehicle to an area with better signal.

### Charging profiles sensor is unavailable
The vehicle may not support charging profiles, or the data could not be retrieved. Check that your vehicle model supports this feature in the MyŠkoda app.

## Development

The integration targets Python 3.14.2+ and Home Assistant 2026.12.3. Install the project and test dependencies, then run the checks:

```bash
uv venv --python 3.14
uv pip install --python .venv/bin/python -e '.[test]'
.venv/bin/python -m pytest
.venv/bin/ruff check custom_components tests
.venv/bin/ruff format --check custom_components tests
```

The tests use fictional vehicle data and do not require an API key or a vehicle.

## Contributing

Contributions are welcome! Please read the [contributing guidelines](CONTRIBUTING.md) before submitting a pull request.

## License

MIT © [JuhlTurner](https://github.com/JuhlTurner)

[hacs]: https://hacs.xyz
[hacs-badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge
[version-badge]: https://img.shields.io/github/v/release/JuhlTurner/ha-skoda-charging-profiles?style=for-the-badge
[version]: https://github.com/JuhlTurner/ha-skoda-charging-profiles/releases
[license-badge]: https://img.shields.io/github/license/JuhlTurner/ha-skoda-charging-profiles?style=for-the-badge
[license]: https://github.com/JuhlTurner/ha-skoda-charging-profiles/blob/main/LICENSE

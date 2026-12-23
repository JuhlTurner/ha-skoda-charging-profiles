# Škoda Extended for Home Assistant

Škoda Extended is a companion custom integration for the official Home Assistant **Škoda** integration. It adds the charging-profile and refresh features that the official integration does not provide, without duplicating its sensors and controls. Its entities attach to the same vehicle device when the official integration is configured.

## Features

- Read complete charging profiles, including preferred charging times and departure timers.
- Update a profile with a fresh read-modify-write cycle, preserving every unspecified and unknown API field.
- Expose all profiles as attributes of a **Charging profiles** sensor.
- Poll immediately with a **Refresh data** button or action.
- Manually wake a sleeping vehicle by re-sending its current charge mode, then poll after 90 seconds.
- Share the official Škoda vehicle device and support API-key reauthentication.

## Requirements

- Home Assistant 2026.12 or newer.
- A Škoda Connect vehicle supported by the official MyŠkoda Public API.
- The 17-character VIN and an API key from **MyŠkoda → Profile → Smart Home**.
- The official **Škoda** integration is recommended. Škoda Extended can also be configured on its own.

API keys are issued per vehicle. Polling and commands from both integrations share the vehicle's API quota. Škoda Extended polls every 15 minutes; the official integration has its own polling schedule.

The integration supports `skoda-public-api` 1.4.0 through 1.6.x, allowing it to share the client version installed by the official integration instead of replacing it.

## Installation

### HACS / Marketplace

1. Add `https://github.com/JuhlTurner/ha-skoda-extended` as a custom repository of type **Integration**.
2. Download **Škoda Extended**.
3. Restart Home Assistant.

### Manual

Copy `custom_components/skoda_extended` from this repository into the `custom_components` directory of your Home Assistant configuration, then restart Home Assistant.

## Configuration

Go to **Settings → Devices & services → Add integration → Škoda Extended** and enter the vehicle VIN and API key. You can use the same VIN and key as the official integration or a separate key for the same vehicle.

The API key is stored in Home Assistant's config entry. It is never written to this repository or included in logs by this integration.

## Entities

- **Charging profiles**: the number of saved profiles. Its attributes contain the complete raw `profiles` list, current-location profile, vehicle capture timestamp, and API quota metadata.
- **Refresh data**: immediately requests fresh vehicle data. This does not send a command to the vehicle.
- **Wake vehicle and refresh**: created when the vehicle explicitly lists `setChargeMode`. It re-sends the current mode and schedules a poll 90 seconds later.

## Actions

Replace `<config-entry-id>` with the Škoda Extended config entry ID. The config-entry selector in **Developer tools → Actions** fills this in for you.

### Read fresh profiles

```yaml
action: skoda_extended.get_charging_profiles
data:
  config_entry_id: <config-entry-id>
response_variable: charging_profiles
```

The response contains the raw `profiles`, `currentVehiclePositionProfile`, and `carCapturedTimestamp` fields. This action makes a fresh API request and updates the sensor attributes.

### Update a profile

```yaml
action: skoda_extended.update_charging_profile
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
action: skoda_extended.refresh_data
data:
  config_entry_id: <config-entry-id>
  wake: false
```

Set `wake: true` to use the wake-up workaround before the delayed poll.

## Wake-up limitations and battery warning

The public API has no true wake-up operation. The workaround is the one described by [Škoda Mate](https://steffenr.github.io/skoda-mate/how-it-works/wake-up): read the current charge mode if the cached data is over two minutes old, re-send that unchanged mode with `setChargeMode`, and read again after 90 seconds.

- Wake-up is **manual only**; this integration never wakes a vehicle automatically.
- It is available only when the vehicle explicitly supports `setChargeMode` and reports a known current mode.
- The integration refuses the command when the reported remaining quota cannot cover the command and follow-up read.
- Frequent wake-ups can drain the vehicle's **12 V battery**, and the vehicle may temporarily block remote access. Use the workaround only when fresh data is needed.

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

## License

MIT

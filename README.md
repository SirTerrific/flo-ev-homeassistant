<p align="center"><img src="custom_components/flo_ev/brand/icon.png" alt="FLO" width="96"></p>

<h1 align="center">FLO EV Charging for Home Assistant</h1>

<p align="center"><b>English</b> · <a href="README.fr.md">Français</a></p>

<p align="center">
  <a href="https://github.com/SirTerrific/flo-ev-homeassistant/actions/workflows/ci.yml"><img src="https://github.com/SirTerrific/flo-ev-homeassistant/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/SirTerrific/flo-ev-homeassistant/releases/latest"><img src="https://img.shields.io/github/v/release/SirTerrific/flo-ev-homeassistant" alt="Release"></a>
  <a href="https://hacs.xyz/docs/faq/custom_repositories/"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS Custom"></a>
<br>
  <a href="https://www.home-assistant.io/"><img src="https://img.shields.io/badge/Home%20Assistant-2025.11%2B-18BCF2?logo=homeassistant&logoColor=white" alt="Home Assistant"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/SirTerrific/flo-ev-homeassistant" alt="License: MIT"></a>
  <a href="https://ko-fi.com/sirterrific"><img src="https://img.shields.io/badge/Ko--fi-Support-FF5E5B?logo=ko-fi&logoColor=white" alt="Ko-fi"></a>
</p>

**Unofficial** Home Assistant integration for [FLO](https://www.flo.com/) home EV chargers (Canada). It shows the state of the charger and of the current session. It can start or stop charging, set the current limit and the schedule, turn "Restrict access" on or off, and import the charging history into the Energy dashboard.

It is not published or endorsed by FLO. It uses the mobile app API, which FLO can change without notice.

![FLO EV Charging integration](docs/integration.jpg)

## Features

- Sign in with your FLO account (email and password). The password is used once; only a refresh token is kept.
- One device per charger.
- Sensors: status, connection, power, current, offered current, voltage, session energy, cost and duration, energy and cost over the last 31 days.
- **Restrict access**, **Charging schedule** and **Charging** switches (same settings as in the FLO app).
- Adjustable current limit (**Current limit**, 6 A up to the charger maximum).
- Imports the full charging history into Home Assistant statistics, at startup and then every 6 hours, for the **Energy** dashboard.
- Updates every 60 seconds (`cloud_polling`).
- Guided reauthentication if the token is rejected.
- `flo_ev_session_started` and `flo_ev_session_ended` events for automations (see below).
- Alert in **Settings → Repairs** when a charger stays offline for more than 3 hours. It clears when the charger comes back online.
- Diagnostics download from the integration page. The token, email, IDs, serial number, pairing code and Wi-Fi name are redacted.
- English and French interface.

![FLO device](docs/device.jpg)

## Installation

**With HACS**: HACS → Integrations → ⋮ menu → *Custom repositories* → add `https://github.com/SirTerrific/flo-ev-homeassistant` (category *Integration*), install, then restart Home Assistant.

**Manual**:

1. Copy the `custom_components/flo_ev` folder into Home Assistant's `config/custom_components/` (or download `flo_ev.zip` from the [latest release](../../releases/latest) and unzip it into `config/custom_components/flo_ev`).
2. Restart Home Assistant.
3. **Settings → Devices & services → Add integration → FLO EV Charging**, then enter your FLO account email and password.

## Entities

| Entity | Content | Unit |
|---|---|---|
| Status | Session state (`sessionState`), otherwise charger state | |
| EVSE status (raw) | Raw charger state (disabled by default) | |
| Connection | Charger connection state | |
| Power | Current × voltage | W |
| Current / Current offered | Measured / offered current | A |
| Voltage | Voltage | V |
| Session energy | Session energy | kWh |
| Session cost | Estimated session cost | CAD |
| Session duration | Session duration | min |
| Energy last 31 days / Cost last 31 days | 31-day total | kWh / CAD |
| Reward program | Enrollment in the FLO Reward program (account, not charger) | enrolled / not enrolled |
| Restrict access (switch) | Reserves the charger for its owner | |
| Charging schedule (switch) | Turns on the charging schedule set in the FLO app | |
| Charging (switch) | On while charging; turning it on or off starts or stops charging | |
| Current limit (number) | Current of the schedule's charging periods | A |

Session sensors have no value (`unknown`) when no session is in progress.

**Current limit and schedule**: FLO applies the current limit through the schedule, so it only works when **Charging schedule** is on. Note: turning on the schedule also limits charging to the time periods set in the FLO app. Paused periods (0 A) are never changed.

## History in the Energy dashboard

The integration creates two statistics per charger: `<charger> energy` (kWh) and `<charger> cost` (CAD). To use them: **Settings → Dashboards → Energy → Individual devices → Add device**, then pick `<charger> energy`.

FLO only gives the start, end and energy of each session. The energy is therefore placed from the start of the session at the charger's maximum power (max amps × 240 V). The whole history is recomputed on each import, so nothing is counted twice. The import needs the `recorder` integration (on by default). The method comes from [sirunderground/ha-flo-ev](https://github.com/sirunderground/ha-flo-ev) (MIT license).

## Limitations

- Home Assistant **2025.11** or later (statistics format used by the history import).
- **Canada** region only (Canadian production URL and client ID).
- The charger reports two states. The raw state (from the plug) can stay on "Charging" after charging ends. The **Status** sensor and the **Charging** switch therefore use the live session state, and the raw state only when there is no session.
- The access token lasts 1 hour and renews itself. Reauthentication (password only) is asked only if the refresh token is rejected, for example after Home Assistant was off for a long time.
- Start and stop go through the API: the charger can take a few seconds to react.

## Events

| Event | When | Data |
|---|---|---|
| `flo_ev_session_started` | A charging session appears | `station_uid`, `name` |
| `flo_ev_session_ended` | The session disappears | `station_uid`, `name`, `energy_kwh`, `cost` (last values read) |

Events follow the 60-second polling. No event is sent for a session already in progress when Home Assistant starts.

```yaml
trigger:
  - trigger: event
    event_type: flo_ev_session_ended
action:
  - action: notify.notify
    data:
      message: "Charging done: {{ trigger.event.data.energy_kwh }} kWh, ${{ trigger.event.data.cost }}"
```

## Development

Python 3.14:

```
pip install -r requirements_test.txt
pytest --cov
mypy
```

Tests run in a real test Home Assistant (`pytest-homeassistant-custom-component`). They cover the PingOne sign-in, token renewal (poll and command at the same time), data fetching, sensors, switches, **Restrict access**, config flow and reauthentication. CI requires at least 95% coverage, type-checks with `mypy`, and also runs hassfest and HACS validation. Generated technical docs are in [`openwiki/`](openwiki/quickstart.md).

## Support

If you find this integration useful, you can buy me a coffee on [Ko-fi](https://ko-fi.com/sirterrific).

## Changelog

See [CHANGELOG.md](CHANGELOG.md).

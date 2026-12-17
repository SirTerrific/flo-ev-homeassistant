# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow [SemVer](https://semver.org/).

## [0.4.1] - 2026-12-12

### Fixed
- The **Charging** switch stayed on after charging ended when the raw charger state stayed on "Charging". It now follows the session state, like the **Status** sensor.
- Minimum Home Assistant version corrected to 2025.11 (`hacs.json`, README): the history import uses the statistics `unit_class` field, which did not exist before.

### Changed
- Charger maximum amperage read in a single place (`max_amps`).

### Removed
- Cleanup of the old button entities at startup (`_remove_old_buttons`): no installation has them yet.

## [0.4.0] - 2026-12-12

### Removed
- **Start charging** and **Stop charging** buttons: the **Charging** switch does the same and shows the state. Their old entities are removed at startup.

## [0.3.0] - 2026-12-12

### Added
- **Current limit** number: sets the current of the schedule's charging periods (6 A up to the charger maximum).
- **Charging schedule** (FLO app schedule) and **Charging** (start or stop charging) switches.
- Import of the charging history into long-term statistics (energy and cost), at startup and then every 6 hours, for the Energy dashboard. Method from sirunderground/ha-flo-ev (MIT).
- `flo_ev_session_started` and `flo_ev_session_ended` events.
- Repair alert when a charger stays offline for more than 3 hours.
- Downloadable diagnostics, with token, email, IDs, serial number, pairing code and Wi-Fi redacted.
- French translation (config, entities, alert).
- Home Assistant tests (`pytest-homeassistant-custom-component`), `mypy` and a 95% minimum coverage in CI.

### Changed
- Translated entity names (`translation_key`). Existing entity IDs do not change.
- Dedicated `FloCoordinator` class.
- An empty refresh token returned by FLO no longer overwrites the stored token.

## [0.2.5] - 2026-12-12

### Fixed
- Reauthentication: the email comes from the entry's unique ID, not its title. Before, renaming the entry broke reauthentication.

### Changed
- The coordinator is stored in `entry.runtime_data` instead of `hass.data`.

## [0.2.4] - 2026-12-07

### Changed
- Sharp icon: `brand/icon.png` (256 px) and `brand/icon@2x.png` (512 px) scaled down from the app package's 512 px icon, instead of upscaling a 192 px one.
- README: badges (CI, release, HACS, Home Assistant, license, Ko-fi) and "Support" section.
- GitHub *Sponsor* button to Ko-fi (`.github/FUNDING.yml`).

## [0.2.3] - 2026-12-07

### Fixed
- **Restrict access**: the charger configuration is read again just before sending. Before, a setting changed in the FLO app since the last poll (up to 60 s) could be reverted.
- An unexpected PingOne response (changed flow, MFA) gives "cannot_connect" instead of an unknown error.

### Changed
- Shared entity class (`entity.py`) for sensors, buttons and switch.
- MIT license.
- `brand/icon.png` icon at 256×256 (size required by hassfest).
- Tests for `fetch_all`, **Restrict access** and sign-in; CI also runs hassfest and HACS validation.

## [0.2.2] - 2026-12-07

### Fixed
- The sign-in flow closed an aiohttp session shared with Home Assistant (warning in the logs, "Session is closed" errors for other components). It now uses its own session.

## [0.2.1] - 2026-12-06

### Added
- HACS support (`hacs.json`): install as a custom repository.
- GitHub Actions CI: code compilation and unit tests on every push and pull request.

## [0.2.0] - 2026-12-06

### Added
- **Reward program** sensor: shows whether the account is enrolled in the FLO Reward program (`enrolled` / `not enrolled`), read from the user profile.
- **Restrict access** switch: turns the charger access restriction on or off, like in the FLO app. It sends back the full charger configuration with only this setting changed.
- Debug log of the access token lifetime (3600 s), never writing the tokens.

### Tested
- Switch tried on a real charger (turned off, then restored to its original state).
- "Start charging" button tried on a real charger: the session starts; the car drew no current (already charged).

## [0.1.0] - 2026-12-06

First release.

### Added
- FLO account sign-in (PKCE through PingOne Canada) with guided reauthentication.
- Sensors: status, connection, power, current, offered current, voltage, session energy, cost and duration, energy and cost over 31 days.
- Buttons to start and stop charging.
- FLO integration icon.
- Unit test for token renewal.
- Generated documentation in `openwiki/`, README and screenshots.

### Fixed
- Only one token renewal at a time: a poll and a button press at the same moment no longer get the refresh token rejected.
- The status comes from the session state, because the raw charger state can stay on "Charging" after charging ends.
- Non-JSON responses (HTML 502 page, maintenance) become a clean error instead of a crash.
- Costs are monetary sensors in CAD.
- The sign-in HTTP session is closed after use.

[0.4.1]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.4.1
[0.4.0]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.4.0
[0.3.0]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.3.0
[0.2.5]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.5
[0.2.4]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.4
[0.2.3]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.3
[0.2.2]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.2
[0.2.1]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.1
[0.2.0]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.0
[0.1.0]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.1.0

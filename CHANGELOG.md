# Latest changes

## Unreleased

### New
- HACS support: `hacs.json`, and a GitHub workflow that runs the HACS and hassfest checks.
- Reconfigure: change the address of a device from the integration page.
- Diagnostics download, with the password, address and device identifiers left out.
- Every service takes an optional `device_id`, so it can go to chosen screens instead of all of them.
- Tests for the config flow, setup, services and diagnostics.
- `scripts/dash_simulator.py`: a stand-in for the app, to try the integration without an Android device.

### Changed
- A failed command from a button, slider, text field, light or media player shows a clear error in Home Assistant instead of an unexpected error.
- Error messages are translated (English and Dutch).
- A discovered device is listed with its name and address, so two screens can be told apart.
- The binary sensor "Default password changed" is now named "Default password", so its state reads "Default password: Unsafe" while the default is in use. The entity ID stays the same.
- The buttons "Screen On" and "Screen Off" are named "Screen on" and "Screen off".
- A device that is found again on the network with a new address is reloaded once instead of twice.
- A discovered device without an id is no longer offered again when its address is already set up.
- The brand icon is 256×256, with a 512×512 `icon@2x.png`.
- Needs Home Assistant 2025.3 or newer.

## 0.2.0

### Changed
- The device takes the screen name set in the DashPort settings as its name in Home Assistant. Existing entity IDs stay the same.

Full history: [docs/CHANGELOG-full.md](docs/CHANGELOG-full.md)

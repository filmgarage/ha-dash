# Changelog (full history)

All notable changes to the DASH Home Assistant integration (`custom_components/dash`).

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

## 0.1.22

### Changed
- The password sensor is now named Default password changed and has the safety class: it shows safe once the password is changed.
- The Android settings the app needs are named Setting ... so they sort together. They have the problem class and show OK when set correctly.

## 0.1.21

### Changed
- The light has a tablet icon.
- Sensors removed: start URL, screen brightness, app version, screen on, device idle. Use the start URL text entity, the screen light, and the media player instead.
- Renamed: the permission sensors (admin, overlay, write settings) and the default password sensor, which now reads "changed (safe)" and is on when the password was changed.
- Off by default: the screen on and screen off buttons, the battery, power and charger sensors, memory and storage sensors, power save mode and speech ready.

### Breaking
- Automations that use the removed sensors must use the replacements above.

## 0.1.20

### New
- Websocket connection to the app on port 8080 (`/ws`). The app pushes changes, so the integration no longer polls.
- Media player: volume level, volume steps and mute.

### Changed
- The status is no longer polled every 30 seconds. Entities update as soon as the app reports a change.

## 0.1.19

### New
- Media player entity: shows a web address on the screen (play), goes back to the start address (stop), and turns the screen on and off. Volume and audio streams are not supported yet.
- The media browser lists the start address, so it can be played again.

## 0.1.18

### Breaking
- The Sleep and Wake buttons and the `screen_sleep` and `screen_wake` commands are removed. Use the screen light entity to turn the screen on and off, or the Screen On and Screen Off buttons.

## 0.1.17

### New
- Screen light entity: turns the screen of the device on and off, and sets its brightness. Works with Adaptive Lighting.

## 0.1.16

### New
- Update entity for the app on the device: shows the installed app version and starts an update from Home Assistant. Not released yet; on branch `feature/update-entity`.

## 0.1.15

### New
- Screen hardware in the device info: processor, core count, CPU ABI and Android version.

### Changed
- The device MAC address is only linked when the app reports a real address, not the placeholder Android 6 uses.

## 0.1.14

### New
- Static device facts (manufacturer, model, Android version, serial number, configuration URL) are kept in the device registry.

## Earlier

### New
- DASH Home Assistant integration: sensors, binary sensors, buttons, number and text entities, services for remote commands, messages, speech and brightness.
- Screenshot entity. It takes a picture on request, keeps it for five minutes, and refreshes every five minutes only while it is in use (requested in the last 15 minutes).

## Breaking

- None so far.

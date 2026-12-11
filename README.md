# DASH for Home Assistant

A custom integration that shows and controls the app on an Android device.
It talks to the control server of the app on port 8080, with the control password as the X-Token header.

The app works on any Android device on which the DASH app is installed.

> **Warning: use at your own risk.** This integration was made with AI assistance (Claude, by Anthropic). It is provided as is, without any warranty. It controls the screen, the brightness and the device settings of the Android device it is connected to. Test it on a device you can reset, and check what it does before you rely on it.

## Does it work on your device?

Please tell us whether it works on your device:
- If it works, open an issue with the title `Works on: <device model>, Android <version>`, so others know.
- If it does not work, open an issue at https://github.com/filmgarage/ha-dash/issues. Include the device model, the Android version, the DASH app version, and the Home Assistant log lines for DASH (Settings → System → Logs).

## Discovery

The app on the device announces itself on the local network (mDNS service `_dashport._tcp`, port 8080). Home Assistant shows a discovered device under Settings → Devices & services. Enter the control password, and the device is set up. If a known device gets a new IP address, Home Assistant updates the address on its own.

## Install

### With HACS

1. In HACS, open the menu (three dots) → Custom repositories, and add this repository as an integration.
2. Search for DASH in HACS and download it.
3. Restart Home Assistant.
4. Go to Settings → Devices & services → Add integration → DASH.

Home Assistant 2026.12 or newer is needed.

### By hand

1. Copy the folder `custom_components/dash` into the `custom_components` folder of Home Assistant.
   The result is `/config/custom_components/dash/manifest.json` and the other files next to it.
2. Restart Home Assistant.
3. Go to Settings → Devices & services → Add integration → DASH.
4. Enter the IP address of the device, port 8080, and the control password you set in the app's settings.

The device and Home Assistant must be on the same network. The password is sent over plain HTTP, so use it only on your local network.

## Password

A new app on the device starts with the default password `key@DASH`. Change it on the device as soon as possible (settings page, key icon). The binary sensor "Default password" shows Unsafe until you do.

After you change the password on the device, Home Assistant shows a re-authorization card for the integration. Enter the new password there. Until then, the entities are unavailable.

## Entities

| Platform | Entities |
|----------|----------|
| Text | Start URL. Type a new address and press Enter; the app saves it and loads it. |
| Switch | Web interface: turns the control page of the app on or off. The API keeps working. Android for now. |
| Camera | Live picture of the iOS device camera, taken through the control API. On and off start and stop the camera on the device. Only for iOS devices. |
| Image | Screenshot of the screen. While the image is in use (requested in the last 15 minutes) a new picture is taken at most every 5 minutes. When nobody looks at it, nothing is captured. |
| Number | Brightness (0 to 255). |
| Media player | Shows a web address on the screen (play), goes back to the start address (stop), turns the screen on and off, and sets the media volume, steps it, and mutes it. Only web addresses are accepted. Audio streams are not supported yet. |
| Light | Screen. A combination of the screen on and off function and the brightness of the screen, so you can control both with one entity. Turning it on wakes the screen; turning it off puts the screen off and keeps the brightness. This makes automatic brightness possible through external integrations such as Adaptive Lighting. |
| Button | Screen on, Screen off, Reload, Clear cache, Load start URL, Restart app, Bring to foreground, Send to background. Screen off uses device admin. Open Android settings is Android only. |
| Sensor | Battery level, internal storage, total memory. Android: battery temperature, free memory, screen orientation. iOS: thermal state, audio state, tilt, acceleration (off by default), last motion. The battery, memory and storage sensors are off by default. |
| Binary sensor | Default password (unsafe while the default password is in use), plugged in, power save mode, Wi-Fi connected, control password set. Android: battery low and full, admin rights set, overlay rights set, write settings rights set, default home app, speech ready. iOS: motion in the room (from the camera), near the screen, screen kept awake and Ethernet connected (off by default). |

The app pushes its state over a websocket on port 8080 (`/ws`), so the sensors update as soon as something changes, without polling. The integration reconnects by itself, and the entities become unavailable while the app cannot be reached. Changes you make from Home Assistant refresh the state at once.

## Services

| Service | Fields | What it does |
|---------|--------|--------------|
| `dash.command` | `command`, optional `device_id` | Runs one of the remote commands, such as `reload`, `screen_off` or `bring_to_foreground`. |
| `dash.set_start_url` | `url`, optional `device_id` | Saves a new start URL and loads it. |
| `dash.show_message` | `text`, optional `device_id` | Shows a text on the device for a few seconds. |
| `dash.speak` | `text`, optional `device_id` | Reads a text out loud on the device. |
| `dash.set_brightness` | `value`, optional `device_id` | Sets the brightness, 0 to 255. |
| `dash.load_page` | `url`, optional `device_id` | Shows any web address now. The saved start address does not change. |
| `dash.load_start_page` | optional `device_id` | Shows the start address again. |
| `dash.set_config` | `path`, optional `body`, optional `device_id` | Sends any command of the control API, like curl. The method is chosen automatically. Returns the response per screen. Leave the screens empty for all screens. |

Every service takes an optional `device_id` with one or more DASH screens. Without it, the service goes to every DASH screen that is set up.

## Example automation

```yaml
automation:
  - alias: "DASH: screen off at night"
    triggers:
      - trigger: time
        at: "23:00:00"
    actions:
      - action: dash.command
        data:
          command: screen_off

  - alias: "DASH: show a new dashboard"
    triggers:
      - trigger: state
        entity_id: input_text.dash_start_url
    actions:
      - action: dash.set_start_url
        data:
          url: "{{ states('input_text.dash_start_url') }}"
```

## Changing the address

If the device gets a new IP address and is not found again on the network, open the DASH integration in Settings → Devices & services, and choose Reconfigure on the device. Enter the new address; it must lead to the same device.

## Diagnostics

Settings → Devices & services → DASH → the device → Download diagnostics gives the settings and the last status of the app. The password, the address, the device id, the MAC address and the start URL are left out, so the file can be attached to an issue.

## Trying it without a device

`scripts/dash_simulator.py` acts like the DASH app: it serves the same control API, pushes its state over the websocket, returns a screenshot, and announces itself over mDNS, so Home Assistant discovers it. Every command it gets is printed.

```bash
uv run scripts/dash_simulator.py                                      # port 8080, password key@DASH
uv run scripts/dash_simulator.py --port 8081 --name Kitchen --password secret
```

Run a second copy on another port to try services on chosen screens. Start it with another password to try the re-authentication. Stop it (Ctrl+C or `kill`) to see the entities become unavailable.

## Notes

- Restarting the device is not possible on Android 6 without root, so there is no such command.
- Turning the screen off with `screen_off` needs device admin for the app on the device. Without it the app answers with an error.

# DASH for Home Assistant

A custom integration that shows and controls the app on a Frameo photo frame.
It talks to the control server of the app on port 8080, with the control password as the X-Token header.

## Discovery

The app on the frame announces itself on the local network (mDNS service `_dashport._tcp`, port 8080). Home Assistant shows a discovered frame under Settings → Devices & services. Enter the control password, and the frame is set up. If a known frame gets a new IP address, Home Assistant updates the address on its own.

## Install

1. Copy the folder `custom_components/dash` into the `custom_components` folder of Home Assistant.
   The result is `/config/custom_components/dash/manifest.json` and the other files next to it.
2. Restart Home Assistant.
3. Go to Settings → Devices & services → Add integration → DASH.
4. Enter the IP address of the frame, port 8080, and the control password you set in the app's settings.

The frame and Home Assistant must be on the same network. The password is sent over plain HTTP, so use it only on your local network.

## Password

A new app on the frame starts with the default password `key@DASH`. Change it on the frame as soon as possible (settings page, key icon). The binary sensor "Default password in use" stays on until you do.

After you change the password on the frame, Home Assistant shows a re-authorization card for the integration. Enter the new password there. Until then, the entities are unavailable.

## Entities

| Platform | Entities |
|----------|----------|
| Text | Start URL. Type a new address and press Enter; the app saves it and loads it. |
| Image | Screenshot of the screen. While the image is in use (requested in the last 15 minutes) a new picture is taken at most every 5 minutes. When nobody looks at it, nothing is captured. |
| Update | Shows the installed app version and whether a newer one is known. Installing starts the update on the frame; the app downloads the release and asks for confirmation on the screen. |
| Number | Brightness (0 to 255). |
| Button | Screen On, Screen Off, Sleep, Wake, Reload, Clear cache, Load start URL, Restart app, Open Android settings, Bring to foreground, Send to background. Screen Off uses device admin. |
| Sensor | Start URL, battery level and temperature, free and total memory, internal storage, screen brightness and orientation, app version. |
| Binary sensor | Screen on, plugged in, battery low and full, screen on, power save mode, device idle, Wi-Fi connected, device admin, draw over other apps, change system settings, control password set, default home app, speech ready. |

The sensors refresh every 30 seconds. Changes you make from Home Assistant refresh them at once.

## Services

| Service | Fields | What it does |
|---------|--------|--------------|
| `dash.command` | `command` | Runs one of the remote commands, such as `reload`, `screen_off` or `bring_to_foreground`. |
| `dash.set_start_url` | `url` | Saves a new start URL and loads it. |
| `dash.show_message` | `text` | Shows a text on the frame for a few seconds. |
| `dash.speak` | `text` | Reads a text out loud on the frame. |
| `dash.set_brightness` | `value` | Sets the brightness, 0 to 255. |
| `dash.load_page` | `url`, optional `device_id` | Shows any web address now. The saved start address does not change. |
| `dash.load_start_page` | optional `device_id` | Shows the start address again. |
| `dash.set_config` | `path`, optional `body`, optional `device_id` | Sends any command of the control API, like curl. The method is chosen automatically. Returns the response per screen. Leave the screens empty for all screens. |

The services apply to every app on the frame that is set up.

## Example automation

```yaml
automation:
  - alias: "Frame: screen off at night"
    triggers:
      - trigger: time
        at: "23:00:00"
    actions:
      - action: dash.command
        data:
          command: screen_off

  - alias: "Frame: show a new dashboard"
    triggers:
      - trigger: state
        entity_id: input_text.frame_start_url
    actions:
      - action: dash.set_start_url
        data:
          url: "{{ states('input_text.frame_start_url') }}"
```

## Notes

- Restarting the device is not possible on Android 6 without root, so there is no such command.
- Turning the screen off with `screen_off` needs device admin for the app on the frame. Without it the app answers with an error.

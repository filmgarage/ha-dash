# /// script
# requires-python = ">=3.12"
# dependencies = ["aiohttp>=3.9", "zeroconf>=0.130"]
# ///
"""A stand-in for the DASH app on an Android device, for trying the integration without one.

It serves the same control API (port 8080, Digest authentication with SHA-256), pushes its state
over the websocket at /ws, returns a PNG for the screenshot, and announces itself over mDNS as
_dashport._tcp, so Home Assistant finds it under Settings -> Devices & services.

Run it:
    uv run scripts/dash_simulator.py
    uv run scripts/dash_simulator.py --port 8081 --name "Kitchen" --password secret

Every command Home Assistant sends is printed. The battery drains and charges slowly, so you
can watch the sensors update without polling.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import random
import re
import secrets
import signal
import socket
import struct
import zlib
from typing import Any

from aiohttp import WSMsgType, web
from zeroconf import IPVersion
from zeroconf.asyncio import AsyncServiceInfo, AsyncZeroconf

DEFAULT_PASSWORD = "key@DASH"
SERVICE_TYPE = "_dashport._tcp.local."
DIGEST_USERNAME = "dash"
DIGEST_REALM = "dash"
_DIGEST_PARAM = re.compile(r'(\w+)=(?:"([^"]*)"|([^,\s]+))')
LOG = logging.getLogger("dash-simulator")


class Simulator:
    """The state of one simulated device, and the clients listening to it."""

    def __init__(self, name: str, password: str, port: int, device_id: str) -> None:
        self.password = password
        self.port = port
        self.sockets: set[web.WebSocketResponse] = set()
        self.nonce = secrets.token_hex(16)
        mac = hashlib.md5(device_id.encode()).hexdigest()[:12]
        self.state: dict[str, Any] = {
            # Static facts about the device
            "deviceId": device_id,
            "screenName": name,
            "manufacturer": "Simulator",
            "model": "DASH simulator",
            "appVersion": "0.3.0-sim",
            "processor": "sim64",
            "cpuCores": 8,
            "cpuAbi": "arm64-v8a",
            "androidVersion": "Android 14 (API 34)",
            "macAddress": ":".join(mac[i : i + 2] for i in range(0, 12, 2)),
            # The screen and the app
            "url": "https://www.home-assistant.io/",
            "webuiEnabled": True,
            "pageLoaded": True,
            "appForeground": True,
            "onPlaceholder": False,
            "screenOn": True,
            "screenBrightness": 180,
            "screenOrientation": "landscape",
            "mediaVolume": 7,
            "mediaVolumeMax": 15,
            "mediaMuted": False,
            # Battery and resources
            "batteryLevel": 76,
            "batteryTemperature": 29.5,
            "pluggedIn": True,
            "batteryLow": False,
            "batteryFull": False,
            "powerSaveMode": False,
            "wifiConnected": True,
            "freeMemory": 1450,
            "totalMemory": 3800,
            "internalStorageFreeSpace": 21500,
            "internalStorageTotalSpace": 32000,
            # Permissions and settings the app checks
            "deviceAdmin": True,
            "overlayPermission": True,
            "writeSettingsPermission": True,
            "defaultHomeApp": True,
            "speechReady": True,
        }
        self._update_password_flags()

    def _update_password_flags(self) -> None:
        self.state["remotePasswordSet"] = bool(self.password)
        self.state["remotePasswordDefault"] = self.password == DEFAULT_PASSWORD

    async def change(self, **changes: Any) -> None:
        """Changes the state and pushes only what changed to every websocket client."""
        changed = {key: value for key, value in changes.items() if self.state.get(key) != value}
        if not changed:
            return
        self.state.update(changed)
        LOG.info("State changed: %s", changed)
        text = json.dumps(changed)
        for ws in list(self.sockets):
            try:
                await ws.send_str(text)
            except ConnectionError:
                self.sockets.discard(ws)

    # --- HTTP --------------------------------------------------------------------------

    @web.middleware
    async def auth(self, request: web.Request, handler: Any) -> web.StreamResponse:
        """The app answers 503 without a password, and 401 with a Digest challenge otherwise."""
        if not self.password:
            return web.json_response({"error": "No control password is set"}, status=503)
        header = request.headers.get("Authorization", "")
        if not self._digest_ok(request.method, request.path_qs, header):
            if header:
                LOG.warning("Refused %s %s: wrong password", request.method, request.path)
            challenge = (
                f'Digest realm="{DIGEST_REALM}", nonce="{self.nonce}", qop="auth", algorithm=SHA-256'
            )
            return web.json_response(
                {"error": "Wrong control password"},
                status=401,
                headers={"WWW-Authenticate": challenge},
            )
        return await handler(request)

    def _digest_ok(self, method: str, uri: str, header: str) -> bool:
        """Checks a Digest answer (RFC 7616, SHA-256, qop=auth) against the password."""
        if not header.lower().startswith("digest "):
            return False
        params = {
            m.group(1).lower(): m.group(2) if m.group(2) is not None else m.group(3)
            for m in _DIGEST_PARAM.finditer(header[len("digest ") :])
        }
        if params.get("nonce") != self.nonce or params.get("uri") != uri:
            return False
        ha1 = _sha256(f"{DIGEST_USERNAME}:{DIGEST_REALM}:{self.password}")
        ha2 = _sha256(f"{method}:{uri}")
        expected = _sha256(
            f"{ha1}:{self.nonce}:{params.get('nc', '')}:{params.get('cnonce', '')}:auth:{ha2}"
        )
        return secrets.compare_digest(expected, params.get("response", ""))

    async def status(self, request: web.Request) -> web.Response:
        return web.json_response(self.state)

    async def screenshot(self, request: web.Request) -> web.Response:
        LOG.info("Screenshot taken")
        return web.Response(body=_png(self.state), content_type="image/png")

    async def command(self, request: web.Request) -> web.Response:
        """Every POST command. Form fields carry the values, as in the real app."""
        form = dict(await request.post())
        path = request.path.removeprefix("/api/")
        LOG.info("Command %s %s", path, form or "")

        match path:
            case "screen/on":
                await self.change(screenOn=True)
            case "screen/off":
                await self.change(screenOn=False)
            case "brightness":
                value = _int(form.get("value"))
                if value is None or not 0 <= value <= 255:
                    return _error("value must be 0 to 255")
                await self.change(screenBrightness=value)
            case "url":
                if not str(form.get("url", "")).startswith(("http://", "https://")):
                    return _error("url must start with http:// or https://")
                await self.change(url=form["url"])
            case "load":
                if not str(form.get("url", "")).startswith(("http://", "https://")):
                    return _error("url must start with http:// or https://")
                LOG.info("Showing %s", form["url"])
            case "webui":
                await self.change(webuiEnabled=form.get("enabled") == "true")
            case "volume":
                await self._volume(form)
            case "message":
                LOG.info("Message on screen: %s", form.get("text", ""))
            case "tts":
                LOG.info("Speaking: %s", form.get("text", ""))
            case (
                "reload"
                | "cache/clear"
                | "start/load"
                | "app/foreground"
                | "app/background"
                | "app/restart"
                | "android/settings"
            ):
                pass
            case _:
                return web.json_response({"error": f"Unknown command {path}"}, status=404)
        return web.json_response({"ok": True})

    async def _volume(self, form: dict[str, Any]) -> None:
        maximum = self.state["mediaVolumeMax"]
        if "mute" in form:
            await self.change(mediaMuted=form["mute"] == "true")
        elif form.get("step") in ("up", "down"):
            step = 1 if form["step"] == "up" else -1
            await self.change(mediaVolume=min(max(self.state["mediaVolume"] + step, 0), maximum))
        elif (value := _int(form.get("value"))) is not None:
            await self.change(mediaVolume=min(max(value, 0), maximum), mediaMuted=False)

    async def websocket(self, request: web.Request) -> web.WebSocketResponse:
        """Sends the full state on connect, then each change as it happens."""
        ws = web.WebSocketResponse(heartbeat=30)
        await ws.prepare(request)
        self.sockets.add(ws)
        LOG.info("Websocket connected from %s (%d open)", request.remote, len(self.sockets))
        await ws.send_str(json.dumps(self.state))
        try:
            async for msg in ws:
                if msg.type == WSMsgType.ERROR:
                    break
        finally:
            self.sockets.discard(ws)
            LOG.info("Websocket closed (%d open)", len(self.sockets))
        return ws

    # --- Background life ------------------------------------------------------------

    async def live(self) -> None:
        """The battery charges while plugged in and drains while not; memory moves a little."""
        while True:
            await asyncio.sleep(20)
            level = self.state["batteryLevel"]
            if self.state["pluggedIn"]:
                level = min(level + 1, 100)
                plugged = level < 100
            else:
                level = max(level - 1, 5)
                plugged = level <= 20
            await self.change(
                batteryLevel=level,
                batteryLow=level <= 15,
                batteryFull=level == 100,
                pluggedIn=plugged,
                batteryTemperature=round(28 + random.random() * 4, 1),
                freeMemory=1300 + random.randint(0, 300),
            )


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _int(value: Any) -> int | None:
    try:
        return int(str(value))
    except ValueError:
        return None


def _error(message: str) -> web.Response:
    return web.json_response({"error": message}, status=400)


def _png(state: dict[str, Any], width: int = 480, height: int = 300) -> bytes:
    """A simple picture of the screen: black when off, a gradient scaled by the brightness when on."""
    level = state["screenBrightness"] / 255 if state["screenOn"] else 0.0
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # No filter
        for x in range(width):
            band = 40 <= y < 70  # A title bar, like a dashboard header
            r = 3 if band else 20 + x * 60 // width
            g = 169 if band else 30 + y * 80 // height
            b = 244 if band else 60
            rows += bytes(int(c * level) for c in (r, g, b))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(rows), 6))
        + chunk(b"IEND", b"")
    )


def _local_ip() -> str:
    """The address other machines on the network reach this one on."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("192.0.2.1", 9))  # No packet is sent; this only picks the interface
        return sock.getsockname()[0]


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="Empty for no password")
    parser.add_argument("--name", default="DASH simulator", help="The screen name")
    parser.add_argument("--id", help="Device id; by default it is made from the name and port")
    parser.add_argument("--host", default=None, help="Address to announce; found by default")
    parser.add_argument("--no-mdns", action="store_true", help="Do not announce over mDNS")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    device_id = args.id or hashlib.sha1(f"{args.name}:{args.port}".encode()).hexdigest()[:16]
    sim = Simulator(args.name, args.password, args.port, device_id)

    app = web.Application(middlewares=[sim.auth])
    app.router.add_get("/api/status", sim.status)
    app.router.add_get("/api/screenshot", sim.screenshot)
    app.router.add_get("/ws", sim.websocket)
    app.router.add_post("/api/{path:.+}", sim.command)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", args.port).start()

    host = args.host or _local_ip()
    LOG.info("DASH simulator '%s' on http://%s:%d", args.name, host, args.port)
    LOG.info("Device id %s, password %r", device_id, args.password)

    zeroconf = None
    if not args.no_mdns:
        zeroconf = AsyncZeroconf(ip_version=IPVersion.V4Only)
        info = AsyncServiceInfo(
            SERVICE_TYPE,
            f"{args.name} ({args.port}).{SERVICE_TYPE}",
            addresses=[socket.inet_aton(host)],
            port=args.port,
            properties={"id": device_id},
            server=f"dash-sim-{device_id[:8]}.local.",
        )
        await zeroconf.async_register_service(info)
        LOG.info("Announced over mDNS as %s", SERVICE_TYPE)

    # Stop cleanly on kill as well as on Ctrl+C, so the mDNS announcement is withdrawn
    # and Home Assistant does not keep a discovery for a simulator that is gone.
    live = asyncio.current_task()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, live.cancel)
    try:
        await sim.live()
    except asyncio.CancelledError:
        LOG.info("Stopping")
    finally:
        if zeroconf is not None:
            await zeroconf.async_unregister_all_services()
            await zeroconf.async_close()
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

"""Update entity: shows the app version on the frame and starts an app update from Home Assistant."""

from __future__ import annotations

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import DashError
from .const import DOMAIN
from .coordinator import DashCoordinator
from .entity import DashEntity

# States in which the app is busy with an update (reported as updateState in /api/status).
BUSY_STATES = {"checking", "downloading", "installing"}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: DashCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities([DashAppUpdate(coordinator, entry)])


class DashAppUpdate(DashEntity, UpdateEntity):
    """The DASH app on the frame, with its installed and latest version."""

    _attr_supported_features = UpdateEntityFeature.INSTALL
    _attr_translation_key = "app"

    def __init__(self, coordinator: DashCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "app_update")

    @property
    def installed_version(self) -> str | None:
        """The version of the app that is running now."""
        return self.status.get("appVersion") or None

    @property
    def latest_version(self) -> str | None:
        """The newest released version, when the app reports one. None means unknown."""
        return self.status.get("latestVersion") or None

    @property
    def in_progress(self) -> bool:
        """True while the app is checking, downloading or installing an update."""
        return self.status.get("updateState") in BUSY_STATES

    async def async_install(self, version: str | None, backup: bool, **kwargs) -> None:
        """Starts the update on the frame. The app downloads the release itself and asks the user to confirm."""
        try:
            await self.coordinator.api.post("/api/update/install")
        except DashError as err:
            raise HomeAssistantError(f"DASH update failed to start: {err}") from err
        await self.coordinator.async_request_refresh()

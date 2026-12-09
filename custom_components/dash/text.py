"""The start URL as a text field: type a new address and the app loads it."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

# Home Assistant keeps a state value to 255 characters.
MAX_URL_LENGTH = 255

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities([DashStartUrl(coordinator, entry)])


class DashStartUrl(DashEntity, TextEntity):
    """The start URL that the app loads."""

    _attr_translation_key = "start_url"
    _attr_native_max = MAX_URL_LENGTH

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry) -> None:
        super().__init__(coordinator, entry, "start_url")

    @property
    def native_value(self) -> str | None:
        value = self.status.get("url")
        return value[:MAX_URL_LENGTH] if isinstance(value, str) else None

    async def async_set_value(self, value: str) -> None:
        url = value.strip()
        if not url.startswith(("http://", "https://")):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="invalid_url")
        await self._async_post("/api/url", {"url": url})

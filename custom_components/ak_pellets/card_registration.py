"""Lovelace resource registration for the bundled AK Pellets card.

The card is served from a static path and registered as a frontend module
for dashboards that use storage mode (the default). YAML-mode dashboards
must add the resource manually; see the README.

The storage-vs-YAML field on ``LovelaceData`` has been renamed across Home
Assistant releases (``mode`` before 2026.2, ``resource_mode`` from 2026.2),
so :meth:`JSModuleRegistration._is_storage_mode` reads whichever attribute
exists.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later

from .const import CARD_FILENAME, CARD_URL, CARD_URL_BASE, CARD_VERSION

try:
    from homeassistant.components.lovelace.const import LOVELACE_DATA
except ImportError:  # pragma: no cover - very old Home Assistant releases
    LOVELACE_DATA = None  # type: ignore[assignment]

if TYPE_CHECKING:
    from homeassistant.components.lovelace.resources import (
        ResourceStorageCollection,
    )

_LOGGER = logging.getLogger(__name__)

# Each tick is 5 seconds; 60 ticks give Lovelace five minutes to load its
# resources before we stop retrying.
_LOVELACE_LOAD_RETRY_MAX = 60
_LOVELACE_LOAD_RETRY_INTERVAL_S = 5


class JSModuleRegistration:
    """Register and unregister the AK Pellets card with Lovelace."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialise the registrar."""
        self.hass = hass
        if LOVELACE_DATA is not None:
            self.lovelace = self.hass.data.get(LOVELACE_DATA)
        else:  # pragma: no cover - very old Home Assistant releases
            self.lovelace = self.hass.data.get("lovelace")

    async def async_register(self) -> None:
        """Serve the card and register it as a Lovelace resource."""
        # ``http`` is only a soft dependency, so it may be absent in tests.
        if getattr(self.hass, "http", None) is None:
            _LOGGER.debug("http component not available; skipping card registration")
            return

        card_path = Path(__file__).parent / "www" / CARD_FILENAME
        if not card_path.is_file():
            _LOGGER.warning("Card JS not found at %s", card_path)
            return

        await self._async_register_path()

        if self.lovelace is not None and self._is_storage_mode():
            await self._async_wait_for_lovelace_resources()

    def _is_storage_mode(self) -> bool:
        """Return whether Lovelace uses storage-mode resources."""
        assert self.lovelace is not None
        for attr in ("resource_mode", "mode"):
            value = getattr(self.lovelace, attr, None)
            if value is not None:
                return bool(value == "storage")
        return False

    async def _async_register_path(self) -> None:
        """Mount the integration's ``www`` directory under the card URL base."""
        www_dir = Path(__file__).parent / "www"
        try:
            await self.hass.http.async_register_static_paths(
                [StaticPathConfig(CARD_URL_BASE, str(www_dir), False)]
            )
            _LOGGER.debug("Path registered: %s -> %s", CARD_URL_BASE, www_dir)
        except RuntimeError:
            # Already registered, for example after a reload.
            _LOGGER.debug("Path already registered: %s", CARD_URL_BASE)

    async def _async_wait_for_lovelace_resources(self) -> None:
        """Wait until Lovelace has loaded its resources, then register."""
        assert self.lovelace is not None
        attempts = 0

        async def _check_loaded(_now: Any) -> None:
            nonlocal attempts
            assert self.lovelace is not None
            if self.lovelace.resources.loaded:
                await self._async_register_module()
                return

            attempts += 1
            if attempts >= _LOVELACE_LOAD_RETRY_MAX:
                _LOGGER.warning(
                    "Lovelace resources never loaded after %d attempts; "
                    "the AK Pellets card will be registered on the next "
                    "Home Assistant restart",
                    _LOVELACE_LOAD_RETRY_MAX,
                )
                return

            async_call_later(self.hass, _LOVELACE_LOAD_RETRY_INTERVAL_S, _check_loaded)

        await _check_loaded(0)

    async def _async_register_module(self) -> None:
        """Create or update the card's Lovelace module resource."""
        assert self.lovelace is not None
        resources = cast("ResourceStorageCollection", self.lovelace.resources)
        versioned_url = f"{CARD_URL}?v={CARD_VERSION}"

        for item in resources.async_items():
            existing_base = str(item.get("url") or "").split("?")[0]
            if existing_base != CARD_URL:
                continue
            if item.get("url") == versioned_url:
                return

            try:
                await resources.async_update_item(
                    item["id"],
                    {"res_type": "module", "url": versioned_url},
                )
            except Exception as err:  # noqa: BLE001
                # The exact exception type differs between HA releases. If
                # updating fails, recreate the resource instead; the visible
                # result is the same and dashboards do not reference the id.
                _LOGGER.debug("Updating Lovelace resource failed (%s); recreating", err)
                await resources.async_delete_item(item["id"])
                await resources.async_create_item(
                    {"res_type": "module", "url": versioned_url}
                )

            _LOGGER.info("Updated Lovelace resource to %s", versioned_url)
            return

        await resources.async_create_item({"res_type": "module", "url": versioned_url})
        _LOGGER.info("Registered Lovelace resource %s", versioned_url)

    async def async_unregister(self) -> None:
        """Remove the card's Lovelace resource."""
        if self.lovelace is None or not self._is_storage_mode():
            return

        resources = cast("ResourceStorageCollection", self.lovelace.resources)
        for item in list(resources.async_items()):
            if str(item.get("url") or "").split("?")[0] == CARD_URL:
                await resources.async_delete_item(item["id"])
                _LOGGER.info("Removed Lovelace resource %s", item.get("url"))

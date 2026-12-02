"""Data update coordinator for the AK Pellets integration."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import AkPelletsApi, AkPelletsApiError
from .const import (
    CONF_DISTRICTS,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
)
from .models import PelletPriceSummary, PelletSupplier, summarise_suppliers

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AkPelletsData:
    """Data returned by the coordinator."""

    suppliers: tuple[PelletSupplier, ...]
    suppliers_by_uuid: Mapping[str, PelletSupplier]
    summary: PelletPriceSummary
    # Suppliers that match the district filter and have a price, cheapest first.
    selected_suppliers: tuple[PelletSupplier, ...]
    districts: tuple[str, ...]
    last_updated: datetime


class AkPelletsCoordinator(DataUpdateCoordinator[AkPelletsData]):
    """Fetch pellet prices from the AK comparison portal."""

    config_entry: AkPelletsConfigEntry

    def __init__(self, hass: HomeAssistant, config_entry: AkPelletsConfigEntry) -> None:
        """Initialise the coordinator."""
        settings = {**config_entry.data, **config_entry.options}

        update_interval = settings.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
        try:
            update_interval = int(update_interval)
        except (TypeError, ValueError):
            update_interval = DEFAULT_UPDATE_INTERVAL
        update_interval = min(
            max(update_interval, MIN_UPDATE_INTERVAL), MAX_UPDATE_INTERVAL
        )

        districts = settings.get(CONF_DISTRICTS) or []
        if not isinstance(districts, list):
            districts = []
        self.districts = frozenset(
            district for district in districts if isinstance(district, str)
        )

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=update_interval),
            config_entry=config_entry,
        )
        self.api = AkPelletsApi(async_get_clientsession(hass))

    async def _async_update_data(self) -> AkPelletsData:
        """Fetch the latest prices from the comparison portal."""
        try:
            suppliers = await self.api.async_get_suppliers()
        except AkPelletsApiError as err:
            raise UpdateFailed(f"Unable to fetch pellet prices: {err}") from err

        selected = [
            supplier
            for supplier in suppliers
            if not self.districts or supplier.district in self.districts
        ]
        summary = summarise_suppliers(selected)

        priced_suppliers = tuple(
            supplier for supplier in suppliers if supplier.price_per_ton is not None
        )
        selected_suppliers = tuple(
            sorted(
                (
                    supplier
                    for supplier in selected
                    if supplier.price_per_ton is not None
                ),
                key=lambda supplier: (
                    supplier.price_per_ton or 0,
                    supplier.company.casefold(),
                ),
            )
        )

        return AkPelletsData(
            suppliers=priced_suppliers,
            suppliers_by_uuid={
                supplier.uuid: supplier for supplier in priced_suppliers
            },
            summary=summary,
            selected_suppliers=selected_suppliers,
            districts=tuple(sorted(self.districts)),
            last_updated=dt_util.utcnow(),
        )


AkPelletsConfigEntry = ConfigEntry[AkPelletsCoordinator]

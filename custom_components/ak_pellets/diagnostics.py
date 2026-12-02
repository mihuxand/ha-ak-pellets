"""Diagnostics support for the AK Pellets integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import AkPelletsConfigEntry, AkPelletsCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: AkPelletsConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator: AkPelletsCoordinator = entry.runtime_data
    data = coordinator.data
    summary = data.summary

    return {
        "entry": {
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "districts": sorted(coordinator.districts),
        "last_updated": data.last_updated.isoformat(),
        "summary": {
            "total_suppliers": summary.total_suppliers,
            "suppliers_with_price": summary.suppliers_with_price,
            "average_price_per_ton": summary.average_price_per_ton,
            "average_total_6t": summary.average_total_6t,
            "cheapest_supplier": (
                summary.cheapest.company if summary.cheapest is not None else None
            ),
            "cheapest_price_per_ton": (
                summary.cheapest.price_per_ton if summary.cheapest is not None else None
            ),
            "cheapest_total_6t": (
                summary.cheapest_total.total_6t
                if summary.cheapest_total is not None
                else None
            ),
        },
        "suppliers": [supplier.as_dict() for supplier in data.suppliers],
    }

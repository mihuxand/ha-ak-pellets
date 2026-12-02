"""Home Assistant integration tests.

These tests need ``pytest-homeassistant-custom-component`` (and therefore a
full Home Assistant installation). They are skipped automatically in the
lightweight unit-test environment.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ak_pellets.const import (
    CONF_DISTRICTS,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)
from custom_components.ak_pellets.models import PelletSupplier

pytestmark = pytest.mark.asyncio

API_PATCH = "custom_components.ak_pellets.coordinator.AkPelletsApi.async_get_suppliers"

SUPPLIER = PelletSupplier(
    uuid="supplier-1",
    company="Test Pellets GmbH",
    district="Linz",
    street="Teststraße",
    number="1",
    postal_code="4020",
    city="Linz",
    phone="0732 12345",
    website=None,
    notes=None,
    prices={
        "key_pricePerTon": 419.0,
        "key_priceSacking": 55.0,
        "key_priceFlatrateIncludingTransport": 2569.0,
    },
    price_descriptions={
        "key_pricePerTon": "Preis pro Tonne",
        "key_priceSacking": "Abfüllpauschale",
        "key_priceFlatrateIncludingTransport": "Preis für 6 Tonnen",
    },
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom integrations in all tests."""
    yield


async def test_setup_creates_summary_and_supplier_sensors(hass) -> None:
    """Setting up the entry creates the expected entities."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AK Pellets Preisvergleich",
        data={},
        options={CONF_DISTRICTS: [], CONF_UPDATE_INTERVAL: 24},
    )
    entry.add_to_hass(hass)

    with patch(API_PATCH, return_value=[SUPPLIER]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED

    registry = er.async_get(hass)
    entries = [
        registry_entry
        for registry_entry in registry.entities.values()
        if registry_entry.config_entry_id == entry.entry_id
    ]
    unique_ids = {registry_entry.unique_id for registry_entry in entries}
    # 8 summary sensors + 3 sensors per supplier, two of which are disabled.
    assert len(unique_ids) == 11
    assert "summary_cheapest_price_per_ton" in unique_ids
    assert "supplier-1_price_per_ton" in unique_ids

    cheapest_id = registry.async_get_entity_id(
        "sensor", DOMAIN, "summary_cheapest_price_per_ton"
    )
    assert cheapest_id is not None
    cheapest = hass.states.get(cheapest_id)
    assert cheapest is not None
    assert cheapest.state == "419.0"
    assert cheapest.attributes["supplier"] == "Test Pellets GmbH"
    assert cheapest.attributes["total_6t"] == 2569.0

    supplier_id = registry.async_get_entity_id(
        "sensor", DOMAIN, "supplier-1_price_per_ton"
    )
    assert supplier_id is not None
    supplier = hass.states.get(supplier_id)
    assert supplier is not None
    assert supplier.state == "419.0"
    assert supplier.attributes["district"] == "Linz"
    assert supplier.attributes["sacking_fee"] == 55.0


async def test_config_flow(hass) -> None:
    """The user flow creates an entry with the selected options."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    with patch(API_PATCH, return_value=[SUPPLIER]):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_DISTRICTS: ["Linz"],
                CONF_UPDATE_INTERVAL: 12,
            },
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.options[CONF_DISTRICTS] == ["Linz"]
    assert entry.options[CONF_UPDATE_INTERVAL] == 12
    assert entry.state is ConfigEntryState.LOADED


async def test_options_flow_reloads(hass) -> None:
    """Changing options updates the entry and reloads the integration."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AK Pellets Preisvergleich",
        data={},
        options={CONF_DISTRICTS: [], CONF_UPDATE_INTERVAL: 24},
    )
    entry.add_to_hass(hass)

    with patch(API_PATCH, return_value=[SUPPLIER]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "init"

        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {
                CONF_DISTRICTS: ["Wels"],
                CONF_UPDATE_INTERVAL: 48,
            },
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_DISTRICTS] == ["Wels"]
    assert entry.options[CONF_UPDATE_INTERVAL] == 48
    assert entry.state is ConfigEntryState.LOADED

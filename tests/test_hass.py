"""Home Assistant integration tests.

These tests need ``pytest-homeassistant-custom-component`` (and therefore a
full Home Assistant installation). They are skipped automatically in the
lightweight unit-test environment.
"""

from __future__ import annotations

from dataclasses import replace
from unittest.mock import patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ak_pellets.card_registration import JSModuleRegistration
from custom_components.ak_pellets.const import (
    CARD_URL,
    CARD_VERSION,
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


class FakeResources:
    """Minimal Lovelace storage resource collection."""

    loaded = True

    def __init__(self) -> None:
        self.items: list[dict[str, str]] = []
        self._next_id = 1

    def async_items(self) -> list[dict[str, str]]:
        return list(self.items)

    async def async_create_item(self, item: dict[str, str]) -> dict[str, str]:
        created = {**item, "id": str(self._next_id)}
        self._next_id += 1
        self.items.append(created)
        return created

    async def async_update_item(
        self, item_id: str, item: dict[str, str]
    ) -> dict[str, str]:
        for existing in self.items:
            if existing["id"] == item_id:
                existing.update(item)
                return existing
        raise KeyError(item_id)

    async def async_delete_item(self, item_id: str) -> None:
        self.items = [item for item in self.items if item["id"] != item_id]


class FakeLovelace:
    """Minimal Lovelace data container."""

    def __init__(self) -> None:
        self.resource_mode = "storage"
        self.resources = FakeResources()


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

    # The bundled Lovelace card reads this contract from the cheapest sensor.
    assert cheapest.attributes["ak_pellets_card"] is True
    assert cheapest.attributes["districts"] == []
    assert cheapest.attributes["supplier_count"] == 1
    assert cheapest.attributes["average_price_per_ton"] == 419.0
    assert "last_updated" in cheapest.attributes
    card_suppliers = cheapest.attributes["suppliers"]
    assert len(card_suppliers) == 1
    assert card_suppliers[0]["company"] == "Test Pellets GmbH"
    assert card_suppliers[0]["price_per_ton"] == 419.0
    assert card_suppliers[0]["total_6t"] == 2569.0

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


async def test_card_supplier_list_respects_district_filter(hass) -> None:
    """The card list contains only suppliers in the configured districts."""
    wels_supplier = replace(
        SUPPLIER,
        uuid="supplier-2",
        company="Wels Pellets GmbH",
        district="Wels",
        prices={
            "key_pricePerTon": 500.0,
            "key_priceSacking": 60.0,
            "key_priceFlatrateIncludingTransport": 3060.0,
        },
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AK Pellets Preisvergleich",
        data={},
        options={CONF_DISTRICTS: ["Wels"], CONF_UPDATE_INTERVAL: 24},
    )
    entry.add_to_hass(hass)

    with patch(API_PATCH, return_value=[SUPPLIER, wels_supplier]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    cheapest_id = registry.async_get_entity_id(
        "sensor", DOMAIN, "summary_cheapest_price_per_ton"
    )
    assert cheapest_id is not None
    cheapest = hass.states.get(cheapest_id)
    assert cheapest is not None
    assert cheapest.state == "500.0"
    assert cheapest.attributes["districts"] == ["Wels"]
    assert cheapest.attributes["supplier_count"] == 1
    assert [item["company"] for item in cheapest.attributes["suppliers"]] == [
        "Wels Pellets GmbH"
    ]

    # Per-supplier sensors always expose every supplier, even outside the
    # district filter.
    supplier_id = registry.async_get_entity_id(
        "sensor", DOMAIN, "supplier-1_price_per_ton"
    )
    assert supplier_id is not None
    assert hass.states.get(supplier_id) is not None


async def test_card_resource_is_registered_and_removed(hass) -> None:
    """The card module is created once and removed on unregister."""
    lovelace = FakeLovelace()
    hass.data["lovelace"] = lovelace

    registration = JSModuleRegistration(hass)
    assert registration._is_storage_mode()

    await registration._async_register_module()
    versioned_url = f"{CARD_URL}?v={CARD_VERSION}"
    assert [item["url"] for item in lovelace.resources.items] == [versioned_url]

    # Registering again must update in place, not duplicate the resource.
    await registration._async_register_module()
    assert [item["url"] for item in lovelace.resources.items] == [versioned_url]

    await registration.async_unregister()
    assert lovelace.resources.items == []


async def test_entity_names_follow_german_language(hass) -> None:
    """A German Home Assistant gets German entity and device names."""
    hass.config.language = "de"

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="AK Pellets Preisvergleich",
        data={},
        options={},
    )
    entry.add_to_hass(hass)

    with patch(API_PATCH, return_value=[SUPPLIER]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    cheapest_id = registry.async_get_entity_id(
        "sensor", DOMAIN, "summary_cheapest_price_per_ton"
    )
    assert cheapest_id is not None
    assert (
        registry.async_get(cheapest_id).original_name == "Günstigster Preis pro Tonne"
    )

    supplier_id = registry.async_get_entity_id(
        "sensor", DOMAIN, "supplier-1_sacking_fee"
    )
    assert supplier_id is not None
    assert registry.async_get(supplier_id).original_name == "Abfüllpauschale"

    state = hass.states.get(cheapest_id)
    assert state is not None
    assert "Günstigster Preis pro Tonne" in state.attributes["friendly_name"]

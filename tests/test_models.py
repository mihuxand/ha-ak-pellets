"""Tests for the AK Pellets parsing and aggregation logic."""

from __future__ import annotations

from typing import Any

import pytest


def _product_node(
    *,
    uuid: str = "uuid-1",
    company: str = "Test Pellets GmbH",
    district: str = "Linz",
    prices: list[dict[str, Any]] | None = None,
    address: dict[str, Any] | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    return {
        "uuid": uuid,
        "fields": {
            "company": company,
            "district": district,
            "website": "https://example.com",
            "fax": None,
            "phone": "0732 / 12345",
            "email": None,
            "notes": notes,
            "prices": prices
            if prices is not None
            else [
                {
                    "fields": {
                        "active": True,
                        "key": "key_pricePerTon",
                        "price": 439,
                        "description": "Preis pro Tonne",
                    }
                },
                {
                    "fields": {
                        "active": True,
                        "key": "key_priceSacking",
                        "price": 48.5,
                        "description": "Abfüllpauschale",
                    }
                },
                {
                    "fields": {
                        "active": True,
                        "key": "key_priceFlatrateIncludingTransport",
                        "price": 2682.5,
                        "description": "Preis für 6 Tonnen",
                    }
                },
            ],
            "address": address
            if address is not None
            else {
                "fields": {
                    "street": "Freistädter Straße",
                    "number": "231",
                    "city": "Linz",
                    "postalcode": "4040",
                }
            },
        },
    }


def _payload(*elements: dict[str, Any]) -> dict[str, Any]:
    return {"data": {"node": {"children": {"elements": list(elements)}}}}


def test_parse_supplier(ak_modules) -> None:
    """Parsing extracts named prices and address fields."""
    supplier = ak_modules.models.parse_supplier(_product_node())

    assert supplier is not None
    assert supplier.uuid == "uuid-1"
    assert supplier.company == "Test Pellets GmbH"
    assert supplier.district == "Linz"
    assert supplier.price_per_ton == 439
    assert supplier.sacking_fee == 48.5
    assert supplier.total_6t == 2682.5
    assert supplier.address == "Freistädter Straße 231, 4040 Linz"
    assert supplier.website == "https://example.com"
    assert supplier.phone == "0732 / 12345"
    assert {price["key"] for price in supplier.price_list} == {
        "key_pricePerTon",
        "key_priceSacking",
        "key_priceFlatrateIncludingTransport",
    }


def test_parse_supplier_ignores_inactive_and_invalid_prices(ak_modules) -> None:
    """Inactive prices and non-numeric values are skipped."""
    node = _product_node(
        prices=[
            {
                "fields": {
                    "active": False,
                    "key": "key_pricePerTon",
                    "price": 999,
                    "description": "old",
                }
            },
            {
                "fields": {
                    "active": True,
                    "key": "key_priceSacking",
                    "price": "50",
                    "description": "string float",
                }
            },
            {
                "fields": {
                    "active": True,
                    "key": "key_priceFlatrateIncludingTransport",
                    "price": None,
                    "description": "missing",
                }
            },
        ]
    )

    supplier = ak_modules.models.parse_supplier(node)

    assert supplier is not None
    assert supplier.price_per_ton is None
    assert supplier.sacking_fee == 50
    assert supplier.total_6t is None


def test_parse_suppliers_skips_nodes_without_fields(ak_modules) -> None:
    """Nodes without a company or fields are ignored."""
    suppliers = ak_modules.models.parse_suppliers(
        _payload(_product_node(), {"uuid": "broken"})
    )

    assert len(suppliers) == 1
    assert suppliers[0].company == "Test Pellets GmbH"


def test_parse_suppliers_rejects_bad_shape(ak_modules) -> None:
    """An unexpected GraphQL response raises ValueError."""
    with pytest.raises(ValueError):
        ak_modules.models.parse_suppliers({"data": None})


def test_summarise_suppliers(ak_modules) -> None:
    """Summary statistics are calculated from suppliers with prices."""
    cheap = ak_modules.models.parse_supplier(
        _product_node(
            uuid="cheap",
            company="Cheap",
            prices=[
                {"fields": {"active": True, "key": "key_pricePerTon", "price": 400}},
                {
                    "fields": {
                        "active": True,
                        "key": "key_priceFlatrateIncludingTransport",
                        "price": 2400,
                    }
                },
            ],
        )
    )
    expensive = ak_modules.models.parse_supplier(
        _product_node(
            uuid="expensive",
            company="Expensive",
            prices=[
                {"fields": {"active": True, "key": "key_pricePerTon", "price": 450}},
                {
                    "fields": {
                        "active": True,
                        "key": "key_priceFlatrateIncludingTransport",
                        "price": 2700,
                    }
                },
            ],
        )
    )
    unknown = ak_modules.models.parse_supplier(
        _product_node(uuid="unknown", company="Unknown", prices=[])
    )

    summary = ak_modules.models.summarise_suppliers([cheap, expensive, unknown])

    assert summary.total_suppliers == 3
    assert summary.suppliers_with_price == 2
    assert summary.cheapest is cheap
    assert summary.most_expensive is expensive
    assert summary.cheapest_total is cheap
    assert summary.average_price_per_ton == 425
    assert summary.average_total_6t == 2550


def test_summarise_empty(ak_modules) -> None:
    """An empty list produces a neutral summary."""
    summary = ak_modules.models.summarise_suppliers([])

    assert summary.total_suppliers == 0
    assert summary.suppliers_with_price == 0
    assert summary.cheapest is None
    assert summary.most_expensive is None
    assert summary.cheapest_total is None
    assert summary.average_price_per_ton is None
    assert summary.average_total_6t is None

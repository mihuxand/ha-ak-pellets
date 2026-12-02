"""Data models and parsing helpers for the AK Pellets integration.

This module intentionally has no Home Assistant imports so that the parsing
logic can be unit tested independently.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .const import PRICE_KEY_PER_TON, PRICE_KEY_SACKING, PRICE_KEY_TOTAL


def _as_float(value: Any) -> float | None:
    """Return *value* as a float, or None if it is not a usable number."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_str(value: Any) -> str | None:
    """Return a stripped string, or None for empty/non-string values."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None


@dataclass(frozen=True, slots=True)
class PelletSupplier:
    """A single pellet supplier and its published prices."""

    uuid: str
    company: str
    district: str | None
    street: str | None
    number: str | None
    postal_code: str | None
    city: str | None
    phone: str | None
    website: str | None
    notes: str | None
    prices: Mapping[str, float]
    price_descriptions: Mapping[str, str]

    @property
    def price_per_ton(self) -> float | None:
        """Price per tonne when ordering 6 tonnes, including VAT."""
        return self.prices.get(PRICE_KEY_PER_TON)

    @property
    def sacking_fee(self) -> float | None:
        """One-off filling fee (Abfüllpauschale) per delivery."""
        return self.prices.get(PRICE_KEY_SACKING)

    @property
    def total_6t(self) -> float | None:
        """Price for 6 tonnes including transport and filling fee."""
        return self.prices.get(PRICE_KEY_TOTAL)

    @property
    def address(self) -> str | None:
        """Formatted postal address."""
        street_line = " ".join(part for part in (self.street, self.number) if part)
        city_line = " ".join(part for part in (self.postal_code, self.city) if part)
        return ", ".join(part for part in (street_line, city_line) if part) or None

    @property
    def price_list(self) -> list[dict[str, Any]]:
        """All published prices as a JSON-serialisable list."""
        return [
            {
                "key": key,
                "price": price,
                "description": self.price_descriptions.get(key, key),
            }
            for key, price in self.prices.items()
        ]

    def as_dict(self) -> dict[str, Any]:
        """Return the supplier as a JSON-serialisable dictionary."""
        return {
            "uuid": self.uuid,
            "company": self.company,
            "district": self.district,
            "address": self.address,
            "phone": self.phone,
            "website": self.website,
            "notes": self.notes,
            "price_per_ton": self.price_per_ton,
            "sacking_fee": self.sacking_fee,
            "total_6t": self.total_6t,
            "prices": self.price_list,
        }


def parse_supplier(node: Mapping[str, Any]) -> PelletSupplier | None:
    """Parse a Gentics Mesh product node into a :class:`PelletSupplier`."""
    fields = node.get("fields")
    if not isinstance(fields, Mapping):
        return None

    uuid = _as_str(node.get("uuid"))
    company = _as_str(fields.get("company"))
    if uuid is None or company is None:
        return None

    prices: dict[str, float] = {}
    descriptions: dict[str, str] = {}
    raw_prices = fields.get("prices")
    if isinstance(raw_prices, list):
        for item in raw_prices:
            if not isinstance(item, Mapping):
                continue
            price_fields = item.get("fields")
            if not isinstance(price_fields, Mapping):
                continue
            # Inactive/outdated prices are still published by the CMS but must
            # not be used.
            if price_fields.get("active") is False:
                continue
            key = price_fields.get("key")
            price = _as_float(price_fields.get("price"))
            if not isinstance(key, str) or price is None:
                continue
            prices[key] = price
            description = _as_str(price_fields.get("description"))
            if description is not None:
                descriptions[key] = description

    address = fields.get("address")
    address_fields = address.get("fields") if isinstance(address, Mapping) else None
    if not isinstance(address_fields, Mapping):
        address_fields = {}

    return PelletSupplier(
        uuid=uuid,
        company=company,
        district=_as_str(fields.get("district")),
        street=_as_str(address_fields.get("street")),
        number=_as_str(address_fields.get("number")),
        postal_code=_as_str(address_fields.get("postalcode")),
        city=_as_str(address_fields.get("city")),
        phone=_as_str(fields.get("phone")),
        website=_as_str(fields.get("website")),
        notes=_as_str(fields.get("notes")),
        prices=prices,
        price_descriptions=descriptions,
    )


def parse_suppliers(payload: Mapping[str, Any]) -> list[PelletSupplier]:
    """Parse a GraphQL products response into suppliers.

    Raises:
        ValueError: If the response does not have the expected shape.
    """
    try:
        elements = payload["data"]["node"]["children"]["elements"]
    except (KeyError, TypeError) as err:
        raise ValueError("Unexpected GraphQL response structure") from err

    if not isinstance(elements, list):
        raise TypeError("Unexpected GraphQL response structure")

    suppliers: list[PelletSupplier] = []
    for node in elements:
        if not isinstance(node, Mapping):
            continue
        supplier = parse_supplier(node)
        if supplier is not None:
            suppliers.append(supplier)
    return suppliers


@dataclass(frozen=True, slots=True)
class PelletPriceSummary:
    """Aggregated prices across the selected suppliers."""

    total_suppliers: int
    suppliers_with_price: int
    cheapest: PelletSupplier | None
    most_expensive: PelletSupplier | None
    cheapest_total: PelletSupplier | None
    average_price_per_ton: float | None
    average_total_6t: float | None


def summarise_suppliers(suppliers: Sequence[PelletSupplier]) -> PelletPriceSummary:
    """Build aggregate statistics for the given suppliers."""
    priced = [supplier for supplier in suppliers if supplier.price_per_ton is not None]
    total_priced = [supplier for supplier in priced if supplier.total_6t is not None]

    cheapest = (
        min(priced, key=lambda supplier: supplier.price_per_ton) if priced else None
    )
    most_expensive = (
        max(priced, key=lambda supplier: supplier.price_per_ton) if priced else None
    )
    cheapest_total = (
        min(total_priced, key=lambda supplier: supplier.total_6t)
        if total_priced
        else None
    )

    average_price_per_ton = (
        round(sum(supplier.price_per_ton for supplier in priced) / len(priced), 2)
        if priced
        else None
    )
    average_total_6t = (
        round(
            sum(supplier.total_6t for supplier in total_priced) / len(total_priced), 2
        )
        if total_priced
        else None
    )

    return PelletPriceSummary(
        total_suppliers=len(suppliers),
        suppliers_with_price=len(priced),
        cheapest=cheapest,
        most_expensive=most_expensive,
        cheapest_total=cheapest_total,
        average_price_per_ton=average_price_per_ton,
        average_total_6t=average_total_6t,
    )

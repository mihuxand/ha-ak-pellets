"""Tests for the AK Pellets GraphQL client."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Self

import pytest


class FakeResponse:
    """Minimal aiohttp response double."""

    def __init__(self, payload: Any, status: int = 200) -> None:
        self._payload = payload
        self.status = status

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> bool:
        return False

    async def json(self, content_type: str | None = None) -> Any:
        return self._payload

    async def text(self) -> str:
        return json.dumps(self._payload)


class FakeSession:
    """Minimal aiohttp session double returning queued payloads."""

    def __init__(self, *payloads: Any, status: int = 200) -> None:
        self._payloads = list(payloads)
        self._status = status
        self.requests: list[dict[str, Any]] = []

    def post(self, url: str, *, json: dict[str, Any], timeout: Any) -> FakeResponse:
        self.requests.append({"url": url, **json})
        return FakeResponse(self._payloads.pop(0), status=self._status)


def _category_payload(slug: str, uuid: str) -> dict[str, Any]:
    return {
        "data": {
            "rootNode": {
                "children": {"elements": [{"uuid": uuid, "fields": {"slug": slug}}]}
            },
            "node": {
                "children": {"elements": [{"uuid": uuid, "fields": {"slug": slug}}]}
            },
        }
    }


def _product_payload(company: str = "Test Pellets") -> dict[str, Any]:
    return {
        "data": {
            "node": {
                "children": {
                    "elements": [
                        {
                            "uuid": "supplier-1",
                            "fields": {
                                "company": company,
                                "district": "Linz",
                                "prices": [
                                    {
                                        "fields": {
                                            "active": True,
                                            "key": "key_pricePerTon",
                                            "price": 439,
                                        }
                                    }
                                ],
                            },
                        }
                    ]
                }
            }
        }
    }


def test_discovery_and_fetch(ak_modules) -> None:
    """The category is discovered by slug and then cached."""
    session = FakeSession(
        _category_payload("preisvergleich", "cat-1"),
        _category_payload("brennstoffe", "cat-2"),
        _category_payload("pellets_lose", "cat-3"),
        _product_payload("First"),
        _product_payload("Second"),
    )
    api = ak_modules.api.AkPelletsApi(session)

    first = asyncio.run(api.async_get_suppliers())
    second = asyncio.run(api.async_get_suppliers())

    assert [supplier.company for supplier in first] == ["First"]
    assert [supplier.company for supplier in second] == ["Second"]
    assert len(session.requests) == 5
    assert "PelletSuppliers" in session.requests[3]["query"]
    assert "PelletSuppliers" in session.requests[4]["query"]


def test_unknown_category_raises(ak_modules) -> None:
    """A missing category produces a clear error."""
    session = FakeSession({"data": {"rootNode": {"children": {"elements": []}}}})
    api = ak_modules.api.AkPelletsApi(session)

    with pytest.raises(ak_modules.api.AkPelletsApiError, match="Could not find"):
        asyncio.run(api.async_get_suppliers())


def test_graphql_errors_raise(ak_modules) -> None:
    """GraphQL errors are surfaced as API errors."""
    session = FakeSession({"errors": [{"message": "boom"}]})
    api = ak_modules.api.AkPelletsApi(session)

    with pytest.raises(ak_modules.api.AkPelletsApiError, match="GraphQL error"):
        asyncio.run(api.async_get_suppliers())


def test_http_error_raises(ak_modules) -> None:
    """Non-200 responses are surfaced as API errors."""
    session = FakeSession({"detail": "nope"}, status=503)
    api = ak_modules.api.AkPelletsApi(session)

    with pytest.raises(ak_modules.api.AkPelletsApiError, match="HTTP 503"):
        asyncio.run(api.async_get_suppliers())


def test_empty_product_list_raises_and_resets_cache(ak_modules) -> None:
    """An empty product response is treated as an error and clears the cache."""
    session = FakeSession(
        _category_payload("preisvergleich", "cat-1"),
        _category_payload("brennstoffe", "cat-2"),
        _category_payload("pellets_lose", "cat-3"),
        {"data": {"node": {"children": {"elements": []}}}},
    )
    api = ak_modules.api.AkPelletsApi(session)

    with pytest.raises(ak_modules.api.AkPelletsApiError, match="no suppliers"):
        asyncio.run(api.async_get_suppliers())

    assert api._category_uuid is None

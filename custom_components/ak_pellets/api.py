"""Client for the Arbeiterkammer comparison portal GraphQL API."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from typing import Any

import aiohttp

from .const import (
    API_GRAPHQL_URL,
    API_LANGUAGE,
    API_TIMEOUT,
    CATEGORY_PATH,
)
from .models import PelletSupplier, parse_suppliers

_LOGGER = logging.getLogger(__name__)

ROOT_CATEGORIES_QUERY = """
query RootCategories($lang: [String]) {
  rootNode(lang: $lang) {
    children(
      filter: {schema: {is: preisvergleich_structural_folder}}
      perPage: 1000
      version: published
      lang: $lang
    ) {
      elements {
        uuid
        ... on preisvergleich_structural_folder {
          fields {
            name
            slug
          }
        }
      }
    }
  }
}
"""

CHILD_CATEGORIES_QUERY = """
query ChildCategories($uuid: String, $lang: [String]) {
  node(uuid: $uuid, lang: $lang) {
    children(
      filter: {schema: {is: preisvergleich_structural_folder}}
      perPage: 1000
      version: published
      lang: $lang
    ) {
      elements {
        uuid
        ... on preisvergleich_structural_folder {
          fields {
            name
            slug
          }
        }
      }
    }
  }
}
"""

PRODUCTS_QUERY = """
query PelletSuppliers($uuid: String, $lang: [String]) {
  node(uuid: $uuid, lang: $lang) {
    uuid
    ... on preisvergleich_structural_folder {
      fields {
        name
        description
      }
      children(
        filter: {schema: {is: preisvergleich_product}}
        perPage: 1000
        version: published
        lang: $lang
      ) {
        elements {
          uuid
          ... on preisvergleich_product {
            fields {
              company
              district
              website
              fax
              phone
              email
              notes
              prices {
                ... on preisvergleich_product_price {
                  fields {
                    active
                    key
                    price
                    description
                  }
                }
              }
              address {
                ... on preisvergleich_address {
                  fields {
                    street
                    number
                    city
                    postalcode
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""


class AkPelletsApiError(Exception):
    """Base exception for API errors."""


class AkPelletsConnectionError(AkPelletsApiError):
    """Raised when the API cannot be reached."""


class AkPelletsApi:
    """Small async client for the AK comparison portal."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Initialise the client."""
        self._session = session
        self._category_uuid: str | None = None

    async def async_get_suppliers(self) -> list[PelletSupplier]:
        """Return all loose-pellet suppliers and their prices."""
        category_uuid = self._category_uuid or await self._async_discover_category()

        payload = await self._async_graphql(
            PRODUCTS_QUERY,
            {"uuid": category_uuid, "lang": [API_LANGUAGE]},
        )
        try:
            suppliers = parse_suppliers(payload)
        except (TypeError, ValueError) as err:
            raise AkPelletsApiError(str(err)) from err

        if not suppliers:
            # Do not keep a possibly stale category UUID around.
            self._category_uuid = None
            raise AkPelletsApiError("The comparison portal returned no suppliers")

        return suppliers

    async def _async_discover_category(self) -> str:
        """Find the pellets category UUID by walking the navigation tree."""
        parent_uuid: str | None = None
        for slug in CATEGORY_PATH:
            parent_uuid = await self._async_find_child(parent_uuid, slug)
            if parent_uuid is None:
                raise AkPelletsApiError(
                    f"Could not find category {slug!r} in the comparison portal"
                )

        _LOGGER.debug("Discovered pellets category UUID %s", parent_uuid)
        self._category_uuid = parent_uuid
        return parent_uuid

    async def _async_find_child(self, parent_uuid: str | None, slug: str) -> str | None:
        """Return the UUID of the child category with the given slug."""
        if parent_uuid is None:
            payload = await self._async_graphql(
                ROOT_CATEGORIES_QUERY, {"lang": [API_LANGUAGE]}
            )
            elements = self._extract_elements(payload, root=True)
        else:
            payload = await self._async_graphql(
                CHILD_CATEGORIES_QUERY,
                {"uuid": parent_uuid, "lang": [API_LANGUAGE]},
            )
            elements = self._extract_elements(payload, root=False)

        for element in elements:
            if not isinstance(element, Mapping):
                continue
            fields = element.get("fields")
            if not isinstance(fields, Mapping):
                continue
            element_slug = fields.get("slug")
            if (
                isinstance(element_slug, str)
                and element_slug.casefold() == slug.casefold()
            ):
                uuid = element.get("uuid")
                if isinstance(uuid, str):
                    return uuid
        return None

    @staticmethod
    def _extract_elements(payload: Mapping[str, Any], *, root: bool) -> list[Any]:
        """Safely extract navigation elements from a GraphQL response."""
        try:
            if root:
                elements = payload["data"]["rootNode"]["children"]["elements"]
            else:
                elements = payload["data"]["node"]["children"]["elements"]
        except (KeyError, TypeError):
            return []
        return elements if isinstance(elements, list) else []

    async def _async_graphql(
        self, query: str, variables: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        """Execute a GraphQL query and return the response payload."""
        try:
            async with self._session.post(
                API_GRAPHQL_URL,
                json={"query": query, "variables": variables},
                timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
            ) as response:
                if response.status != 200:
                    body = await response.text()
                    raise AkPelletsApiError(
                        f"Comparison portal returned HTTP {response.status}: "
                        f"{body[:200]}"
                    )
                payload = await response.json(content_type=None)
        except AkPelletsApiError:
            raise
        except (TimeoutError, aiohttp.ClientError) as err:
            raise AkPelletsConnectionError(
                f"Error communicating with the comparison portal: {err}"
            ) from err
        except (json.JSONDecodeError, ValueError) as err:
            raise AkPelletsApiError("Comparison portal returned invalid JSON") from err

        if not isinstance(payload, Mapping):
            raise AkPelletsApiError("Comparison portal returned an invalid response")

        errors = payload.get("errors")
        if errors:
            raise AkPelletsApiError(f"Comparison portal GraphQL error: {errors}")

        return payload

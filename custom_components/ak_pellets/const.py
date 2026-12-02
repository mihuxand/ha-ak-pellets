"""Constants for the AK Pellets Preisvergleich integration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

DOMAIN: Final = "ak_pellets"
NAME: Final = "AK Pellets Preisvergleich"
MANUFACTURER: Final = "Arbeiterkammer Oberösterreich"

# The AK deep link is advertised as
# https://vergleichsportal.arbeiterkammer.at/preisvergleich/brennstoffe/pellets_lose
# but the server currently returns 404 for it, so point users at the working
# portal root and the information page instead.
CONFIGURATION_URL: Final = "https://vergleichsportal.arbeiterkammer.at/"
INFO_URL: Final = (
    "https://ooe.arbeiterkammer.at/service/testsundpreisvergleiche/"
    "preisvergleiche/Pellets.html"
)

API_BASE_URL: Final = "https://vergleichsportal-mesh.arbeiterkammer.at"
API_PROJECT: Final = "Preisvergleich"
API_GRAPHQL_URL: Final = f"{API_BASE_URL}/api/v2/{API_PROJECT}/graphql"
API_LANGUAGE: Final = "de"
API_TIMEOUT: Final = 30

# Navigation path of the category inside the Gentics Mesh CMS. The UUID of the
# category is discovered at runtime so that it survives CMS changes.
CATEGORY_PATH: Final = ("preisvergleich", "brennstoffe", "pellets_lose")

CONF_DISTRICTS: Final = "districts"
CONF_UPDATE_INTERVAL: Final = "update_interval_hours"

DEFAULT_UPDATE_INTERVAL: Final = 24
MIN_UPDATE_INTERVAL: Final = 1
MAX_UPDATE_INTERVAL: Final = 168

DISTRICTS: Final = [
    "Braunau",
    "Eferding",
    "Freistadt",
    "Gmunden",
    "Grieskirchen",
    "Kirchdorf",
    "Linz",
    "Linz-Land",
    "Perg",
    "Ried",
    "Rohrbach",
    "Schärding",
    "Steyr-Land",
    "Urfahr-Umgebung",
    "Vöcklabruck",
    "Wels",
    "Wels-Land",
]

PRICE_KEY_PER_TON: Final = "key_pricePerTon"
PRICE_KEY_SACKING: Final = "key_priceSacking"
PRICE_KEY_TOTAL: Final = "key_priceFlatrateIncludingTransport"

# The integration ships a Lovelace card. It is served from a static path and
# registered as a frontend module for storage-mode dashboards.
INTEGRATION_VERSION: Final = json.loads(
    (Path(__file__).parent / "manifest.json").read_text(encoding="utf-8")
)["version"]
CARD_VERSION: Final = INTEGRATION_VERSION
CARD_URL_BASE: Final = "/ak_pellets"
CARD_FILENAME: Final = "ak-pellets-card.js"
CARD_URL: Final = f"{CARD_URL_BASE}/{CARD_FILENAME}"

"""Checks for the bundled Lovelace card and HACS metadata."""

from __future__ import annotations

import json

from conftest import PACKAGE_DIR


def test_card_asset_is_present() -> None:
    """The integration ships the card module at the expected path."""
    card = PACKAGE_DIR / "www" / "ak-pellets-card.js"
    assert card.is_file()

    source = card.read_text(encoding="utf-8")
    assert "customElements.define(CARD_TYPE, AkPelletsCard)" in source
    assert "ak_pellets_card" in source
    assert "suppliers" in source


def test_manifest_has_card_dependencies(ak_modules) -> None:
    """The card registration relies on the frontend integrations."""
    manifest = json.loads((PACKAGE_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == ak_modules.const.INTEGRATION_VERSION
    assert {"frontend", "http", "lovelace"} <= set(manifest["after_dependencies"])
    assert ak_modules.const.CARD_FILENAME == "ak-pellets-card.js"
    assert ak_modules.const.CARD_URL.endswith(f"/{ak_modules.const.CARD_FILENAME}")

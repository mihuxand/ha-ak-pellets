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


def _flatten(value: object, prefix: str = "") -> set[str]:
    """Return the dotted paths of all leaves in a nested mapping."""
    if not isinstance(value, dict):
        return {prefix}
    paths: set[str] = set()
    for key, child in value.items():
        child_prefix = f"{prefix}.{key}" if prefix else key
        paths |= _flatten(child, child_prefix)
    return paths


def test_translations_are_complete() -> None:
    """English and German cover every string exposed by the integration."""
    strings = json.loads((PACKAGE_DIR / "strings.json").read_text(encoding="utf-8"))
    expected = _flatten(strings)

    for language in ("de", "en"):
        translation = json.loads(
            (PACKAGE_DIR / "translations" / f"{language}.json").read_text(
                encoding="utf-8"
            )
        )
        assert _flatten(translation) == expected, language


def test_german_translations_are_present() -> None:
    """The German files actually contain German, not English placeholders."""
    german = json.loads(
        (PACKAGE_DIR / "translations" / "de.json").read_text(encoding="utf-8")
    )

    assert german["config"]["step"]["user"]["title"] == "AK Pellets Preisvergleich"
    assert "Bezirke" in german["config"]["step"]["user"]["data"]["districts"]
    assert (
        german["entity"]["sensor"]["cheapest_price_per_ton"]["name"]
        == "Günstigster Preis pro Tonne"
    )
    assert german["entity"]["sensor"]["sacking_fee"]["name"] == "Abfüllpauschale"
    assert german["entity"]["sensor"]["last_updated"]["name"] == "Zuletzt aktualisiert"


def test_card_is_german_aware() -> None:
    """The card ships German strings and detects the HA language."""
    source = (PACKAGE_DIR / "www" / "ak-pellets-card.js").read_text(encoding="utf-8")

    assert "Pellets (lose)" in source
    assert "Günstigster" in source
    assert "Abfüllpauschale" in source
    assert "Datenquelle: Arbeiterkammer Oberösterreich" in source
    assert "hass?.locale?.language" in source
    assert "hass?.language" in source
    assert "document.documentElement?.lang" in source
    assert "pickerLanguage" in source

/**
 * AK Pellets Preisvergleich – Lovelace card
 *
 * A dependency-free custom card that reads the supplier list from the
 * integration's cheapest summary sensor. The integration registers this
 * module automatically on storage-mode dashboards.
 */

const CARD_TYPE = "ak-pellets-card";
const EDITOR_TYPE = "ak-pellets-card-editor";
const DOCS_URL = "https://github.com/mihuxand/ha-ak-pellets";

const CARD_VERSION = (() => {
  try {
    return new URL(import.meta.url).searchParams.get("v") || "";
  } catch (_err) {
    return "";
  }
})();

const STRINGS = {
  de: {
    eyebrow: "Arbeiterkammer Oberösterreich",
    title: "Pellets (lose)",
    cheapest: "Günstigster",
    average: "Ø",
    supplier: "Lieferant",
    suppliers: "Lieferanten",
    allDistricts: "Alle Bezirke",
    perTon: "/t",
    fee: "Abfüllpauschale",
    total: "6 t gesamt",
    updated: "Stand",
    empty: "Keine Lieferanten mit Preis gefunden.",
    missingEntity:
      "Kein AK-Pellets-Sensor gefunden. Bitte die Integration einrichten oder in der Karte einen Sensor auswählen.",
    unavailable: "Der Sensor ist derzeit nicht verfügbar.",
    loading: "Wird geladen …",
    source: "Datenquelle: Arbeiterkammer Oberösterreich",
    portal: "Zum Portal",
    address: "Adresse",
    phone: "Anrufen",
    website: "Website öffnen",
    editorTitle: "AK Pellets Karte",
    entity: "Sensor",
    entityHelper: "Sensor mit der Lieferantenliste",
    autoDetect: "Automatisch erkennen",
    cardTitle: "Titel",
    cardTitleHelper: "Leer lassen für „Pellets (lose)“",
    count: "Anzahl Lieferanten",
    sectionLook: "Darstellung",
    showHeader: "Kopfbereich anzeigen",
    showStats: "Statistiken anzeigen",
    showFooter: "Quellenangabe anzeigen",
    showAddress: "Adresse anzeigen",
    showFee: "Abfüllpauschale anzeigen",
    showTotal: "6-t-Gesamtpreis anzeigen",
    showContact: "Kontakt anzeigen",
    showRank: "Platzierung anzeigen",
    compact: "Kompakte Darstellung",
    pickerDescription:
      "Zeigt die günstigsten Lieferanten für lose Pellets aus dem Preisvergleich der Arbeiterkammer Oberösterreich.",
  },
  en: {
    eyebrow: "Arbeiterkammer Upper Austria",
    title: "Pellets (loose)",
    cheapest: "Cheapest",
    average: "Avg.",
    supplier: "supplier",
    suppliers: "suppliers",
    allDistricts: "All districts",
    perTon: "/t",
    fee: "Filling fee",
    total: "6 t total",
    updated: "Updated",
    empty: "No suppliers with a price found.",
    missingEntity:
      "No AK pellets sensor found. Set up the integration or select a sensor in this card.",
    unavailable: "The sensor is currently unavailable.",
    loading: "Loading …",
    source: "Source: Arbeiterkammer Upper Austria",
    portal: "Open portal",
    address: "Address",
    phone: "Call",
    website: "Open website",
    editorTitle: "AK Pellets card",
    entity: "Sensor",
    entityHelper: "Sensor carrying the supplier list",
    autoDetect: "Detect automatically",
    cardTitle: "Title",
    cardTitleHelper: "Leave empty for “Pellets (loose)”",
    count: "Number of suppliers",
    sectionLook: "Appearance",
    showHeader: "Show header",
    showStats: "Show statistics",
    showFooter: "Show attribution",
    showAddress: "Show address",
    showFee: "Show filling fee",
    showTotal: "Show 6 t total",
    showContact: "Show contact links",
    showRank: "Show rank",
    compact: "Compact layout",
    pickerDescription:
      "Shows the cheapest loose pellet suppliers from the Arbeiterkammer Upper Austria comparison portal.",
  },
};

const HTML_ESCAPES = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => HTML_ESCAPES[char]);
}

function firstLanguageTag(...candidates) {
  for (const candidate of candidates) {
    const value = String(candidate ?? "")
      .trim()
      .toLowerCase();
    if (value) return value;
  }
  return "";
}

function normalizeLanguage(hass) {
  // ``hass.locale.language`` is the display language in recent HA versions;
  // ``hass.language`` is kept as a fallback for older frontends. The document
  // and navigator checks cover the editor, which can render before a hass
  // object is assigned.
  const tag = firstLanguageTag(
    hass?.locale?.language,
    hass?.language,
    typeof document !== "undefined" ? document.documentElement?.lang : "",
    typeof navigator !== "undefined" ? navigator.language : "",
    "de",
  );
  return tag.split("-")[0] || "de";
}

function pickerLanguage() {
  // The card picker is rendered by the frontend before a hass object exists,
  // so fall back to the document language set by Home Assistant.
  const tag = firstLanguageTag(
    typeof document !== "undefined" ? document.documentElement?.lang : "",
    typeof navigator !== "undefined" ? navigator.language : "",
    "de",
  );
  return tag.startsWith("de") ? "de" : "en";
}

function translation(language, key) {
  // Home Assistant falls back to English for unsupported languages; mirror
  // that here while keeping German as the default when no language is known.
  const table = STRINGS[language] || STRINGS.en;
  return table[key] ?? STRINGS.en[key] ?? key;
}

function normalizeConfig(config) {
  const normalized = { ...(config || {}) };
  const parsed = Number.parseInt(normalized.max_suppliers, 10);
  normalized.max_suppliers = Number.isFinite(parsed)
    ? Math.min(40, Math.max(1, parsed))
    : 5;
  return normalized;
}

function formatCurrency(value, language) {
  const number = Number(value);
  if (value === null || value === undefined || !Number.isFinite(number)) {
    return "–";
  }
  try {
    return new Intl.NumberFormat(language, {
      style: "currency",
      currency: "EUR",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(number);
  } catch (_err) {
    return `${number.toFixed(2)} €`;
  }
}

function formatDate(value, language) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  try {
    return date.toLocaleDateString(language, {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  } catch (_err) {
    return date.toLocaleDateString();
  }
}

function safeUrl(value) {
  if (typeof value !== "string" || !value.trim()) return null;
  try {
    const parsed = new URL(value, window.location.origin);
    return ["http:", "https:"].includes(parsed.protocol) ? parsed.href : null;
  } catch (_err) {
    return null;
  }
}

function phoneUrl(value) {
  if (typeof value !== "string") return null;
  const digits = value.replace(/[^\d+]/g, "");
  return digits.length >= 4 ? `tel:${digits}` : null;
}

const CARD_STYLES = `
  :host { display: block; }
  * { box-sizing: border-box; }
  ha-card.ak-card {
    overflow: hidden;
    border-radius: var(--ha-card-border-radius, 16px);
  }
  .ak-inner {
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 18px 18px 12px;
  }
  .header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
  }
  .titles { min-width: 0; }
  .eyebrow {
    color: var(--secondary-text-color);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }
  .title {
    margin: 3px 0 0;
    color: var(--primary-text-color);
    font-size: 20px;
    font-weight: 700;
    letter-spacing: -0.01em;
    line-height: 1.2;
  }
  .subtitle {
    margin-top: 4px;
    color: var(--secondary-text-color);
    font-size: 13px;
  }
  .hero {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    flex-shrink: 0;
    gap: 1px;
    text-align: right;
  }
  .hero-label {
    color: var(--secondary-text-color);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  .hero-price {
    color: var(--primary-color);
    font-size: 27px;
    font-weight: 800;
    letter-spacing: -0.02em;
    line-height: 1.1;
    white-space: nowrap;
  }
  .hero-price .unit {
    margin-left: 2px;
    color: var(--secondary-text-color);
    font-size: 14px;
    font-weight: 600;
  }
  .hero-supplier {
    max-width: 210px;
    overflow: hidden;
    color: var(--secondary-text-color);
    font-size: 12px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .stats { display: flex; flex-wrap: wrap; gap: 6px 8px; }
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 9px;
    border-radius: 999px;
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.09);
    color: var(--primary-text-color);
    font-size: 12px;
    font-weight: 500;
  }
  .chip ha-icon {
    --mdc-icon-size: 14px;
    color: var(--secondary-text-color);
  }
  .list {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .supplier {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 10px;
    padding: 10px 12px;
    border: 1px solid transparent;
    border-radius: 12px;
    background: var(--secondary-background-color, rgba(0, 0, 0, 0.03));
    transition:
      transform 0.15s ease,
      background 0.15s ease,
      border-color 0.15s ease;
  }
  .supplier.no-rank { grid-template-columns: minmax(0, 1fr) auto; }
  .supplier:hover {
    transform: translateY(-1px);
    border-color: var(--divider-color, rgba(0, 0, 0, 0.12));
    background: var(--card-background-color, #fff);
  }
  .supplier.is-cheapest {
    border-color: rgba(var(--rgb-primary-color, 3, 169, 244), 0.28);
    background: linear-gradient(
      135deg,
      rgba(var(--rgb-primary-color, 3, 169, 244), 0.14),
      rgba(var(--rgb-primary-color, 3, 169, 244), 0.03)
    );
  }
  .rank {
    display: grid;
    place-items: center;
    flex-shrink: 0;
    width: 30px;
    height: 30px;
    border-radius: 50%;
    background: var(--divider-color, rgba(0, 0, 0, 0.08));
    color: var(--secondary-text-color);
    font-size: 13px;
    font-weight: 800;
  }
  .rank.r1 {
    background: linear-gradient(135deg, #f7c948, #e0a800);
    box-shadow: 0 2px 6px rgba(224, 168, 0, 0.35);
    color: #3a2a00;
  }
  .rank.r2 {
    background: linear-gradient(135deg, #d7dde3, #aeb6bf);
    color: #2b3036;
  }
  .rank.r3 {
    background: linear-gradient(135deg, #e2a06a, #bf7a45);
    color: #3a1f0a;
  }
  .supplier-main {
    display: flex;
    flex-direction: column;
    min-width: 0;
    gap: 2px;
  }
  .supplier-name {
    overflow: hidden;
    color: var(--primary-text-color);
    font-size: 14px;
    font-weight: 650;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .supplier-meta {
    overflow: hidden;
    color: var(--secondary-text-color);
    font-size: 12px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .supplier-meta ha-icon {
    --mdc-icon-size: 13px;
    margin-right: 2px;
    vertical-align: -2px;
  }
  .supplier-details {
    display: flex;
    flex-wrap: wrap;
    gap: 2px 10px;
    color: var(--secondary-text-color);
    font-size: 11.5px;
  }
  .supplier-details .detail {
    display: inline-flex;
    align-items: center;
    gap: 3px;
  }
  .supplier-details ha-icon { --mdc-icon-size: 13px; }
  .side {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    flex-shrink: 0;
    gap: 4px;
  }
  .price {
    color: var(--primary-text-color);
    font-size: 17px;
    font-variant-numeric: tabular-nums;
    font-weight: 800;
    white-space: nowrap;
  }
  .supplier.is-cheapest .price { color: var(--primary-color); }
  .price .unit {
    margin-left: 1px;
    color: var(--secondary-text-color);
    font-size: 11px;
    font-weight: 600;
  }
  .contact { display: flex; gap: 6px; }
  .contact a {
    display: inline-flex;
    padding: 2px;
    border-radius: 6px;
    color: var(--secondary-text-color);
  }
  .contact a:hover {
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12);
    color: var(--primary-color);
  }
  .contact ha-icon { --mdc-icon-size: 16px; }
  .footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding-top: 8px;
    border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.08));
    color: var(--secondary-text-color);
    font-size: 11px;
  }
  .footer a { color: var(--secondary-text-color); }
  .empty,
  .error { padding: 18px; text-align: center; }
  .error { text-align: left; }
  .error h3 {
    margin: 0 0 4px;
    color: var(--primary-text-color);
    font-size: 15px;
  }
  .error p,
  .empty {
    margin: 0;
    color: var(--secondary-text-color);
    font-size: 13px;
  }
  .compact .ak-inner { gap: 10px; padding: 14px; }
  .compact .supplier { padding: 8px 10px; }
  .compact .supplier-details { display: none; }
  @media (prefers-reduced-motion: reduce) {
    .supplier { transition: none; }
    .supplier:hover { transform: none; }
  }
  @media (max-width: 420px) {
    .header { flex-direction: column; }
    .hero { align-items: flex-start; text-align: left; }
    .supplier { grid-template-columns: auto minmax(0, 1fr); }
    .supplier.no-rank { grid-template-columns: minmax(0, 1fr); }
    .side {
      grid-column: 1 / -1;
      flex-direction: row;
      align-items: center;
      justify-content: space-between;
      padding-left: 40px;
    }
    .supplier.no-rank .side { padding-left: 0; }
  }
`;

const EDITOR_STYLES = `
  :host { display: block; }
  * { box-sizing: border-box; }
  .editor { display: flex; flex-direction: column; gap: 14px; padding: 4px; }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .field { display: flex; flex-direction: column; gap: 4px; }
  .field label {
    color: var(--primary-text-color);
    font-size: 12px;
    font-weight: 600;
  }
  .field .hint {
    color: var(--secondary-text-color);
    font-size: 11px;
  }
  input[type="text"],
  input[type="number"],
  select {
    width: 100%;
    padding: 8px 10px;
    border: 1px solid var(--divider-color, #ccc);
    border-radius: 8px;
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color);
    font: inherit;
  }
  input:focus,
  select:focus {
    outline: 2px solid var(--primary-color);
    outline-offset: 0;
  }
  .section-title {
    margin-top: 4px;
    color: var(--secondary-text-color);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  .switches {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 6px 16px;
  }
  .switch {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--primary-text-color);
    font-size: 13px;
  }
  .switch input {
    width: 16px;
    height: 16px;
    accent-color: var(--primary-color);
  }
  @media (max-width: 420px) {
    .row { grid-template-columns: 1fr; }
  }
`;

class AkPelletsCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = CARD_STYLES;
    this._body = document.createElement("div");
    this.shadowRoot.append(style, this._body);
    this._config = normalizeConfig({});
    this._hass = null;
    this._signature = null;
    this._rows = 5;
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TYPE);
  }

  static getStubConfig() {
    return { max_suppliers: 5 };
  }

  setConfig(config) {
    this._config = normalizeConfig(config);
    this._signature = null;
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const entityId = this._resolveEntity();
    const state = entityId ? hass.states[entityId] : undefined;
    const attributes = state?.attributes || {};
    const signature = [
      entityId || "",
      state?.state || "",
      state?.last_updated || "",
      Array.isArray(attributes.suppliers) ? attributes.suppliers.length : -1,
      this._config.max_suppliers,
      normalizeLanguage(hass),
    ].join("|");

    if (signature === this._signature) return;
    this._signature = signature;
    this._render();
  }

  getCardSize() {
    return Math.max(3, this._rows + 2);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _resolveEntity() {
    const hass = this._hass;
    if (!hass) return null;

    const configured = this._config.entity;
    if (configured && hass.states[configured]) return configured;

    for (const [entityId, state] of Object.entries(hass.states)) {
      if (state?.attributes?.ak_pellets_card === true) return entityId;
    }

    for (const [entityId, state] of Object.entries(hass.states)) {
      if (
        entityId.startsWith("sensor.") &&
        Array.isArray(state?.attributes?.suppliers) &&
        state?.attributes?.unit_of_measurement === "EUR/t"
      ) {
        return entityId;
      }
    }
    return null;
  }

  _render() {
    const hass = this._hass;
    if (!hass) {
      this._body.innerHTML = `<ha-card class="ak-card"><div class="empty">${escapeHtml(
        translation("de", "loading"),
      )}</div></ha-card>`;
      return;
    }

    const language = normalizeLanguage(hass);
    const t = (key) => translation(language, key);
    const entityId = this._resolveEntity();

    if (!entityId) {
      this._rows = 3;
      this._body.innerHTML = `<ha-card class="ak-card"><div class="error">
        <h3>${escapeHtml(t("editorTitle"))}</h3>
        <p>${escapeHtml(t("missingEntity"))}</p>
      </div></ha-card>`;
      return;
    }

    const state = hass.states[entityId];
    if (!state || state.state === "unavailable") {
      this._rows = 3;
      this._body.innerHTML = `<ha-card class="ak-card"><div class="empty">${escapeHtml(
        t("unavailable"),
      )}</div></ha-card>`;
      return;
    }

    const attributes = state.attributes || {};
    let suppliers = Array.isArray(attributes.suppliers)
      ? attributes.suppliers
          .filter(
            (supplier) =>
              supplier &&
              supplier.price_per_ton !== null &&
              supplier.price_per_ton !== undefined &&
              Number.isFinite(Number(supplier.price_per_ton)),
          )
          .slice()
          .sort(
            (left, right) =>
              Number(left.price_per_ton) - Number(right.price_per_ton) ||
              String(left.company || "").localeCompare(
                String(right.company || ""),
                language,
              ),
          )
      : [];

    if (!suppliers.length) {
      this._rows = 3;
      this._body.innerHTML = `<ha-card class="ak-card"><div class="empty">${escapeHtml(
        t("empty"),
      )}</div></ha-card>`;
      return;
    }

    const config = this._config;
    const maxSuppliers = config.max_suppliers ?? 5;
    const shown = suppliers.slice(0, maxSuppliers);
    this._rows = shown.length + 3;

    const cheapest = suppliers[0];
    const average =
      attributes.average_price_per_ton !== null &&
      attributes.average_price_per_ton !== undefined
        ? Number(attributes.average_price_per_ton)
        : suppliers.reduce(
            (sum, supplier) => sum + Number(supplier.price_per_ton),
            0,
          ) / suppliers.length;
    const districts = Array.isArray(attributes.districts)
      ? attributes.districts.filter(Boolean)
      : [];
    const districtLabel = districts.length
      ? districts.join(", ")
      : t("allDistricts");
    const supplierWord =
      suppliers.length === 1 ? t("supplier") : t("suppliers");
    const updated = attributes.last_updated || state.last_updated;
    const title = config.title || t("title");

    const header = this._renderHeader({
      config,
      t,
      title,
      districtLabel,
      suppliers,
      supplierWord,
      cheapest,
      language,
    });
    const stats = this._renderStats({
      config,
      t,
      language,
      average,
      districtLabel,
      suppliers,
      supplierWord,
      updated,
    });
    const rows = shown
      .map((supplier, index) =>
        this._renderSupplier({
          config,
          t,
          language,
          supplier,
          index,
          showRank: config.show_rank !== false,
        }),
      )
      .join("");
    const footer = this._renderFooter({ config, t });

    this._body.innerHTML = `<ha-card class="ak-card${
      config.compact ? " compact" : ""
    }">
      <div class="ak-inner">
        ${header}
        ${stats}
        <ol class="list" aria-label="${escapeHtml(
          `${shown.length} ${supplierWord}`,
        )}">${rows}</ol>
        ${footer}
      </div>
    </ha-card>`;
  }

  _renderHeader({
    config,
    t,
    title,
    districtLabel,
    suppliers,
    supplierWord,
    cheapest,
    language,
  }) {
    if (config.show_header === false) return "";
    return `<div class="header">
      <div class="titles">
        <div class="eyebrow">${escapeHtml(t("eyebrow"))}</div>
        <h2 class="title">${escapeHtml(title)}</h2>
        <div class="subtitle">${escapeHtml(
          `${districtLabel} · ${suppliers.length} ${supplierWord}`,
        )}</div>
      </div>
      <div class="hero">
        <span class="hero-label">${escapeHtml(t("cheapest"))}</span>
        <span class="hero-price">${escapeHtml(
          formatCurrency(cheapest.price_per_ton, language),
        )}<span class="unit">${escapeHtml(t("perTon"))}</span></span>
        <span class="hero-supplier">${escapeHtml(cheapest.company)}</span>
      </div>
    </div>`;
  }

  _renderStats({
    config,
    t,
    language,
    average,
    districtLabel,
    suppliers,
    supplierWord,
    updated,
  }) {
    if (config.show_stats === false) return "";
    const chips = [];
    if (Number.isFinite(average)) {
      chips.push(
        this._chip(
          "mdi:chart-line",
          `${t("average")} ${formatCurrency(average, language)}${t("perTon")}`,
        ),
      );
    }
    chips.push(this._chip("mdi:store-outline", `${suppliers.length} ${supplierWord}`));
    chips.push(this._chip("mdi:map-marker-radius", districtLabel));
    const date = formatDate(updated, language);
    if (date) {
      chips.push(this._chip("mdi:clock-outline", `${t("updated")} ${date}`));
    }
    return `<div class="stats">${chips.join("")}</div>`;
  }

  _chip(icon, label) {
    return `<span class="chip"><ha-icon icon="${escapeHtml(
      icon,
    )}"></ha-icon>${escapeHtml(label)}</span>`;
  }

  _renderSupplier({ config, t, language, supplier, index, showRank }) {
    const rank = index + 1;
    const rankClass = rank <= 3 ? ` r${rank}` : "";
    const isCheapest = index === 0;
    const name = escapeHtml(supplier.company || "–");
    const district = supplier.district
      ? `<ha-icon icon="mdi:map-marker"></ha-icon>${escapeHtml(
          supplier.district,
        )}`
      : "";
    const address =
      config.show_address !== false && supplier.address
        ? escapeHtml(supplier.address)
        : "";
    const metaParts = [district, address].filter(Boolean);
    const meta = metaParts.join(
      `<span class="dot"> · </span>`,
    );

    const details = [];
    if (config.show_fee !== false && supplier.sacking_fee != null) {
      details.push(
        `<span class="detail"><ha-icon icon="mdi:bag-personal-outline"></ha-icon>${escapeHtml(
          `${t("fee")} ${formatCurrency(supplier.sacking_fee, language)}`,
        )}</span>`,
      );
    }
    if (config.show_total !== false && supplier.total_6t != null) {
      details.push(
        `<span class="detail"><ha-icon icon="mdi:package-variant-closed"></ha-icon>${escapeHtml(
          `${t("total")} ${formatCurrency(supplier.total_6t, language)}`,
        )}</span>`,
      );
    }

    const contacts = [];
    if (config.show_contact !== false) {
      const call = phoneUrl(supplier.phone);
      if (call) {
        contacts.push(
          `<a href="${escapeHtml(call)}" title="${escapeHtml(
            `${t("phone")}: ${supplier.phone}`,
          )}" aria-label="${escapeHtml(t("phone"))}"><ha-icon icon="mdi:phone"></ha-icon></a>`,
        );
      }
      const website = safeUrl(supplier.website);
      if (website) {
        contacts.push(
          `<a href="${escapeHtml(website)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(
            t("website"),
          )}" aria-label="${escapeHtml(
            t("website"),
          )}"><ha-icon icon="mdi:open-in-new"></ha-icon></a>`,
        );
      }
    }

    return `<li class="supplier${isCheapest ? " is-cheapest" : ""}${
      showRank ? "" : " no-rank"
    }">
      ${showRank ? `<span class="rank${rankClass}">${rank}</span>` : ""}
      <div class="supplier-main">
        <span class="supplier-name">${name}</span>
        ${meta ? `<span class="supplier-meta">${meta}</span>` : ""}
        ${
          details.length
            ? `<span class="supplier-details">${details.join("")}</span>`
            : ""
        }
      </div>
      <div class="side">
        <span class="price">${escapeHtml(
          formatCurrency(supplier.price_per_ton, language),
        )}<span class="unit">${escapeHtml(t("perTon"))}</span></span>
        ${
          contacts.length
            ? `<span class="contact">${contacts.join("")}</span>`
            : ""
        }
      </div>
    </li>`;
  }

  _renderFooter({ config, t }) {
    if (config.show_footer === false) return "";
    return `<div class="footer">
      <span>${escapeHtml(t("source"))}</span>
      <a href="https://vergleichsportal.arbeiterkammer.at/" target="_blank" rel="noopener noreferrer">${escapeHtml(
        t("portal"),
      )}</a>
    </div>`;
  }
}

class AkPelletsCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = EDITOR_STYLES;
    this._root = document.createElement("div");
    this._root.className = "editor";
    this.shadowRoot.append(style, this._root);
    this._config = {};
    this._hass = null;
    this._entityHash = "";
    this._root.addEventListener("input", (event) => this._onInput(event));
    this._root.addEventListener("change", (event) => this._onInput(event));
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._entityHash = "";
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    const hash = `${normalizeLanguage(hass)}|${this._compatibleEntities().join("|")}`;
    if (hash !== this._entityHash) {
      this._entityHash = hash;
      this._render();
    }
  }

  _compatibleEntities() {
    const states = this._hass?.states || {};
    return Object.entries(states)
      .filter(
        ([entityId, state]) =>
          entityId.startsWith("sensor.") &&
          (state?.attributes?.ak_pellets_card === true ||
            (Array.isArray(state?.attributes?.suppliers) &&
              state?.attributes?.unit_of_measurement === "EUR/t")),
      )
      .map(([entityId]) => entityId)
      .sort();
  }

  _onInput(event) {
    const target = event.target;
    const key = target?.dataset?.key;
    if (!key) return;

    const config = { ...this._config };
    if (target.type === "checkbox") {
      config[key] = target.checked;
    } else if (target.type === "number") {
      const value = Number.parseInt(target.value, 10);
      if (!Number.isFinite(value)) return;
      config[key] = Math.min(40, Math.max(1, value));
    } else if (target.value) {
      config[key] = target.value;
    } else {
      delete config[key];
    }

    this._config = config;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config },
        bubbles: true,
        composed: true,
      }),
    );
  }

  _render() {
    const language = normalizeLanguage(this._hass);
    const t = (key) => translation(language, key);
    const config = this._config;
    const entities = this._compatibleEntities();
    const selected = config.entity || "";
    const options = [
      `<option value=""${selected ? "" : " selected"}>${escapeHtml(
        t("autoDetect"),
      )}</option>`,
      ...entities.map((entityId) => {
        const friendly =
          this._hass?.states?.[entityId]?.attributes?.friendly_name || entityId;
        return `<option value="${escapeHtml(entityId)}"${
          entityId === selected ? " selected" : ""
        }>${escapeHtml(friendly)} (${escapeHtml(entityId)})</option>`;
      }),
    ].join("");

    const checkbox = (key, label, defaultValue = true) => {
      const checked = config[key] !== undefined ? config[key] : defaultValue;
      return `<label class="switch"><input type="checkbox" data-key="${escapeHtml(
        key,
      )}"${checked ? " checked" : ""}>${escapeHtml(label)}</label>`;
    };

    this._root.innerHTML = `
      <div class="row">
        <div class="field">
          <label for="ak-title">${escapeHtml(t("cardTitle"))}</label>
          <input id="ak-title" type="text" data-key="title" value="${escapeHtml(
            config.title || "",
          )}" placeholder="${escapeHtml(t("title"))}">
          <span class="hint">${escapeHtml(t("cardTitleHelper"))}</span>
        </div>
        <div class="field">
          <label for="ak-count">${escapeHtml(t("count"))}</label>
          <input id="ak-count" type="number" data-key="max_suppliers" min="1" max="40" step="1" value="${escapeHtml(
            config.max_suppliers ?? 5,
          )}">
        </div>
      </div>
      <div class="field">
        <label for="ak-entity">${escapeHtml(t("entity"))}</label>
        <select id="ak-entity" data-key="entity">${options}</select>
        <span class="hint">${escapeHtml(t("entityHelper"))}</span>
      </div>
      <div class="section-title">${escapeHtml(t("sectionLook"))}</div>
      <div class="switches">
        ${checkbox("show_header", t("showHeader"))}
        ${checkbox("show_stats", t("showStats"))}
        ${checkbox("show_footer", t("showFooter"))}
        ${checkbox("show_address", t("showAddress"))}
        ${checkbox("show_fee", t("showFee"))}
        ${checkbox("show_total", t("showTotal"))}
        ${checkbox("show_contact", t("showContact"))}
        ${checkbox("show_rank", t("showRank"))}
        ${checkbox("compact", t("compact"), false)}
      </div>
    `;
  }
}

if (!customElements.get(CARD_TYPE)) {
  customElements.define(CARD_TYPE, AkPelletsCard);
}
if (!customElements.get(EDITOR_TYPE)) {
  customElements.define(EDITOR_TYPE, AkPelletsCardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === CARD_TYPE)) {
  const pickerText = STRINGS[pickerLanguage()] || STRINGS.de;
  window.customCards.push({
    type: CARD_TYPE,
    name: "AK Pellets Preisvergleich",
    description: pickerText.pickerDescription,
    preview: true,
    documentationURL: DOCS_URL,
  });
}

console.info(
  `%c AK-PELLETS-CARD %c ${CARD_VERSION || "dev"} `,
  "background:#2e7d32;color:#fff;font-weight:700;border-radius:3px 0 0 3px;",
  "background:#1b5e20;color:#fff;border-radius:0 3px 3px 0;",
);

# AK Pellets Preisvergleich

A Home Assistant custom integration that pulls the **loose pellet prices**
published by the [Arbeiterkammer Oberösterreich](https://ooe.arbeiterkammer.at/service/testsundpreisvergleiche/preisvergleiche/Pellets.html)
comparison portal.

The portal publishes prices for suppliers in Upper Austria (Oberösterreich)
once a week. For every supplier the integration exposes:

| Price | Meaning |
| --- | --- |
| **Price per tonne** | Price per tonne when ordering 6 tonnes, incl. VAT |
| **Filling fee** | One-off *Abfüllpauschale* per delivery |
| **Total for 6 tonnes** | 6 tonnes incl. transport and filling fee |

Prices are quoted in **EUR** and include VAT.

## Installation

### HACS (custom repository)

1. Add this repository as a custom repository in HACS
   (*Integration* category).
2. Search for **AK Pellets Preisvergleich** and install it.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration** and add
   **AK Pellets Preisvergleich**.

### Manual

Copy the `custom_components/ak_pellets` folder into your Home Assistant
`config/custom_components/` directory and restart Home Assistant.

## Configuration

The integration has a single config entry:

- **Districts included in the summary** – optional filter for the summary
  sensors. Leave empty to summarise all of Upper Austria.
- **Update interval** – how often the portal is queried (default: 24 hours).

Per-supplier sensors always include **all** suppliers, regardless of the
district filter. The filter only affects the summary sensors. This keeps the
entity set stable when the filter is changed.

Both settings can be changed later via **Configure** on the integration.

## Entities

### Summary device

| Entity | Description |
| --- | --- |
| Cheapest price per tonne | Lowest €/t across the selected suppliers |
| Average price per tonne | Average €/t |
| Highest price per tonne | Highest €/t |
| Cheapest total for 6 tonnes | Lowest 6 t total incl. transport |
| Average total for 6 tonnes | Average 6 t total |
| Cheapest supplier | Company name with the lowest €/t |
| Suppliers with a price | Number of suppliers that currently publish a price |
| Last updated | Time of the last successful fetch |

The cheapest/highest sensors carry supplier details (district, address,
phone, website, filling fee and 6 t total) as attributes.

### Per-supplier devices

Each supplier becomes its own device with three sensors:

- **Price per tonne** – enabled by default.
- **Filling fee** and **Total for 6 tonnes** – disabled by default to keep the
  entity list tidy. Enable them in the entity settings if you need them.

Every supplier sensor also exposes the supplier address, phone, website,
notes and the complete raw price list as attributes.

## Example automation

Notify when the cheapest price drops below a threshold:

```yaml
automation:
  - alias: "Cheap pellets"
    trigger:
      - platform: numeric_state
        entity_id: sensor.ak_pellets_preisvergleich_guenstigster_preis_pro_tonne
        below: 380
    action:
      - service: notify.mobile_app_phone
        data:
          title: "Cheap pellets!"
          message: >
            {{ state_attr('sensor.ak_pellets_preisvergleich_guenstigster_preis_pro_tonne', 'supplier') }}
            offers pellets at
            {{ states('sensor.ak_pellets_preisvergleich_guenstigster_preis_pro_tonne') }} €/t.
```

The exact entity IDs depend on your language and naming; check
**Developer tools → States**.

## How it works

The public website is an Angular app backed by a Gentics Mesh GraphQL API.
The integration discovers the `pellets_lose` category at runtime and queries
the published product nodes. No authentication is required.

You can fetch the diagnostics from the integration page to inspect the raw
data that Home Assistant received.

## Notes and limitations

- The data covers **Upper Austria** only and is published **weekly**.
- Prices refer to an order of **6 tonnes** and may change at the supplier.
- Some suppliers are listed without a price; they are excluded from the
  statistics and get no per-supplier sensor.
- The AK can change its website or API at any time. If the integration stops
  updating, check the diagnostics and the [portal](https://vergleichsportal.arbeiterkammer.at/).
- This project is not affiliated with the Arbeiterkammer.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install aiohttp pytest pytest-asyncio ruff
.venv/bin/ruff check .
.venv/bin/pytest
```

The unit tests load the parsing and API modules directly, so Home Assistant
does not need to be installed. The integration tests in
`tests/test_hass.py` are skipped in that environment. To run them against a
real Home Assistant:

```bash
python3 -m venv .venv-ha
.venv-ha/bin/pip install homeassistant pytest-homeassistant-custom-component
.venv-ha/bin/pytest
```

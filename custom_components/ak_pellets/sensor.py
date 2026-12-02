"""Sensor platform for the AK Pellets integration."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONFIGURATION_URL,
    DOMAIN,
    MANUFACTURER,
    NAME,
)
from .coordinator import AkPelletsConfigEntry, AkPelletsCoordinator, AkPelletsData
from .models import PelletSupplier

SUMMARY_DEVICE_INFO = DeviceInfo(
    identifiers={(DOMAIN, "summary")},
    name=NAME,
    manufacturer=MANUFACTURER,
    entry_type=DeviceEntryType.SERVICE,
    configuration_url=CONFIGURATION_URL,
)


def _supplier_attributes(supplier: PelletSupplier | None) -> dict[str, Any]:
    """Return useful attributes describing a supplier."""
    if supplier is None:
        return {}
    return {
        "supplier": supplier.company,
        "district": supplier.district,
        "address": supplier.address,
        "phone": supplier.phone,
        "website": supplier.website,
        "notes": supplier.notes,
        "price_per_ton": supplier.price_per_ton,
        "sacking_fee": supplier.sacking_fee,
        "total_6t": supplier.total_6t,
    }


def _detail_attributes(supplier: PelletSupplier) -> dict[str, Any]:
    """Return all available details and prices for a supplier."""
    attributes = _supplier_attributes(supplier)
    attributes["prices"] = supplier.price_list
    return attributes


def _card_supplier(supplier: PelletSupplier) -> dict[str, Any]:
    """Return the subset of supplier fields consumed by the dashboard card."""
    return {
        "uuid": supplier.uuid,
        "company": supplier.company,
        "district": supplier.district,
        "address": supplier.address,
        "phone": supplier.phone,
        "website": supplier.website,
        "notes": supplier.notes,
        "price_per_ton": supplier.price_per_ton,
        "sacking_fee": supplier.sacking_fee,
        "total_6t": supplier.total_6t,
    }


def _card_attributes(data: AkPelletsData) -> dict[str, Any]:
    """Return the data the bundled Lovelace card reads.

    ``suppliers`` powers the cheapest-supplier list on the card. It is marked
    as an unrecorded attribute below so the recorder does not store the whole
    list on every state change.
    """
    return {
        "ak_pellets_card": True,
        "districts": list(data.districts),
        "suppliers": [_card_supplier(supplier) for supplier in data.selected_suppliers],
        "supplier_count": len(data.selected_suppliers),
        "average_price_per_ton": data.summary.average_price_per_ton,
        "last_updated": data.last_updated.isoformat(),
    }


def _cheapest_attributes(data: AkPelletsData) -> dict[str, Any]:
    """Return supplier details plus the supplier list used by the card."""
    attributes = _supplier_attributes(data.summary.cheapest)
    attributes.update(_card_attributes(data))
    return attributes


@dataclass(frozen=True, kw_only=True)
class AkPelletsSummarySensorDescription(SensorEntityDescription):
    """Description for a summary sensor."""

    value_fn: Callable[[AkPelletsData], Any]
    attributes_fn: Callable[[AkPelletsData], Mapping[str, Any]] | None = None


SUMMARY_SENSORS: tuple[AkPelletsSummarySensorDescription, ...] = (
    AkPelletsSummarySensorDescription(
        key="cheapest_price_per_ton",
        translation_key="cheapest_price_per_ton",
        native_unit_of_measurement="EUR/t",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        icon="mdi:cash-arrow-down",
        value_fn=lambda data: (
            data.summary.cheapest.price_per_ton
            if data.summary.cheapest is not None
            else None
        ),
        attributes_fn=lambda data: _cheapest_attributes(data),
    ),
    AkPelletsSummarySensorDescription(
        key="average_price_per_ton",
        translation_key="average_price_per_ton",
        native_unit_of_measurement="EUR/t",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        icon="mdi:cash",
        value_fn=lambda data: data.summary.average_price_per_ton,
        attributes_fn=lambda data: {"suppliers": data.summary.suppliers_with_price},
    ),
    AkPelletsSummarySensorDescription(
        key="highest_price_per_ton",
        translation_key="highest_price_per_ton",
        native_unit_of_measurement="EUR/t",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        icon="mdi:cash-arrow-up",
        value_fn=lambda data: (
            data.summary.most_expensive.price_per_ton
            if data.summary.most_expensive is not None
            else None
        ),
        attributes_fn=lambda data: _supplier_attributes(data.summary.most_expensive),
    ),
    AkPelletsSummarySensorDescription(
        key="cheapest_total_6t",
        translation_key="cheapest_total_6t",
        native_unit_of_measurement="EUR",
        device_class=SensorDeviceClass.MONETARY,
        suggested_display_precision=2,
        icon="mdi:package-variant-closed",
        value_fn=lambda data: (
            data.summary.cheapest_total.total_6t
            if data.summary.cheapest_total is not None
            else None
        ),
        attributes_fn=lambda data: _supplier_attributes(data.summary.cheapest_total),
    ),
    AkPelletsSummarySensorDescription(
        key="average_total_6t",
        translation_key="average_total_6t",
        native_unit_of_measurement="EUR",
        device_class=SensorDeviceClass.MONETARY,
        suggested_display_precision=2,
        icon="mdi:package-variant",
        value_fn=lambda data: data.summary.average_total_6t,
    ),
    AkPelletsSummarySensorDescription(
        key="cheapest_supplier",
        translation_key="cheapest_supplier",
        icon="mdi:store",
        value_fn=lambda data: (
            data.summary.cheapest.company if data.summary.cheapest is not None else None
        ),
        attributes_fn=lambda data: _supplier_attributes(data.summary.cheapest),
    ),
    AkPelletsSummarySensorDescription(
        key="supplier_count",
        translation_key="supplier_count",
        icon="mdi:format-list-numbered",
        value_fn=lambda data: data.summary.suppliers_with_price,
        attributes_fn=lambda data: {"total_listed": data.summary.total_suppliers},
    ),
    AkPelletsSummarySensorDescription(
        key="last_updated",
        translation_key="last_updated",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:clock-outline",
        value_fn=lambda data: data.last_updated,
    ),
)


@dataclass(frozen=True, kw_only=True)
class AkPelletsSupplierSensorDescription(SensorEntityDescription):
    """Description for a per-supplier sensor."""

    value_fn: Callable[[PelletSupplier], Any]
    attributes_fn: Callable[[PelletSupplier], Mapping[str, Any]] | None = None


SUPPLIER_SENSORS: tuple[AkPelletsSupplierSensorDescription, ...] = (
    AkPelletsSupplierSensorDescription(
        key="price_per_ton",
        translation_key="price_per_ton",
        native_unit_of_measurement="EUR/t",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        icon="mdi:cash",
        value_fn=lambda supplier: supplier.price_per_ton,
        attributes_fn=_detail_attributes,
    ),
    AkPelletsSupplierSensorDescription(
        key="sacking_fee",
        translation_key="sacking_fee",
        native_unit_of_measurement="EUR",
        device_class=SensorDeviceClass.MONETARY,
        suggested_display_precision=2,
        icon="mdi:truck-delivery-outline",
        entity_registry_enabled_default=False,
        value_fn=lambda supplier: supplier.sacking_fee,
        attributes_fn=_detail_attributes,
    ),
    AkPelletsSupplierSensorDescription(
        key="total_6t",
        translation_key="total_6t",
        native_unit_of_measurement="EUR",
        device_class=SensorDeviceClass.MONETARY,
        suggested_display_precision=2,
        icon="mdi:package-variant-closed",
        entity_registry_enabled_default=False,
        value_fn=lambda supplier: supplier.total_6t,
        attributes_fn=_detail_attributes,
    ),
)


class AkPelletsSummarySensor(CoordinatorEntity[AkPelletsCoordinator], SensorEntity):
    """A sensor aggregating prices across suppliers."""

    _attr_has_entity_name = True
    # The supplier list is only consumed by the Lovelace card. Keep it out of
    # the recorder database to avoid storing a large list on every update.
    _unrecorded_attributes = frozenset({"suppliers"})
    entity_description: AkPelletsSummarySensorDescription

    def __init__(
        self,
        coordinator: AkPelletsCoordinator,
        description: AkPelletsSummarySensorDescription,
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"summary_{description.key}"
        self._attr_device_info = SUMMARY_DEVICE_INFO

    @property
    def native_value(self) -> Any:
        """Return the current value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes."""
        if self.entity_description.attributes_fn is None:
            return None
        return dict(self.entity_description.attributes_fn(self.coordinator.data))


class AkPelletsSupplierSensor(CoordinatorEntity[AkPelletsCoordinator], SensorEntity):
    """A price sensor for a single pellet supplier."""

    _attr_has_entity_name = True
    entity_description: AkPelletsSupplierSensorDescription

    def __init__(
        self,
        coordinator: AkPelletsCoordinator,
        supplier: PelletSupplier,
        description: AkPelletsSupplierSensorDescription,
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator)
        self._supplier_uuid = supplier.uuid
        self.entity_description = description
        self._attr_unique_id = f"{supplier.uuid}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, supplier.uuid)},
            name=supplier.company,
            manufacturer=MANUFACTURER,
            model="Pelletlieferant",
            configuration_url=CONFIGURATION_URL,
        )

    @property
    def _supplier(self) -> PelletSupplier | None:
        """Return the current data for this supplier."""
        return self.coordinator.data.suppliers_by_uuid.get(self._supplier_uuid)

    @property
    def available(self) -> bool:
        """Return whether the supplier is still present in the data."""
        return super().available and self._supplier is not None

    @property
    def native_value(self) -> Any:
        """Return the current value."""
        supplier = self._supplier
        if supplier is None:
            return None
        return self.entity_description.value_fn(supplier)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes."""
        supplier = self._supplier
        if supplier is None or self.entity_description.attributes_fn is None:
            return None
        return dict(self.entity_description.attributes_fn(supplier))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AkPelletsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up AK Pellets sensors from a config entry."""
    coordinator = entry.runtime_data

    entities: list[SensorEntity] = [
        AkPelletsSummarySensor(coordinator, description)
        for description in SUMMARY_SENSORS
    ]

    for supplier in coordinator.data.suppliers:
        entities.extend(
            AkPelletsSupplierSensor(coordinator, supplier, description)
            for description in SUPPLIER_SENSORS
        )

    async_add_entities(entities)

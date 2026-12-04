"""Sensor platform for Aqara Home Insights."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AqaraHomeCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Aqara Home Insights sensors."""
    coordinator: AqaraHomeCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        AqaraPositionsSensor(coordinator, entry),
        AqaraTotalDevicesSensor(coordinator, entry),
        AqaraZigbeeChildDevicesSensor(coordinator, entry),
    ]
    for dev in (coordinator.data or {}).get("devices", []):
        entities.append(AqaraDeviceStatusSensor(coordinator, entry, dev))
    async_add_entities(entities)


class AqaraPositionsSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Total Aqara positions (homes/spaces) discovered."""

    _attr_has_entity_name = True
    _attr_name = "Positions"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:home-group"

    def __init__(self, coordinator: AqaraHomeCoordinator, entry: ConfigEntry) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_positions"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Aqara",
            model="Open API Hub",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> int:
        """Return position count."""
        return (self.coordinator.data or {}).get("position_count", 0)


class AqaraTotalDevicesSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Total Aqara devices discovered."""

    _attr_has_entity_name = True
    _attr_name = "Total Devices"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:devices"

    def __init__(self, coordinator: AqaraHomeCoordinator, entry: ConfigEntry) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_total_devices"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Aqara",
            model="Open API Hub",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> int:
        """Return device count."""
        return (self.coordinator.data or {}).get("device_count", 0)


class AqaraZigbeeChildDevicesSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Zigbee child devices bound to Aqara hubs."""

    _attr_has_entity_name = True
    _attr_name = "Zigbee Child Devices"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:zigbee"

    def __init__(self, coordinator: AqaraHomeCoordinator, entry: ConfigEntry) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_zigbee_child_devices"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Aqara",
            model="Open API Hub",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> int:
        """Return Zigbee child device count."""
        return (self.coordinator.data or {}).get("zigbee_child_count", 0)


class AqaraDeviceStatusSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Status sensor for an individual Aqara hub or Zigbee child device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_name = "Status"
        self._attr_unique_id = f"{self._did}_status"
        via_device = (DOMAIN, device["parent_did"]) if device.get("parent_did") else None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._did)},
            name=device["name"],
            manufacturer="Aqara",
            model=device["model"],
            via_device=via_device,
        )

    def _current_device(self) -> dict[str, Any]:
        """Return latest dict for this device."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                return d
        return {}

    @property
    def native_value(self) -> str:
        """Return online or offline."""
        return "online" if self._current_device().get("online", True) else "offline"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return device metadata attributes."""
        dev = self._current_device()
        return {
            "did": self._did,
            "model": dev.get("model"),
            "parent_did": dev.get("parent_did"),
            "raw": dev.get("raw", {}),
        }

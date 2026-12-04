"""Sensor platform for Aqara Home Insights."""
from __future__ import annotations

import re
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AqaraHomeCoordinator, _normalize_scalar


def _slug_key(key: str) -> str:
    """Create a clean slug for resource sensor unique IDs."""
    return re.sub(r"[^a-z0-9_]+", "_", key.strip().lower()).strip("_") or "resource"


def _human_resource_name(key: str, resource_names: dict[str, str] | None = None) -> str:
    """Format a resource identifier into a readable Home Assistant sensor name."""
    if resource_names and resource_names.get(key):
        return str(resource_names[key])
    tail = key.split(".")[-1] if "." in key else key
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", tail).replace("_", " ").split()
    return " ".join(w.capitalize() for w in words) if words else key


def _resource_meta(key: str, val: Any) -> tuple[str, str | None, SensorStateClass | None]:
    """Infer icon, unit of measurement, and state class for a resource key."""
    low = key.lower()
    if (
        "battery" in low
        or low.endswith(".0.1.85")
        or ("power" in low and "watt" not in low and "consumption" not in low)
    ):
        if isinstance(val, (int, float)) and 0 <= val <= 100:
            return "mdi:battery", "%", SensorStateClass.MEASUREMENT
    if "temp" in low:
        return "mdi:thermometer", "°C", SensorStateClass.MEASUREMENT
    if "humid" in low:
        return "mdi:water-percent", "%", SensorStateClass.MEASUREMENT
    if "illumin" in low or "lux" in low:
        return "mdi:brightness-5", "lx", SensorStateClass.MEASUREMENT
    if "energy" in low or "kwh" in low:
        return "mdi:lightning-bolt", "kWh", SensorStateClass.TOTAL_INCREASING
    if "watt" in low or "consumption" in low:
        return "mdi:flash", "W", SensorStateClass.MEASUREMENT
    if "voltage" in low:
        return "mdi:sine-wave", "V", SensorStateClass.MEASUREMENT
    if "current" in low:
        return "mdi:current-ac", "A", SensorStateClass.MEASUREMENT
    if isinstance(val, (int, float)):
        return "mdi:gauge", None, SensorStateClass.MEASUREMENT
    return "mdi:information-outline", None, None


def _register_parent_devices(
    hass: HomeAssistant, entry: ConfigEntry, devices: list[dict[str, Any]]
) -> dict[str, str]:
    """Ensure parent gateways are registered and map parent_did -> HA device registry ID."""
    dev_reg = dr.async_get(hass)
    parent_reg_ids: dict[str, str] = {}
    devices_by_did = {d["did"]: d for d in devices if d.get("did")}

    for dev in devices:
        if dev.get("parent_did"):
            continue
        did = dev["did"]
        entry_obj = dev_reg.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, did)},
            name=dev["name"],
            manufacturer="Aqara",
            model=dev["model"],
        )
        parent_reg_ids[did] = entry_obj.id

    for dev in devices:
        p_did = dev.get("parent_did")
        if not p_did or p_did in parent_reg_ids:
            continue
        p_dev = devices_by_did.get(p_did)
        entry_obj = dev_reg.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, p_did)},
            name=p_dev["name"] if p_dev else f"Aqara Hub ({p_did})",
            manufacturer="Aqara",
            model=p_dev["model"] if p_dev else "Aqara Gateway",
        )
        parent_reg_ids[p_did] = entry_obj.id

    return parent_reg_ids


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Aqara Home Insights sensors."""
    coordinator: AqaraHomeCoordinator = hass.data[DOMAIN][entry.entry_id]
    devices = (coordinator.data or {}).get("devices", [])
    parent_reg_ids = _register_parent_devices(hass, entry, devices)

    entities: list[SensorEntity] = [
        AqaraPositionsSensor(coordinator, entry),
        AqaraTotalDevicesSensor(coordinator, entry),
        AqaraOnlineDevicesSensor(coordinator, entry),
        AqaraOfflineDevicesSensor(coordinator, entry),
        AqaraZigbeeChildDevicesSensor(coordinator, entry),
    ]

    for dev in devices:
        via_reg_id = parent_reg_ids.get(dev.get("parent_did") or "")
        entities.append(AqaraDeviceStatusSensor(coordinator, entry, dev, via_reg_id))
        entities.append(AqaraDeviceModelSensor(coordinator, entry, dev, via_reg_id))
        entities.append(AqaraDeviceParentSensor(coordinator, entry, dev, via_reg_id))
        if dev.get("contact_state") is not None:
            entities.append(AqaraContactStateSensor(coordinator, entry, dev, via_reg_id))
        if dev.get("lock_state") is not None:
            entities.append(AqaraLockStateSensor(coordinator, entry, dev, via_reg_id))
        if dev.get("power_state") is not None:
            entities.append(AqaraPowerStateSensor(coordinator, entry, dev, via_reg_id))
        if dev.get("color_value") is not None:
            entities.append(AqaraColorSensor(coordinator, entry, dev, via_reg_id))
        for res_key, res_val in (dev.get("resources") or {}).items():
            if _normalize_scalar(res_val) is not None:
                entities.append(
                    AqaraDeviceResourceSensor(coordinator, entry, dev, res_key, via_reg_id)
                )

    async_add_entities(entities)


def _hub_device_info(entry: ConfigEntry) -> DeviceInfo:
    """Shared DeviceInfo for the account/hub service."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Aqara",
        model="Open API Hub",
        entry_type=DeviceEntryType.SERVICE,
    )


def _device_info(dev: dict[str, Any], via_reg_id: str | None = None) -> DeviceInfo:
    """DeviceInfo for an individual Aqara hub or child device."""
    return DeviceInfo(
        identifiers={(DOMAIN, dev["did"])},
        name=dev["name"],
        manufacturer="Aqara",
        model=dev["model"],
        via_device_id=via_reg_id,
    )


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
        self._attr_device_info = _hub_device_info(entry)

    @property
    def native_value(self) -> int:
        """Return position count."""
        return (self.coordinator.data or {}).get("position_count", 0)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return discovered positions metadata."""
        return {"positions": (self.coordinator.data or {}).get("positions", [])}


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
        self._attr_device_info = _hub_device_info(entry)

    @property
    def native_value(self) -> int:
        """Return device count."""
        return (self.coordinator.data or {}).get("device_count", 0)


class AqaraOnlineDevicesSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Online Aqara devices count."""

    _attr_has_entity_name = True
    _attr_name = "Online Devices"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:check-network"

    def __init__(self, coordinator: AqaraHomeCoordinator, entry: ConfigEntry) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_online_devices"
        self._attr_device_info = _hub_device_info(entry)

    @property
    def native_value(self) -> int:
        """Return online device count."""
        return (self.coordinator.data or {}).get("online_device_count", 0)


class AqaraOfflineDevicesSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Offline Aqara devices count."""

    _attr_has_entity_name = True
    _attr_name = "Offline Devices"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:network-off"

    def __init__(self, coordinator: AqaraHomeCoordinator, entry: ConfigEntry) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_offline_devices"
        self._attr_device_info = _hub_device_info(entry)

    @property
    def native_value(self) -> int:
        """Return offline device count."""
        return (self.coordinator.data or {}).get("offline_device_count", 0)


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
        self._attr_device_info = _hub_device_info(entry)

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
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_name = "Status"
        self._attr_unique_id = f"{self._did}_status"
        self._attr_device_info = _device_info(device, via_reg_id)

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
        """Return device metadata and raw API payload."""
        dev = self._current_device()
        return {
            "did": self._did,
            "model": dev.get("model"),
            "device_type": dev.get("device_type"),
            "capabilities": dev.get("capabilities", []),
            "parent_did": dev.get("parent_did"),
            "contact_state": dev.get("contact_state"),
            "lock_state": dev.get("lock_state"),
            "power_state": dev.get("power_state"),
            "color_value": dev.get("color_value"),
            "unlock_resource_id": dev.get("unlock_resource_id"),
            "resources": dev.get("resources", {}),
            "raw": dev.get("raw", {}),
        }


class AqaraContactStateSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Displays 'open' or 'closed' for Aqara door/window contact sensors."""

    _attr_has_entity_name = True
    _attr_name = "Contact State"
    _attr_icon = "mdi:door"

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_unique_id = f"{self._did}_contact_state"
        self._attr_device_info = _device_info(device, via_reg_id)

    @property
    def native_value(self) -> str | None:
        """Return 'open' or 'closed'."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                return d.get("contact_state")
        return None


class AqaraLockStateSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Displays 'locked' or 'unlocked' for Aqara door locks."""

    _attr_has_entity_name = True
    _attr_name = "Lock State"
    _attr_icon = "mdi:lock"

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_unique_id = f"{self._did}_lock_state"
        self._attr_device_info = _device_info(device, via_reg_id)

    @property
    def native_value(self) -> str | None:
        """Return 'locked' or 'unlocked'."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                return d.get("lock_state")
        return None


class AqaraPowerStateSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Displays 'on' or 'off' for Aqara switch/plug/light devices."""

    _attr_has_entity_name = True
    _attr_name = "Power State"
    _attr_icon = "mdi:power"

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_unique_id = f"{self._did}_power_state"
        self._attr_device_info = _device_info(device, via_reg_id)

    @property
    def native_value(self) -> str | None:
        """Return 'on' or 'off'."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                return d.get("power_state")
        return None


class AqaraColorSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Displays color value for Aqara color light devices."""

    _attr_has_entity_name = True
    _attr_name = "Color"
    _attr_icon = "mdi:palette"

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_unique_id = f"{self._did}_color"
        self._attr_device_info = _device_info(device, via_reg_id)

    @property
    def native_value(self) -> str | None:
        """Return color value."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                return d.get("color_value")
        return None


class AqaraDeviceModelSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Model sensor for an individual Aqara device."""

    _attr_has_entity_name = True
    _attr_name = "Model"
    _attr_icon = "mdi:chip"

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_unique_id = f"{self._did}_model"
        self._attr_device_info = _device_info(device, via_reg_id)

    @property
    def native_value(self) -> str | None:
        """Return device model."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                return d.get("model")
        return None


class AqaraDeviceParentSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Parent gateway sensor for an Aqara device."""

    _attr_has_entity_name = True
    _attr_name = "Parent Hub"
    _attr_icon = "mdi:router-wireless"

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_unique_id = f"{self._did}_parent_hub"
        self._attr_device_info = _device_info(device, via_reg_id)

    @property
    def native_value(self) -> str:
        """Return parent hub DID or direct."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                return d.get("parent_did") or "direct"
        return "direct"


class AqaraDeviceResourceSensor(CoordinatorEntity[AqaraHomeCoordinator], SensorEntity):
    """Dynamic sensor for a resource or attribute reported by an Aqara device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
        resource_key: str,
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize resource sensor."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._resource_key = resource_key
        rnames = device.get("resource_names") or {}
        initial_val = (device.get("resources") or {}).get(resource_key)
        icon, unit, state_class = _resource_meta(
            f"{resource_key} {rnames.get(resource_key, '')}", initial_val
        )
        self._attr_name = _human_resource_name(resource_key, rnames)
        self._attr_unique_id = f"{self._did}_res_{_slug_key(resource_key)}"
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class
        self._attr_device_info = _device_info(device, via_reg_id)

    def _current_value(self) -> Any:
        """Return latest normalized value for this resource."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                raw_val = (d.get("resources") or {}).get(self._resource_key)
                return _normalize_scalar(raw_val)
        return None

    @property
    def native_value(self) -> Any:
        """Return resource reading."""
        return self._current_value()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return underlying resource key and raw value."""
        raw_val = None
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                raw_val = (d.get("resources") or {}).get(self._resource_key)
                break
        return {
            "did": self._did,
            "resource_key": self._resource_key,
            "raw_value": raw_val,
        }

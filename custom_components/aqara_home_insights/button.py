"""Button platform for Aqara Home Insights."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AqaraHomeCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Aqara Home Insights buttons only for verified lock devices."""
    coordinator: AqaraHomeCoordinator = hass.data[DOMAIN][entry.entry_id]
    dev_reg = dr.async_get(hass)
    entities: list[ButtonEntity] = []
    for dev in (coordinator.data or {}).get("devices", []):
        if dev.get("supports_unlock"):
            via_reg_id = None
            p_did = dev.get("parent_did")
            if p_did:
                parent_entry = dev_reg.async_get_device(identifiers={(DOMAIN, p_did)})
                if parent_entry:
                    via_reg_id = parent_entry.id
            entities.append(AqaraUnlockButton(coordinator, entry, dev, via_reg_id))
    async_add_entities(entities)


class AqaraUnlockButton(CoordinatorEntity[AqaraHomeCoordinator], ButtonEntity):
    """Button entity that sends an unlock command via write.resource.device."""

    _attr_has_entity_name = True
    _attr_name = "Unlock"
    _attr_icon = "mdi:lock-open-variant"

    def __init__(
        self,
        coordinator: AqaraHomeCoordinator,
        entry: ConfigEntry,
        device: dict[str, Any],
        via_reg_id: str | None = None,
    ) -> None:
        """Initialize unlock button."""
        super().__init__(coordinator)
        self._did = device["did"]
        self._attr_unique_id = f"{self._did}_unlock_button"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._did)},
            name=device["name"],
            manufacturer="Aqara",
            model=device["model"],
            via_device_id=via_reg_id,
        )

    def _current_device(self) -> dict[str, Any]:
        """Return latest device dict."""
        for d in (self.coordinator.data or {}).get("devices", []):
            if d.get("did") == self._did:
                return d
        return {}

    async def async_press(self) -> None:
        """Send write.resource.device using Aqara's documented list payload."""
        dev = self._current_device()
        res_id = dev.get("unlock_resource_id")
        if not res_id:
            raise RuntimeError("No unlock resource ID reported by Aqara Open API for this lock")
        payload = [
            {
                "subjectId": self._did,
                "resources": [
                    {
                        "resourceId": res_id,
                        "value": "0",
                    }
                ],
            }
        ]
        _LOGGER.info("Sending unlock via write.resource.device: %s", payload)
        await self.coordinator.async_send_command(
            intent="write.resource.device",
            data=payload,
        )
        await self.coordinator.async_request_refresh()

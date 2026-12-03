"""Coordinator for polling Aqara hubs, Zigbee devices, and states."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .config_flow import _build_aqara_headers
from .const import (
    CONF_ACCESS_TOKEN,
    CONF_APP_ID,
    CONF_APP_KEY,
    CONF_KEY_ID,
    CONF_REGION,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    REGION_ENDPOINTS,
)

_LOGGER = logging.getLogger(__name__)


class AqaraHomeCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch Aqara devices and Zigbee child entities from the Open API."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.entry = entry
        self.region = entry.data[CONF_REGION]
        self.endpoint = REGION_ENDPOINTS[self.region]
        self.app_id = entry.data[CONF_APP_ID]
        self.key_id = entry.data[CONF_KEY_ID]
        self.app_key = entry.data[CONF_APP_KEY]
        self.access_token = entry.data.get(CONF_ACCESS_TOKEN, "")

    async def _async_update_data(self) -> dict[str, Any]:
        """Query Aqara Open API for devices and resources."""
        headers = _build_aqara_headers(
            self.app_id,
            self.key_id,
            self.app_key,
            self.access_token,
        )
        payload = {
            "intent": "query.device.list",
            "data": {},
        }
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
                async with session.post(f"{self.endpoint}/v2.0/api/open/router", headers=headers, json=payload) as resp:
                    if resp.status != 200:
                        raise UpdateFailed(f"Aqara API returned HTTP {resp.status}")
                    raw = await resp.json()
        except UpdateFailed:
            raise
        except Exception as err:
            raise UpdateFailed(f"Failed to query Aqara API: {err}") from err

        result = raw.get("result") or {}
        items = result.get("data") if isinstance(result, dict) else []
        if not isinstance(items, list):
            items = []

        devices: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            did = str(item.get("did") or item.get("deviceId") or "")
            if not did:
                continue
            devices.append(
                {
                    "did": did,
                    "name": item.get("deviceName") or item.get("name") or did,
                    "model": item.get("model") or "aqara_device",
                    "parent_did": item.get("parentDid") or "",
                    "online": bool(item.get("online", True)),
                    "raw": item,
                }
            )

        return {
            "devices": devices,
            "device_count": len(devices),
            "zigbee_child_count": sum(1 for d in devices if d.get("parent_did")),
        }

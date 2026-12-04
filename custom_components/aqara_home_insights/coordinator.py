"""Coordinator for polling Aqara hubs, Zigbee devices, and refreshing tokens."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .config_flow import post_aqara_api
from .const import (
    CONF_ACCESS_TOKEN,
    CONF_APP_ID,
    CONF_APP_KEY,
    CONF_EXPIRES_IN,
    CONF_KEY_ID,
    CONF_OPEN_ID,
    CONF_REFRESH_TOKEN,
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
        self.access_token: str = entry.data.get(CONF_ACCESS_TOKEN, "")
        self.refresh_token: str = entry.data.get(CONF_REFRESH_TOKEN, "")

    async def _async_refresh_tokens_if_needed(self) -> None:
        """Refresh access token via config.auth.refreshToken when refresh token exists."""
        if not self.refresh_token:
            return
        try:
            raw = await post_aqara_api(
                endpoint=self.endpoint,
                app_id=self.app_id,
                key_id=self.key_id,
                app_key=self.app_key,
                intent="config.auth.refreshToken",
                data={"refreshToken": self.refresh_token},
                access_token=self.access_token,
            )
        except Exception as err:
            _LOGGER.debug("Aqara token refresh request skipped/failed: %s", err)
            return

        if str(raw.get("code")) == "0":
            res = raw.get("result") or {}
            new_access = str(res.get("accessToken") or "").strip()
            new_refresh = str(res.get("refreshToken") or self.refresh_token).strip()
            new_expires = res.get("expiresIn", self.entry.data.get(CONF_EXPIRES_IN))
            if new_access:
                self.access_token = new_access
                self.refresh_token = new_refresh
                self.hass.config_entries.async_update_entry(
                    self.entry,
                    data={
                        **self.entry.data,
                        CONF_ACCESS_TOKEN: new_access,
                        CONF_REFRESH_TOKEN: new_refresh,
                        CONF_EXPIRES_IN: new_expires,
                    },
                )

    async def _async_update_data(self) -> dict[str, Any]:
        """Query Aqara Open API for devices and resources."""
        await self._async_refresh_tokens_if_needed()

        req_data: dict[str, Any] = {}
        if self.entry.data.get(CONF_OPEN_ID):
            req_data["openId"] = self.entry.data[CONF_OPEN_ID]

        try:
            raw = await post_aqara_api(
                endpoint=self.endpoint,
                app_id=self.app_id,
                key_id=self.key_id,
                app_key=self.app_key,
                intent="query.device.list",
                data=req_data,
                access_token=self.access_token,
                timeout_s=15.0,
            )
        except Exception as err:
            raise UpdateFailed(f"Failed to query Aqara API: {err}") from err

        if str(raw.get("code")) not in ("0", ""):
            raise UpdateFailed(f"Aqara API error {raw.get('code')}: {raw.get('message')}")

        result = raw.get("result") or {}
        items = (
            result.get("data")
            if isinstance(result, dict) and isinstance(result.get("data"), list)
            else result if isinstance(result, list)
            else []
        )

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

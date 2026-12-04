"""Coordinator for polling Aqara positions, gateways, sub-devices, resources, and tokens."""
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


def _extract_items(result: Any) -> list[dict[str, Any]]:
    """Extract a list of dicts from Aqara Open API result payloads."""
    if isinstance(result, list):
        return [item for item in result if isinstance(item, dict)]
    if isinstance(result, dict):
        for key in ("data", "list", "items", "result"):
            val = result.get(key)
            if isinstance(val, list):
                return [item for item in val if isinstance(item, dict)]
        return [result] if result else []
    return []


def _normalize_scalar(val: Any) -> int | float | str | None:
    """Convert a resource value into a clean sensor state value."""
    if val is None or isinstance(val, bool):
        return int(val) if isinstance(val, bool) else None
    if isinstance(val, (int, float)):
        return val
    if isinstance(val, str):
        stripped = val.strip()
        if not stripped:
            return None
        try:
            if "." in stripped:
                return float(stripped)
            return int(stripped)
        except ValueError:
            return stripped
    return None


def _extract_resource_map(item: dict[str, Any]) -> dict[str, Any]:
    """Extract key/value resource or attribute entries from a device dict."""
    resources: dict[str, Any] = {}
    for container_key in ("resourceList", "resources", "attributes", "attrs", "props"):
        container = item.get(container_key)
        if isinstance(container, list):
            for entry in container:
                if not isinstance(entry, dict):
                    continue
                res_id = str(
                    entry.get("resourceId")
                    or entry.get("key")
                    or entry.get("attr")
                    or entry.get("name")
                    or ""
                ).strip()
                if not res_id:
                    continue
                val = entry.get("value") if "value" in entry else entry.get("val")
                resources[res_id] = val
        elif isinstance(container, dict):
            for k, v in container.items():
                if k:
                    resources[str(k)] = v
    return resources


def _parse_contact_state(model: str, resources: dict[str, Any], raw: dict[str, Any]) -> str | None:
    """Return 'open' or 'closed' if the device is a contact/magnet sensor with state."""
    combined_text = f"{model} {raw.get('deviceName', '')} {raw.get('name', '')}".lower()
    is_contact = any(
        token in combined_text for token in ("magnet", "contact", "door_sensor", "window")
    )
    for k, v in resources.items():
        lk = k.lower()
        if any(token in lk for token in ("contact", "door", "window", "magnet", "state")):
            sval = str(v).strip().lower()
            if sval in ("1", "true", "open", "opened", "on"):
                return "open"
            if sval in ("0", "false", "close", "closed", "off"):
                return "closed"
    if is_contact:
        for k, v in resources.items():
            sval = str(v).strip().lower()
            if sval in ("1", "true", "open", "opened", "on"):
                return "open"
            if sval in ("0", "false", "close", "closed", "off"):
                return "closed"
    return None


def _parse_lock_state(model: str, resources: dict[str, Any], raw: dict[str, Any]) -> str | None:
    """Return 'locked' or 'unlocked' if the device is a lock with lock state."""
    combined_text = f"{model} {raw.get('deviceName', '')} {raw.get('name', '')}".lower()
    is_lock = "lock" in combined_text
    for k, v in resources.items():
        lk = k.lower()
        if "lock" in lk or "bolt" in lk or "latch" in lk:
            sval = str(v).strip().lower()
            if sval in ("1", "true", "locked", "lock", "on"):
                return "locked"
            if sval in ("0", "false", "unlocked", "unlock", "off"):
                return "unlocked"
    if is_lock:
        for k, v in resources.items():
            sval = str(v).strip().lower()
            if sval in ("1", "true", "locked", "lock", "on"):
                return "locked"
            if sval in ("0", "false", "unlocked", "unlock", "off"):
                return "unlocked"
    return None


def _find_unlock_resource_id(resources: dict[str, Any]) -> str | None:
    """Detect a lock/unlock writable resource ID if present on the device."""
    for k in resources:
        lk = k.lower()
        if any(token in lk for token in ("unlock", "lock_state", "lockstate", "door_lock", "bolt")):
            return k
    return None


class AqaraHomeCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch Aqara positions, gateways, sub-devices, and resource readings."""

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

    async def async_send_command(
        self, intent: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Send a signed command/control call to Aqara Open API."""
        await self._async_refresh_tokens_if_needed()
        res = await self._async_call(intent=intent, data=data, required=False)
        if res is None:
            raise RuntimeError(f"Aqara intent {intent} failed; check Home Assistant logs")
        return res

    async def _async_call(
        self, intent: str, data: dict[str, Any], required: bool = True
    ) -> dict[str, Any] | None:
        """Execute a signed Aqara Open API request and validate response code."""
        try:
            raw = await post_aqara_api(
                endpoint=self.endpoint,
                app_id=self.app_id,
                key_id=self.key_id,
                app_key=self.app_key,
                intent=intent,
                data=data,
                access_token=self.access_token,
                timeout_s=15.0,
            )
        except Exception as err:
            _LOGGER.error("Aqara intent %s connection error: %s", intent, err)
            if required:
                raise UpdateFailed(f"Failed to query Aqara API ({intent}): {err}") from err
            return None

        code = str(raw.get("code", ""))
        if code not in ("0", ""):
            msg = raw.get("message") or "Unknown error"
            _LOGGER.error(
                "Aqara intent %s failed (code=%s, message=%s): %s",
                intent,
                code,
                msg,
                raw,
            )
            if required:
                raise UpdateFailed(f"Aqara API error {code}: {msg}")
            return None

        return raw

    async def _async_refresh_tokens_if_needed(self) -> None:
        """Refresh access token via config.auth.refreshToken when refresh token exists."""
        if not self.refresh_token:
            return
        raw = await self._async_call(
            intent="config.auth.refreshToken",
            data={"refreshToken": self.refresh_token},
            required=False,
        )
        if not raw:
            return

        res = raw.get("result") or {}
        if isinstance(res, dict):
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

    async def _async_fetch_positions(self) -> list[dict[str, Any]]:
        """Fetch top-level homes/positions via documented query.position.info."""
        positions: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        for payload in (
            {"pageNum": 1, "pageSize": 50},
            {"parentPositionId": "", "pageNum": 1, "pageSize": 50},
        ):
            raw = await self._async_call(
                intent="query.position.info",
                data=payload,
                required=True,
            )
            if not raw:
                continue
            for item in _extract_items(raw.get("result")):
                pid = str(item.get("positionId") or item.get("id") or "").strip()
                if pid and pid not in seen_ids:
                    seen_ids.add(pid)
                    positions.append(item)
            if positions:
                break

        return positions

    async def _async_fetch_position_devices(
        self, position_id: str | None
    ) -> list[dict[str, Any]]:
        """Fetch devices for a position (or account) via documented query.device.info."""
        data: dict[str, Any] = {"pageNum": 1, "pageSize": 100}
        if position_id:
            data["positionId"] = position_id
        raw = await self._async_call(
            intent="query.device.info",
            data=data,
            required=False,
        )
        if not raw:
            return []
        return _extract_items(raw.get("result"))

    async def _async_fetch_subdevices(self, gateway_did: str) -> list[dict[str, Any]]:
        """Fetch Zigbee/sub-devices bound to a gateway via query.device.subInfo."""
        raw = await self._async_call(
            intent="query.device.subInfo",
            data={"did": gateway_did, "pageNum": 1, "pageSize": 100},
            required=False,
        )
        if not raw:
            return []
        return _extract_items(raw.get("result"))

    async def _async_fetch_resource_values(
        self, dids: list[str]
    ) -> dict[str, dict[str, Any]]:
        """Attempt to fetch live resource values via query.resource.value in batches."""
        values_by_did: dict[str, dict[str, Any]] = {d: {} for d in dids}
        if not dids:
            return values_by_did

        for idx in range(0, len(dids), 20):
            batch = dids[idx : idx + 20]
            raw = await self._async_call(
                intent="query.resource.value",
                data={"dids": batch},
                required=False,
            )
            if not raw:
                continue
            for entry in _extract_items(raw.get("result")):
                did = str(entry.get("did") or entry.get("deviceId") or "").strip()
                if not did:
                    continue
                res_id = str(
                    entry.get("resourceId")
                    or entry.get("key")
                    or entry.get("attr")
                    or ""
                ).strip()
                if res_id:
                    val = entry.get("value") if "value" in entry else entry.get("val")
                    values_by_did.setdefault(did, {})[res_id] = val
                else:
                    for k, v in _extract_resource_map(entry).items():
                        values_by_did.setdefault(did, {})[k] = v

        return values_by_did

    async def _async_update_data(self) -> dict[str, Any]:
        """Query Aqara Open API for positions, gateways, sub-devices, and resources."""
        await self._async_refresh_tokens_if_needed()

        positions = await self._async_fetch_positions()
        raw_devices: list[dict[str, Any]] = []

        if positions:
            for pos in positions:
                pid = str(pos.get("positionId") or pos.get("id") or "").strip()
                if pid:
                    raw_devices.extend(await self._async_fetch_position_devices(pid))
        else:
            raw_devices.extend(await self._async_fetch_position_devices(None))

        devices_by_did: dict[str, dict[str, Any]] = {}
        gateway_dids: list[str] = []

        for item in raw_devices:
            did = str(item.get("did") or item.get("deviceId") or "").strip()
            if not did:
                continue
            parent_did = str(item.get("parentDid") or item.get("gatewayDid") or "").strip()
            model = str(item.get("model") or "aqara_device")
            name = str(item.get("deviceName") or item.get("name") or did)
            is_sub = bool(item.get("isSubDevice", False))
            online = bool(item.get("online", True))
            res_map = _extract_resource_map(item)

            devices_by_did[did] = {
                "did": did,
                "name": name,
                "model": model,
                "parent_did": parent_did,
                "online": online,
                "resources": res_map,
                "raw": item,
            }
            if not parent_did and not is_sub and did not in gateway_dids:
                gateway_dids.append(did)

        for gw_did in gateway_dids:
            for sub in await self._async_fetch_subdevices(gw_did):
                sub_did = str(sub.get("did") or sub.get("deviceId") or "").strip()
                if not sub_did:
                    continue
                parent_did = str(
                    sub.get("parentDid") or sub.get("gatewayDid") or gw_did
                ).strip()
                sub_res = _extract_resource_map(sub)
                devices_by_did[sub_did] = {
                    "did": sub_did,
                    "name": str(sub.get("deviceName") or sub.get("name") or sub_did),
                    "model": str(sub.get("model") or "aqara_subdevice"),
                    "parent_did": parent_did,
                    "online": bool(sub.get("online", True)),
                    "resources": sub_res,
                    "raw": sub,
                }

        fetched_resources = await self._async_fetch_resource_values(
            list(devices_by_did.keys())
        )
        for did, dev in devices_by_did.items():
            merged = dict(dev.get("resources") or {})
            merged.update(fetched_resources.get(did) or {})
            dev["resources"] = merged
            model = dev["model"]
            raw = dev["raw"]
            dev["contact_state"] = _parse_contact_state(model, merged, raw)
            dev["lock_state"] = _parse_lock_state(model, merged, raw)
            dev["unlock_resource_id"] = _find_unlock_resource_id(merged)
            dev["supports_unlock"] = bool(
                dev["unlock_resource_id"] or "lock" in f"{model} {raw.get('deviceName', '')}".lower()
            )

        devices = list(devices_by_did.values())
        online_count = sum(1 for d in devices if d.get("online", True))
        offline_count = len(devices) - online_count

        return {
            "positions": positions,
            "position_count": len(positions),
            "devices": devices,
            "device_count": len(devices),
            "online_device_count": online_count,
            "offline_device_count": offline_count,
            "zigbee_child_count": sum(1 for d in devices if d.get("parent_did")),
        }

# Aqara Home Insights (v0.10)

Pulls positions (homes/rooms), gateways/hubs, bound Zigbee child devices, device resources/attributes, contact states (`open` / `closed`), door lock states (`locked` / `unlocked`), switch/light `on` / `off` states, color values, and unlock buttons from the **Aqara Open API**.

## What v0.10 Fixes

- **Fixes `via_device_id` `Invalid device info` (all 42 Zigbee child devices blocked):** Registers parent hub/gateway devices in Home Assistant's device registry first and looks up their Home Assistant registry UUID via `device_registry.async_get_device_id_by_identifier()` before assigning `via_device_id` (instead of passing a `(DOMAIN, parent_did)` tuple, which `via_device_id` rejects).
- **Fixes `query.resource.value` `code=303` (`Request params type error`):** Sends `data` in Aqara's documented object format `{"resources": [{"subjectId": did, "resourceIds": [...]}]}` and skips devices with empty `resourceIds` (plus falls back to `spec.query.trait` for Matter/spec devices like `aqara.matter.*`).

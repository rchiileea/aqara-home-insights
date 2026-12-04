# Aqara Home Insights (v0.09)

Pulls positions (homes/rooms), gateways/hubs, bound Zigbee child devices, device resources/attributes, contact states (`open` / `closed`), door lock states (`locked` / `unlocked`), switch/light `on` / `off` states, color values, and unlock buttons from the **Aqara Open API**.

## What v0.09 Fixes

- **Fixes `query.resource.value` `data不能为空` (`code=302`) error:** Sends `data` directly as a top-level list of `{"subjectId": did, "resourceIds": [...]}` items (the documented Aqara Open API `data` array format) rather than wrapping it inside `{"resources": ...}` which Aqara rejected as empty `data`.
- **Removes deprecated `via_device` in `DeviceInfo`:** Uses `via_device_id` instead of `via_device` in `sensor.py` and `button.py` to eliminate the Home Assistant Core `2027.8.0` deprecation warning.
- **Adds `on` / `off` state sensors and `color` sensors/attributes:** Exposes **Power State** (`on` / `off`) for switch/plug/light resources and **Color** sensors/attributes for color resources, alongside **Contact State** (`open` / `closed`), **Lock State** (`locked` / `unlocked`), and **Unlock** buttons.

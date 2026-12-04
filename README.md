# Aqara Home Insights (v0.07)

Pulls positions (homes/rooms), gateways/hubs, bound Zigbee child devices, resources/attributes, contact states (`open` / `closed`), door lock states (`locked` / `unlocked`), and remote unlock buttons from the **Aqara Open API**.

## What v0.07 Adds

- **Contact sensor & door lock states:** Maps contact/magnet and lock resources into `open` / `closed` and `locked` / `unlocked` sensor states in addition to raw resource sensors and metadata attributes.
- **Unlock button entities (`button.py`):** Adds `Platform.BUTTON` using `write.resource.device` for discovered lock/door-lock models when supported by the model and opened in the Aqara Developer Console.
- **Device & resource discovery:** Queries `query.position.info`, `query.device.info`, `query.device.subInfo`, and `query.resource.value` with automatic `config.auth.refreshToken` renewal.

"""Constants for Aqara Home Insights."""

DOMAIN = "aqara_home_insights"
VERSION = "0.11"

CONF_APP_ID = "app_id"
CONF_KEY_ID = "key_id"
CONF_APP_KEY = "app_key"
CONF_REGION = "region"
CONF_ACCOUNT = "account"
CONF_AUTH_CODE = "auth_code"
CONF_OPEN_ID = "open_id"
CONF_ACCESS_TOKEN = "access_token"
CONF_REFRESH_TOKEN = "refresh_token"
CONF_EXPIRES_IN = "expires_in"

DEFAULT_SCAN_INTERVAL = 120

# Known Aqara product model prefixes -> product family & exposed capability types
MODEL_FAMILY_MAP: dict[str, tuple[str, list[str]]] = {
    "lumi.motion.": ("Motion Sensor", ["motion", "illuminance", "battery"]),
    "lumi.sensor_motion": ("Motion Sensor", ["motion", "illuminance", "battery"]),
    "lumi.sensor_occupy": ("Presence Sensor", ["presence", "illuminance", "motion"]),
    "lumi.presence.": ("Presence Sensor", ["presence", "illuminance", "motion"]),
    "lumi.magnet.": ("Door and Window Sensor", ["contact", "battery"]),
    "lumi.sensor_magnet": ("Door and Window Sensor", ["contact", "battery"]),
    "lumi.vibration.": ("Vibration Sensor", ["vibration", "tilt", "battery"]),
    "lumi.sensor_wleak": ("Water Leak Sensor", ["water_leak", "battery"]),
    "lumi.sensor_ht": ("Temperature & Humidity Sensor", ["temperature", "humidity", "battery"]),
    "lumi.weather": ("Temperature, Humidity & Pressure Sensor", ["temperature", "humidity", "pressure", "battery"]),
    "lumi.airrtc.": ("Thermostat / HVAC Controller", ["temperature", "target_temperature", "hvac_mode"]),
    "lumi.lock.": ("Smart Lock", ["lock_state", "unlock"]),
    "aqara.lock.": ("Smart Lock", ["lock_state", "unlock"]),
    "lumi.switch.": ("Smart Switch", ["power_state", "energy"]),
    "lumi.plug.": ("Smart Plug", ["power_state", "energy", "power"]),
    "lumi.light.": ("Smart Light", ["power_state", "color", "brightness"]),
    "lumi.curtain.": ("Curtain / Roller Motor", ["position", "motor_state"]),
    "lumi.camera.": ("Smart Camera", ["camera"]),
    "aqara.camera.": ("Smart Camera", ["camera"]),
    "lumi.gateway.": ("Aqara Hub / Gateway", ["gateway"]),
    "lumi.hub.": ("Aqara Hub / Gateway", ["gateway"]),
}

# Exact model overrides where Aqara model IDs need explicit product naming
EXACT_MODEL_MAP: dict[str, tuple[str, list[str]]] = {
    "lumi.motion.ac02": ("Motion Sensor P1", ["motion", "illuminance", "battery"]),
    "lumi.vibration.agl01": ("Vibration Sensor T1", ["vibration", "battery"]),
    "lumi.sensor_magnet.aq2": ("Door and Window Sensor", ["contact", "battery"]),
    "lumi.airrtc.aeu005": ("Radiator Thermostat W600", ["temperature", "target_temperature", "hvac_mode", "battery"]),
    "aqara.matter.4447_8195": ("Motion Sensor P2", ["motion", "illuminance", "battery"]),
}

REGION_ENDPOINTS: dict[str, str] = {
    "ger": "https://open-ger.aqara.com",
    "usa": "https://open-usa.aqara.com",
    "sg": "https://open-sg.aqara.com",
    "kr": "https://open-kr.aqara.com",
    "ru": "https://open-ru.aqara.com",
    "cn": "https://open-cn.aqara.com",
}

DEV_PORTAL_URL = "https://developer.aqara.com/"
API_DOCS_URL = "https://opendoc.aqara.com/en/docs/developmanual/apiDocument/ResourceManagement.html"
REPO_README_URL = "https://github.com/your-github-username/aqara-home-insights"

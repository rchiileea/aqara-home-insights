"""Constants for Aqara Home Insights."""

DOMAIN = "aqara_home_insights"

CONF_APP_ID = "app_id"
CONF_KEY_ID = "key_id"
CONF_APP_KEY = "app_key"
CONF_REGION = "region"
CONF_ACCESS_TOKEN = "access_token"
CONF_REFRESH_TOKEN = "refresh_token"
CONF_ACCOUNT = "account"
CONF_AUTH_CODE = "auth_code"

DEFAULT_SCAN_INTERVAL = 120

REGION_ENDPOINTS: dict[str, str] = {
    "eu": "https://open-eu.aqara.com",
    "usa": "https://open-usa.aqara.com",
    "sg": "https://open-sg.aqara.com",
    "cn": "https://open-cn.aqara.com",
}

DEV_PORTAL_URL = "https://developer.aqara.com/"
API_DOCS_URL = "https://opendoc.aqara.com/"
REPO_README_URL = "https://github.com/your-github-username/aqara-home-insights#setting-up-your-aqara-developer-project"

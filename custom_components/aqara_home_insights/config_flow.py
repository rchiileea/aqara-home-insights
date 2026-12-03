"""Config flow for Aqara Home Insights."""
from __future__ import annotations

import hashlib
import logging
import time
from typing import Any
import uuid

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import (
    API_DOCS_URL,
    CONF_ACCESS_TOKEN,
    CONF_APP_ID,
    CONF_APP_KEY,
    CONF_KEY_ID,
    CONF_REFRESH_TOKEN,
    CONF_REGION,
    DEV_PORTAL_URL,
    DOMAIN,
    REGION_ENDPOINTS,
    REPO_README_URL,
)

_LOGGER = logging.getLogger(__name__)


def _build_aqara_headers(
    app_id: str,
    key_id: str,
    app_key: str,
    access_token: str = "",
) -> dict[str, str]:
    """Build signed request headers for Aqara Open API calls."""
    timestamp_ms = str(int(time.time() * 1000))
    nonce = str(uuid.uuid4())
    sign_payload = f"Accesstoken={access_token}&Appid={app_id}&Keyid={key_id}&Nonce={nonce}&Time={timestamp_ms}{app_key}"
    sign = hashlib.md5(sign_payload.encode("utf-8")).hexdigest().lower()
    return {
        "Content-Type": "application/json",
        "Appid": app_id,
        "Keyid": key_id,
        "Nonce": nonce,
        "Time": timestamp_ms,
        "Sign": sign,
        "Accesstoken": access_token,
    }


class AqaraHomeInsightsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Aqara Home Insights."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial setup popup."""
        errors: dict[str, str] = {}

        if user_input is not None:
            app_id = user_input[CONF_APP_ID].strip()
            key_id = user_input[CONF_KEY_ID].strip()
            app_key = user_input[CONF_APP_KEY].strip()
            region = user_input[CONF_REGION]
            access_token = (user_input.get(CONF_ACCESS_TOKEN) or "").strip()
            refresh_token = (user_input.get(CONF_REFRESH_TOKEN) or "").strip()

            if not app_id or not key_id or not app_key:
                errors["base"] = "missing_credentials"
            else:
                endpoint = REGION_ENDPOINTS[region]
                headers = _build_aqara_headers(app_id, key_id, app_key, access_token)
                body = {
                    "intent": "query.device.list",
                    "data": {},
                }
                try:
                    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                        async with session.post(f"{endpoint}/v3.0/open/api", headers=headers, json=body) as resp:
                            if resp.status >= 500:
                                errors["base"] = "cannot_connect"
                except Exception:
                    errors["base"] = "cannot_connect"

            if not errors:
                unique_id = f"{DOMAIN}_{region}_{app_id}"
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Aqara Home ({region.upper()})",
                    data={
                        CONF_REGION: region,
                        CONF_APP_ID: app_id,
                        CONF_KEY_ID: key_id,
                        CONF_APP_KEY: app_key,
                        CONF_ACCESS_TOKEN: access_token,
                        CONF_REFRESH_TOKEN: refresh_token,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_REGION, default="ger"): vol.In(
                    {
                        "ger": "Europe (open-ger.aqara.com)",
                        "usa": "North America (open-usa.aqara.com)",
                        "sg": "Singapore (open-sg.aqara.com)",
                        "kr": "South Korea (open-kr.aqara.com)",
                        "ru": "Russia (open-ru.aqara.com)",
                        "cn": "China Mainland (open-cn.aqara.com)",
                    }
                ),
                vol.Required(CONF_APP_ID): str,
                vol.Required(CONF_KEY_ID): str,
                vol.Required(CONF_APP_KEY): str,
                vol.Optional(CONF_ACCESS_TOKEN, default=""): str,
                vol.Optional(CONF_REFRESH_TOKEN, default=""): str,
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "portal_url": DEV_PORTAL_URL,
                "docs_url": API_DOCS_URL,
                "readme_url": REPO_README_URL,
            },
        )

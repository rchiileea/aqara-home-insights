"""Config flow for Aqara Home Insights with built-in auth code and token exchange."""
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
    CONF_ACCOUNT,
    CONF_APP_ID,
    CONF_APP_KEY,
    CONF_AUTH_CODE,
    CONF_EXPIRES_IN,
    CONF_KEY_ID,
    CONF_OPEN_ID,
    CONF_REFRESH_TOKEN,
    CONF_REGION,
    DEV_PORTAL_URL,
    DOMAIN,
    REGION_ENDPOINTS,
    REPO_README_URL,
)

_LOGGER = logging.getLogger(__name__)


def build_aqara_headers(
    app_id: str,
    key_id: str,
    app_key: str,
    access_token: str = "",
) -> dict[str, str]:
    """Build signed request headers for Aqara Open API calls."""
    timestamp_ms = str(int(time.time() * 1000))
    nonce = str(uuid.uuid4())
    sign_payload = (
        f"Appid={app_id}&Keyid={key_id}&Nonce={nonce}&Time={timestamp_ms}{app_key}"
    )
    if access_token:
        sign_payload = f"Accesstoken={access_token}&{sign_payload}"
    sign = hashlib.md5(sign_payload.lower().encode("utf-8")).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "Appid": app_id,
        "Keyid": key_id,
        "Nonce": nonce,
        "Time": timestamp_ms,
        "Sign": sign,
    }
    if access_token:
        headers["Accesstoken"] = access_token
    return headers


async def post_aqara_api(
    endpoint: str,
    app_id: str,
    key_id: str,
    app_key: str,
    intent: str,
    data: dict[str, Any],
    access_token: str = "",
    timeout_s: float = 12.0,
) -> dict[str, Any]:
    """Send a signed POST request to Aqara Open API v3.0."""
    headers = build_aqara_headers(app_id, key_id, app_key, access_token)
    payload = {"intent": intent, "data": data}
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=timeout_s)
    ) as session:
        async with session.post(
            f"{endpoint}/v3.0/open/api", headers=headers, json=payload
        ) as resp:
            if resp.status >= 500:
                raise ConnectionError(f"Aqara API HTTP {resp.status}")
            body = await resp.json(content_type=None)
            if isinstance(body, dict) and resp.status >= 400 and "code" not in body:
                body["code"] = resp.status
                body.setdefault("message", f"HTTP {resp.status}")
            return body


class AqaraHomeInsightsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Aqara Home Insights."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow state."""
        self._pending: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 1: Collect credentials/account, send auth code or use token."""
        errors: dict[str, str] = {}

        if user_input is not None:
            region = user_input[CONF_REGION]
            app_id = user_input[CONF_APP_ID].strip()
            key_id = user_input[CONF_KEY_ID].strip()
            app_key = user_input[CONF_APP_KEY].strip()
            account = (user_input.get(CONF_ACCOUNT) or "").strip()
            access_token = (user_input.get(CONF_ACCESS_TOKEN) or "").strip()
            refresh_token = (user_input.get(CONF_REFRESH_TOKEN) or "").strip()

            if not app_id or not key_id or not app_key:
                errors["base"] = "missing_credentials"
            elif not account and not access_token:
                errors["base"] = "missing_account_or_token"
            else:
                endpoint = REGION_ENDPOINTS[region]
                if access_token:
                    unique_id = f"{DOMAIN}_{region}_{account or app_id}"
                    await self.async_set_unique_id(unique_id)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=f"Aqara Home ({account or region.upper()})",
                        data={
                            CONF_REGION: region,
                            CONF_APP_ID: app_id,
                            CONF_KEY_ID: key_id,
                            CONF_APP_KEY: app_key,
                            CONF_ACCOUNT: account,
                            CONF_ACCESS_TOKEN: access_token,
                            CONF_REFRESH_TOKEN: refresh_token,
                        },
                    )

                try:
                    raw = await post_aqara_api(
                        endpoint=endpoint,
                        app_id=app_id,
                        key_id=key_id,
                        app_key=app_key,
                        intent="config.auth.getAuthCode",
                        data={"account": account, "accountType": 0},
                    )
                except Exception as err:
                    _LOGGER.error("Aqara getAuthCode connection error: %s", err)
                    errors["base"] = "cannot_connect"
                else:
                    if str(raw.get("code")) == "0":
                        self._pending = {
                            CONF_REGION: region,
                            CONF_APP_ID: app_id,
                            CONF_KEY_ID: key_id,
                            CONF_APP_KEY: app_key,
                            CONF_ACCOUNT: account,
                            CONF_REFRESH_TOKEN: refresh_token,
                        }
                        return await self.async_step_auth_code()
                    _LOGGER.error(
                        "Aqara getAuthCode failed (code=%s, message=%s): %s",
                        raw.get("code"),
                        raw.get("message"),
                        raw,
                    )
                    errors["base"] = "auth_code_failed"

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
                vol.Optional(CONF_ACCOUNT, default=""): str,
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

    async def async_step_auth_code(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Step 2: Exchange verification code for access and refresh tokens."""
        errors: dict[str, str] = {}
        account = self._pending.get(CONF_ACCOUNT, "")

        if user_input is not None:
            auth_code = user_input[CONF_AUTH_CODE].strip()
            endpoint = REGION_ENDPOINTS[self._pending[CONF_REGION]]
            try:
                raw = await post_aqara_api(
                    endpoint=endpoint,
                    app_id=self._pending[CONF_APP_ID],
                    key_id=self._pending[CONF_KEY_ID],
                    app_key=self._pending[CONF_APP_KEY],
                    intent="config.auth.getToken",
                    data={
                        "account": account,
                        "accountType": 0,
                        "authCode": auth_code,
                    },
                )
            except Exception as err:
                _LOGGER.error("Aqara getToken connection error: %s", err)
                errors["base"] = "cannot_connect"
            else:
                result = raw.get("result") or {}
                access_token = str(result.get("accessToken") or "").strip()
                refresh_token = str(
                    result.get("refreshToken") or self._pending.get(CONF_REFRESH_TOKEN, "")
                ).strip()
                open_id = str(result.get("openId") or "").strip()
                expires_in = result.get("expiresIn")

                if str(raw.get("code")) == "0" and access_token:
                    unique_id = f"{DOMAIN}_{self._pending[CONF_REGION]}_{open_id or account}"
                    await self.async_set_unique_id(unique_id)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=f"Aqara Home ({account})",
                        data={
                            **self._pending,
                            CONF_OPEN_ID: open_id,
                            CONF_ACCESS_TOKEN: access_token,
                            CONF_REFRESH_TOKEN: refresh_token,
                            CONF_EXPIRES_IN: expires_in,
                        },
                    )
                _LOGGER.error(
                    "Aqara getToken failed (code=%s, message=%s): %s",
                    raw.get("code"),
                    raw.get("message"),
                    raw,
                )
                errors["base"] = "token_failed"

        return self.async_show_form(
            step_id="auth_code",
            data_schema=vol.Schema({vol.Required(CONF_AUTH_CODE): str}),
            errors=errors,
            description_placeholders={"account": account},
        )

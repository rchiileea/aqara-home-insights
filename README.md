# Aqara Home Insights (v0.05)

Pulls positions (homes/rooms), gateways/hubs, bound Zigbee child devices, and device attributes from the **Aqara Open API** into Home Assistant using:
- Two-step verification-code authentication (`config.auth.getAuthCode` and `config.auth.getToken`)
- Automatic token renewal (`config.auth.refreshToken`)
- Documented Open API discovery intents (`query.position.info`, `query.device.info`, and `query.device.subInfo`)

## Setting Up Your Aqara Developer Project

1. **Open the Aqara Developer Portal:** Sign in at [Aqara Developer Console](https://developer.aqara.com/) and review the [Aqara Open API Documentation](https://opendoc.aqara.com/en/docs/developmanual/authManagement/aqaraauthMode.html).
2. **Create a Project:** Go to **Project Management -> Create Project**, enter a project name and description, and note your **App ID**, **Key ID**, and **App Key** from **Key management** (do not use the Message push `secretKey` as your API `App Key`).
3. **Pick Your Server Region:** Choose the regional Open API base URL that matches the server where your **Aqara Home** mobile app account is hosted (`https://open-ger.aqara.com` for Europe, `https://open-usa.aqara.com` for North America, `https://open-sg.aqara.com` for Singapore, `https://open-kr.aqara.com` for South Korea, `https://open-ru.aqara.com` for Russia, or `https://open-cn.aqara.com` for China Mainland).
4. **Authorize Your Aqara Account Inside Home Assistant:**
   * Step 1 of the add-integration popup asks for **Region**, **App ID**, **Key ID**, **App Key**, and your **Aqara Account** (email or phone number). Submitting Step 1 sends a 10-minute verification code via `config.auth.getAuthCode` (`accountType: 0`).
   * Step 2 asks for the **Verification Code** you received and exchanges it via `config.auth.getToken` for an `accessToken` and `refreshToken`.
   * You can also enter an existing `accessToken` directly on Step 1 if you already have one.

## Installing in Home Assistant

1. Copy `custom_components/aqara_home_insights` into `/config/custom_components/aqara_home_insights` (or install via Marketplace / custom GitHub repository).
2. Restart Home Assistant.
3. Go to **Settings -> Devices & Services -> Add Integration**, search for **Aqara Home Insights**, and follow the setup popup hints and links.

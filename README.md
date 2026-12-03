# Aqara Home Insights

Pulls hubs, bound Zigbee child devices, and device resources from the **Aqara Open API** into Home Assistant—creating devices and sensors/entities under **Aqara Home Insights**.

## Setting Up Your Aqara Developer Project

1. **Open the Aqara Developer Portal:** Sign in at [Aqara Developer Console](https://developer.aqara.com/) and review the [Aqara Open API Documentation](https://opendoc.aqara.com/).
2. **Create a Project:** Go to **Project Management -> Create Project**, enter a project name and description, and note your **App ID**, **Key ID**, and **App Key** once created/approved.
3. **Pick Your Server Region:** Choose the regional Open API base URL that matches the server where your **Aqara Home** mobile app account is hosted (for example, `https://open-eu.aqara.com` for Europe, `https://open-usa.aqara.com` for North America, or `https://open-sg.aqara.com` for Singapore).
4. **Link Your Aqara Home Account:** In your developer project, bind/authorize your Aqara Home account (or request the verification code / token for the linked Aqara account) so the API can read your hubs and connected Zigbee devices.

## Installing in Home Assistant

1. Copy `custom_components/aqara_home_insights` into `/config/custom_components/aqara_home_insights` (or install via Marketplace / custom GitHub repository).
2. Restart Home Assistant.
3. Go to **Settings -> Devices & Services -> Add Integration**, search for **Aqara Home Insights**, and follow the setup popup hints and links.

## Notes on Zigbee Devices

* Cloud polling exposes hubs and Zigbee child devices visible to your Aqara Home account/project, subject to Aqara Open API permissions and cloud availability.
* For local control without cloud dependency, consider Matter bridging or Zigbee2MQTT / ZHA depending on your hardware setup.

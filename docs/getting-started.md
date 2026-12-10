---
title: Getting started
nav_order: 2
---

# Getting started

This takes about five minutes, and you only do it once.

## What you need

- Indigo 2022.1 or later.
- One or more water leak sensors that already work in Indigo — Zigbee sensors, Z-Wave sensors, or any other kind that shows as on when it is wet.
- At least one way for the plugin to reach you, and ideally both:
  - the **Pushover** plugin for Indigo, from the Indigo Plugin Store, installed, enabled and set up to send to your phone, and
  - Indigo's own **Email+** plugin, which comes with Indigo, with an outgoing mail account set up in it.

## 1. Install the plugin

1. Go to the [Releases page](https://github.com/Highsteads/WaterLeakMonitor/releases/latest) and download `WaterLeakMonitor.indigoPlugin.zip`
2. Unzip the downloaded file — you will get `WaterLeakMonitor.indigoPlugin`
3. Double-click `WaterLeakMonitor.indigoPlugin` — Indigo will install it automatically

Indigo asks whether to enable the plugin. Say yes.

## 2. Fill in the settings

Open **Plugins → Water Leak Monitor → Configure**.

1. In **Leak sensors**, click each leak sensor you want watched. Hold Command while you click to pick more than one. The plugin watches nothing until you pick at least one.
2. Type the address the email alerts should go to into **Alert Email Address**.
3. Leave the rest as they are to start with, and click **Save**. The settings for shutting a valve or running an action group on a leak can wait until the alerts work.

Every setting is explained on the [Settings](settings.md) page, which also shows how to keep the email address in a shared file instead.

## 3. Check it works

When you click **Save**, the Event Log says **Plugin configuration updated**, and the new settings are in use straight away.

Now choose **Plugins → Water Leak Monitor → Send Test Alert (verify Pushover + email)**. Your phone should show a Pushover message titled **Water leak test** and your inbox an email, both with **(TEST)** after the sensor's name. The Event Log says whether each one was handed over.

Each time the plugin starts, the Event Log says how many sensors it is watching. **Show Plugin Info** in the Plugins menu lists them by name, with the email address it is using.

If the test does not arrive, the [When something goes wrong](troubleshooting.md) page goes through the usual causes.

## If you are upgrading from 1.10 or earlier

Nothing needs doing. The sensor number you typed into the old **Leak Sensor Device ID** box is still watched, in the box now called **Also watch sensor ID**, and the alerts go out as before. You can pick more sensors in the new list whenever you like.

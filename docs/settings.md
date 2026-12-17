---
title: Settings
nav_order: 5
---

# Settings

All the settings are in one place. Open them with **Plugins → Water Leak Monitor → Configure**. A change takes effect as soon as you click **Save**.

## Which sensors to watch

| Setting | What it does |
|---|---|
| **Leak sensors** | Every sensor in Indigo that could be a leak sensor. Click one to pick it, and hold Command while you click to pick more. Each one is watched on its own, and each alert names the sensor that found water. |
| **Also watch sensor ID** | The ID number of one more sensor. This was the only way to choose a sensor before version 1.11.0, and a number already in it is still watched, so an upgrade carries on as before. You can leave it as it is, or pick the sensor in the list above and empty this box. **Save** refuses something that is not a number or an ID no device has. |

A sensor chosen in a [Water Leak Status device](triggers.md) is watched too. If no sensor is chosen anywhere, the plugin watches nothing and says so once in the Event Log.

## Who to tell

| Setting | What it does |
|---|---|
| **Alert Email Address** | The address the email alerts go to. If the shared `IndigoSecrets.py` file described below holds an address, that one is used instead and this box is ignored. |
| **Email Subject** | The subject line of the email alerts. It starts as `[URGENT ALERT] Water Leak Detected`, and a blank box goes back to that. |
| **Re-alert every (minutes)** | While a sensor stays wet, the plugin sends the alerts again this often, but never more often than every ten minutes, so 1 to 9 work as 10. Nought, the starting value, means one alert per leak. **Save** refuses anything that is not a whole number. |
| **Leak alert priority** | **High**, the starting choice, or **Emergency**, which Pushover repeats every ten minutes until you acknowledge it. |
| **Also send Pushover to user key** | A second person's Pushover user key. Every message goes to them as well. `WATERLEAK_PUSHOVER_USER2` in `IndigoSecrets.py` is used first if it is there. |
| **Tell me when it is dry again** | Sends a normal-priority message when a confirmed leak has read dry for a minute. Off to start with. |
| **Warn if not heard from for (days)** | A message once a sensor has said nothing to Indigo for this many days. Nought, the starting value, turns it off. |
| **Warn when battery is at or below (%)** | A message once a sensor's battery reading is this low. Nought turns it off. |
| **Warn when a leak sensor reads below (degrees)** | A frost warning. Blank, the starting value, turns it off. When a sensor's own temperature drops below this figure you get one normal-priority message, and another when it is back a degree above it. A sensor gets at most one warning every six hours. The figure is in whatever units the sensor reports, so 3 means 3 degrees Celsius for a Zigbee2MQTT sensor. A sensor that reports no temperature is skipped, and **Show Plugin Info** lists it. Built from the documents, not yet proven on a cold night here. |

## What to do about a leak

These are all optional. Each happens once for each confirmed leak, straight away, whether or not the alerts get through. The plugin never turns anything back on by itself, so once the leak is dealt with you open the valve or switch the plug back on yourself.

| Setting | What it does |
|---|---|
| **Shut-off device** | A device to switch when a leak is confirmed: a water valve, or a smart plug feeding a washing machine or dishwasher. The list holds the switches, plugs and dimmers in Indigo. **Nothing**, the starting choice, switches nothing. |
| **To shut it off** | Whether to turn that device off or on. Most valves close when turned off, and a plug cuts the power when turned off, so leave it on **Turn it off** unless your valve closes when turned on. |
| **Run action group** | An Indigo action group to run as well, such as one that flashes the lights or speaks a warning. **None** runs nothing. |

The shut-off uses Indigo's own on and off commands, the same as clicking the device in Indigo, but I have no valve to prove it on. Try it once by hand, by pouring a little water on a sensor, before you rely on it, and I would be glad to hear how it went on the [GitHub page](https://github.com/Highsteads/WaterLeakMonitor/issues). For a different response per sensor, use the [triggers](triggers.md).

## The rest

| Setting | What it does |
|---|---|
| **Enable Debug Logging** | Adds extra lines to the Event Log for chasing a problem, such as a note when a sensor drops out for a moment too short to message you about. Leave it unticked day to day. |

The two-second check and the five-second wait before an alert are fixed, and are not settings.

## Keeping the email address in one file

If you run several of my plugins, you can keep the alert address in one shared file instead of typing it into the plugin. The file is called `IndigoSecrets.py` and lives in `/Library/Application Support/Perceptive Automation/`.

A blank copy, `IndigoSecrets_example.py`, comes inside the plugin. To use it:

1. Copy `IndigoSecrets_example.py` to `/Library/Application Support/Perceptive Automation/`.
2. Rename the copy `IndigoSecrets.py`.
3. Fill in the line `WATERLEAK_ALERT_EMAIL = ""` with your address between the quotes.
4. Restart the plugin, as it reads the file when it starts.

When the file has an address, it is used, whatever the Configure box says. The file can also hold `WATERLEAK_PUSHOVER_USER2`, a second person's Pushover user key, which is used before the Configure box in the same way. This plugin needs nothing else from the file.

If neither the file nor the Configure box has an address, the Event Log shows a red line saying no alert email is configured, each time the plugin starts. Pushover alerts still go out.

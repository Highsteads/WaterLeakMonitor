---
title: Version history
nav_order: 9
---

# Version history

The newest version is at the top.

## 1.11.0 — 10 December 2026

- **Watch as many leak sensors as you like.** Pick them from a list in **Configure**. Each one is checked on its own, and each alert names the sensor that found water. The number in the old **Leak Sensor Device ID** box (now **Also watch sensor ID**) is still watched, so an upgrade needs nothing doing.
- **Do something about a leak, not just send a message.** On a confirmed leak the plugin can switch off a valve or a plug, and run an action group. It does this once per leak, whether or not the alerts get through, says in the alert what it did, and never turns anything back on. This has not yet been proven on a real valve.
- **A Water Leak Status device** that reads on while a leak is confirmed, for one sensor or all of them, with states for which sensors are leaking, since when, and which are not answering.
- **Four triggers**: Leak Confirmed, Leak Cleared (dry again), Sensor Not Answering and Sensor Answering Again, each for any sensor or one in particular.
- The leak alert is written in plain sentences, such as "Kitchen Under Sink found water at 3:42pm", instead of "LEAK DETECTED" and "Status: ACTIVE".
- While the plugin waits five seconds to look at a wet sensor again, it carries on watching the others.

## 1.10.3 — 30 November 2026

Housekeeping only: nothing changes in how the plugin works. The test files moved out of the plugin bundle into the repository's tests folder, so the bundle holds only what Indigo runs.

## 1.10.2 — 1 November 2026

- When the plugin re-checks a leak five seconds after first seeing it, it now treats a sensor you have disabled in Indigo the same way as one that has stopped answering. Before, it only checked for an error, so a disabled sensor's last reading could still confirm a leak. Nothing else changed.

## 1.10.1 — 1 November 2026

- Turning **Timestamps in Log** off now stays off. Indigo can hand a saved setting back as the word "false", which the plugin read as "on". The **Show Debug Info** setting is read the same careful way now too. Nothing else changed.

## 1.10.0 — 27 September 2026

- If your leak sensor stops answering Indigo, or you disable it, the plugin now tells you with a line in the Event Log, a Pushover message and an email. It tells you again when the sensor is back. A sensor that keeps dropping in and out sends no more than one of these every half an hour.
- The **Leak Sensor Device ID** box starts empty. It used to start with the number of my own sensor, which does not exist on anyone else's system, so a new install filled the Event Log with a red "Leak sensor not found" line every two seconds. An empty box now means no sensor has been chosen, and the Event Log says so once.
- If the number in the box matches no device, the red "Leak sensor not found" line now comes once an hour instead of every two seconds.
- If you upgrade and had never changed that box, open **Configure** and paste in your sensor's number, as the plugin watches nothing until you do.

## 1.9.3 — 11 September 2026

The plugin carries a note of where its code lives on GitHub, the same way other Indigo plugins do. Nothing else changed.

## 1.9.2 — 7 September 2026

The settings window had been stretched wider than it could show, so the help text beside a setting was cut off part way through. The long help now sits in a paragraph of its own, which wraps. No setting or behaviour changed.

## 1.9.1 — 21 July 2026

A tidy-up of the code shared with my other plugins. A log line can no longer come out with the time printed twice.

## 1.9 — 18 July 2026

- **Send Test Alert** in the Plugins menu sends a Pushover message and an email marked TEST, so you can check both reach you without a real leak.
- **Re-alert every (minutes)** is a new setting that sends the alerts again while the sensor stays wet. It starts at nought, which means one alert per leak.
- **Show Plugin Info** also lists the sensor being watched, the alert email address and the repeat-alert setting.
- The starting email subject no longer names my own bathroom boiler.

## 1.8 — 18 July 2026

- **A confirmed leak is never treated as dealt with until an alert has gone out.** Before, a leak whose email and Pushover message both failed was counted as sent, and no alert ever arrived. Now the plugin tries again every minute while the sensor is wet.
- One unexpected error can no longer stop the plugin watching the sensor.
- A leak that read dry for a moment during the five-second check is no longer missed.
- Z-Wave and other sensors that show water as **on** are watched. Before, only Zigbee sensors with a water leak reading were.
- The alerts name your own sensor, rather than always saying Bathroom Boiler.

## 1.7 — 5 June 2026

Anything that is not a number in **Leak Sensor Device ID** no longer stops the plugin starting or the settings saving. The plugin goes back to its starting number instead.

## 1.6 — 23 May 2026

Every log line starts with the time to the thousandth of a second, with a menu item to turn that off.

## 1.5 — 13 May 2026

- The sensor and the alert email address are set in **Plugins → Water Leak Monitor → Configure**. Before, they were written into the plugin's code, so it only worked with my own sensor.
- The alert email address can be kept in the shared `IndigoSecrets.py` file.
- The plugin's identity inside Indigo changed with this version.

## 1.4 — 9 April 2026

The first version on GitHub. It watched one Zigbee leak sensor every two seconds, checked a second time five seconds later, and sent a Pushover message and an email.

Earlier versions are not recorded.

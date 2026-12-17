---
title: Home
nav_order: 1
---

# Water Leak Monitor for Indigo

This plugin lets [Indigo](https://www.indigodomo.com) keep watch on the water leak sensors you already have, as many as you like, and tell you straight away when one finds water. The moment a sensor reads wet, the plugin waits five seconds and checks again, and if it is still wet it sends you a Pushover message on your phone and an email naming the sensor. It can also shut a valve or a plug and run an action group.

I use it on the leak sensor by the boiler in the bathroom, where a slow drip could go unseen for days.

You pick your sensors once, in its settings, and it watches from then on. If you want a leak on a control page, or Indigo to act on one in its own way, there is a status device and four triggers as well.

## What it does for you

- **Checks each of your leak sensors every two seconds**, whether Zigbee, Z-Wave or another kind that Indigo shows as on when it is wet.
- **Checks a second time before it alerts**, five seconds later, so a sensor that reads wet for a moment and then dry again does not wake you for nothing.
- **Sends a Pushover message and an email** naming the sensor and the time. The Pushover message goes at high priority and makes the phone vibrate.
- **Can shut the water off**: switch a valve or a plug and run an action group when a leak is confirmed, and say in the alert that it has.
- **Shows the state of things on a status device**, and offers four triggers: leak confirmed, dry again, sensor not answering and sensor answering again.
- **Keeps trying if an alert cannot be sent.** If neither the email nor the Pushover message goes out, the plugin tries again every minute for as long as the sensor is wet, so a real leak is never lost because your mail was down.
- **Can repeat the alert** every so many minutes while the sensor stays wet, if you ask it to.
- **Sends a test alert** from the Plugins menu, so you can check your phone and inbox get it without pouring water on the sensor.
- **Gets ready for the next leak** once the sensor reads dry again.
- **Lets you acknowledge a leak** to stop the repeat alerts, or **pause a sensor** for up to a day while you mop up, and keeps a **history** of the last 20 leaks.
- **Can warn of frost** from a sensor's own temperature, and **names the room** in the alert from the sensor's device folder.

## Where to go next

| If you want to... | Read |
|---|---|
| Install the plugin and point it at your sensor | [Getting started](getting-started.md) |
| See what the alerts look like | [The alerts](alerts.md) |
| Understand what the plugin is doing behind the scenes | [How it works](how-it-works.md) |
| Know what every setting does | [Settings](settings.md) |
| Show leaks on a control page, or act on them with triggers | [Status device and triggers](triggers.md) |
| Know what each item in the Plugins menu does | [The plugin menu](plugin-menu.md) |
| Sort out a problem | [When something goes wrong](troubleshooting.md) |
| See what changed in each version | [Version history](changelog.md) |

## Download

The latest version is always on the [Releases page](https://github.com/Highsteads/WaterLeakMonitor/releases/latest).

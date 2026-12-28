# Water Leak Monitor for Indigo

**Watch your water leak sensors from Indigo, get a Pushover message and an email the moment one finds water, and have a valve or plug shut off.**

**Version:** 1.13.1 | **Author:** CliveS & Claude | **Needs:** Indigo 2022.1 or later, a leak sensor in Indigo, and the Pushover plugin or Email+ set up

**[Read the full guide](https://highsteads.github.io/WaterLeakMonitor/)** — setting up, what the alerts look like, and what to do when something goes wrong.

---

## What it does

This plugin lets [Indigo](https://www.indigodomo.com) keep watch on the water leak sensors you already have, as many as you like. I use it on the sensor by the boiler in the bathroom, where a slow drip could go unseen for days.

- **Checks each of your leak sensors every two seconds,** each on its own, so one sensor with a problem never stops the others being watched.
- **Checks a second time before it alerts,** five seconds later, so a sensor that reads wet for a moment does not wake you for nothing.
- **Sends a Pushover message and an email** naming the sensor and the time, in plain sentences. The Pushover message goes at high priority and makes the phone vibrate.
- **Can shut the water off.** On a confirmed leak it can switch off a valve or a plug and run an action group, once per leak, and the alert says what it did. It never turns anything back on by itself.
- **A Water Leak Status device** for control pages, reading on while a leak is confirmed, for one sensor or all of them.
- **Four triggers:** Leak Confirmed, Leak Cleared, Sensor Not Answering and Sensor Answering Again, each for any sensor or one in particular.
- **Keeps trying if an alert cannot be sent.** If neither the email nor the Pushover message goes out, the plugin tries again every minute while the sensor is wet, so a real leak is never lost because your mail was down.
- **Can repeat the alert** every so many minutes while the sensor stays wet.
- **Remembers a confirmed leak through a restart,** so the shut-off and the action group never run twice for the same leak.
- **Optional extras, off to start with:** a message when it is dry again, a second person's Pushover key, Emergency priority, a warning when a sensor has been quiet for some days, and a low-battery warning.
- **Acknowledge a leak** from the Plugins menu or an action, which stops the repeat alerts without forgetting the leak, and **pause a sensor** for up to a day while you mop up or move it, with the pause kept through a restart.
- **Can warn you of frost** when a sensor that reports its own temperature drops below a figure you choose, and **names the room** in the alert when the sensor sits in an Indigo device folder.
- **Keeps a history** of the last 20 confirmed leaks, which **Show Leak History** writes to the Event Log in plain sentences.
- **Tells you when a sensor stops answering,** and again when it is back, so a flat battery cannot leave the house unwatched without you knowing.
- **Sends a test alert** from the Plugins menu, so you can check both reach you without a real leak, and can **simulate a whole leak** for one sensor. **Clear a Leak Record** forgets a leak on a sensor that will never read dry again.

## What it works with

- **Leak sensors:** Zigbee sensors added through Zigbee2MQTT, Z-Wave sensors, and any other leak sensor that Indigo shows as on when it is wet, as many as you like. Proven here on an Aqara Zigbee sensor. Z-Wave sensors are read from Indigo's own on and off, which the tests cover.
- **Shut-off:** any valve, plug or switch that Indigo can turn off or on. Built from Indigo's documents, not yet proven on a real valve, and that includes the check about 20 seconds later that the valve did turn off: please report how yours behaves.
- **Status device and triggers:** built on Indigo's own devices and triggers and covered by tests, not yet run on my own house, and that includes the status device's icons.
- **Freeze warning:** read from a sensor's own temperature, as Zigbee2MQTT shows it for sensors such as the Aqara one. Built from the documents, not yet proven on a cold night here.
- **Pushover:** the Pushover plugin for Indigo, from the Indigo Plugin Store.
- **Email:** Indigo's own Email+ plugin, with an outgoing mail account set up in it.

You need at least one of Pushover and Email+, and I recommend both.

## Installing

1. Go to the [Releases page](https://github.com/Highsteads/WaterLeakMonitor/releases/latest) and download `WaterLeakMonitor.indigoPlugin.zip`
2. Unzip the downloaded file — you will get `WaterLeakMonitor.indigoPlugin`
3. Double-click `WaterLeakMonitor.indigoPlugin` — Indigo will install it automatically

## Setting it up

1. Open **Plugins → Water Leak Monitor → Configure**, click each leak sensor you want watched in **Leak sensors** (hold Command to pick more than one), fill in **Alert Email Address**, and click **Save**.
2. Choose **Plugins → Water Leak Monitor → Send Test Alert (verify Pushover + email)**, and check your phone and inbox.
3. If you like, choose a valve or plug to shut off and an action group to run on a leak, in the same **Configure** window.

Upgrading from 1.10 or earlier needs nothing doing: the sensor number you typed in before is still watched.

The [full guide](https://highsteads.github.io/WaterLeakMonitor/) goes through each step, explains every setting, and covers what to do if something does not work.

## What's new

**v1.13.1** — A short leak that dried up while no alert could be sent is now told to you once, late, with its times. Pushover is tried again when it fails even if the email was accepted, and a valve that has stopped answering is no longer taken as closed.

**v1.13.0** — Five small things other leak systems have, and every one of them is off or unchanged until you use it, so an upgrade carries on exactly as before. **Acknowledge a Leak** stops the repeat alerts for a leak you already know about, while the leak stays on record. **Pause a Sensor** quietens one sensor for up to a day, and if it is still wet when the pause ends it is checked again from the start, so a real leak is still caught. There is an optional frost warning from a sensor's own temperature, the alert names the room when the sensor sits in a device folder, and **Show Leak History** lists the last 20 leaks.

**v1.12.1** — Fixes from an independent check of 1.12.0. Repeat alerts never come closer than ten minutes apart, so a Re-alert setting of 1 to 9 minutes repeats every ten, and an alert about an old leak gives its date. Simulate a Leak goes at normal priority and no longer calls itself a real leak, and the valve is read back after about 20 seconds, so a slow valve has time to close. Clear a Leak Record refuses a sensor that still reads wet. The record of confirmed leaks is written more safely.

**v1.12.0** — An alert that did not get through keeps trying even if the sensor drops out, and a confirmed leak is remembered through a restart so nothing runs twice. The shut-off is reported as told to turn off and checked about ten seconds later. A sensor that flaps no longer floods you with urgent alerts, and a sensor that goes wet and then silent sends a possible-leak alert. New optional settings, all off to start with: tell me when it is dry, a second Pushover person, Emergency priority, sensors not heard from for a number of days, and low battery. New **Simulate a Leak** and **Clear a Leak Record** menu items and action, and the status device shows its state and icon.

**v1.11.0** — Watch as many leak sensors as you like, shut a valve or plug off and run an action group on a confirmed leak, a Water Leak Status device and four triggers, and alerts in plain sentences. The sensor you watch now is still watched after the upgrade.

**v1.10.3** — Housekeeping only: nothing changes in how the plugin works. The test files moved out of the plugin bundle into the repository's tests folder, so the bundle holds only what Indigo runs.

**v1.10.2** — A leak sensor disabled during the five-second check is no longer read as if it were working. Nothing else changed.

**v1.10.1** — Turning **Timestamps in Log** off now stays off. Nothing else changed.

**v1.10.0** — The plugin now tells you when your leak sensor stops answering, and again when it is back. The sensor box in the settings starts empty instead of holding my own sensor's number.

**v1.9.3** — The plugin carries a note of where its code lives on GitHub, the same way other Indigo plugins do. Nothing else changed.

Every version is listed in the [version history](https://highsteads.github.io/WaterLeakMonitor/changelog.html).

## Authors & licence

Vibed into existence by **CliveS**, who knew what he wanted, argued until he got it, and tested it on a real house. Typed at inhuman speed by **Claude** (Anthropic), who mostly did as it was told.

© 2026 CliveS · [MIT licence](LICENSE) — copy it, fork it, bend it, break it, fix it, ship it. If it breaks, you get to keep both pieces.

---
title: Version history
nav_order: 9
---

# Version history

The newest version is at the top.

## 1.13.1 — 28 December 2026

Three fixes, all for the day when something else has gone wrong as well.

- **A leak that is over before any alert gets through is still told.** If the internet was down for the whole of a short leak, nobody ever heard of it unless they looked at the log. Now you get one message, **Earlier water leak at** *the sensor's name*, with when it was wet and when it was dry again. It waits while any sensor is wet, because a leak happening now comes first, it is kept through a restart, and it is given up after a week. It is only a message: nothing is shut off or run again for it.
- **A failed Pushover is tried again even if the email went.** Email+ accepts a message at once and sends it later, so with the internet down it says yes while Pushover fails, and that yes used to end the trying. The email is still sent only once.
- **A valve that is not answering is not taken as closed.** The check about 20 seconds after the shut-off could read the last state of a device in error and be satisfied with it. Now you get **Check** *the device's name* **now**. This is built from the documents and has not been proven on a real valve.

## 1.13.0 — 17 December 2026

Five small features that other leak systems have. The ideas came from Home Assistant's Alert integration, Grohe Sense, YoLink and SmartThings, and no code was taken from any of them. Each one is off or unchanged until you use it, so an upgrade changes nothing.

- **Acknowledge a Leak** (a menu item and an action) stops the repeat alerts for a confirmed leak, one sensor or all of them, without clearing it. The leak stays on record, the Water Leak Status device still shows it, and **Leak Cleared** still runs once the sensor has read dry for a minute. An acknowledgement is kept through a restart. Pushover's own Emergency acknowledgement on the phone is a separate thing and is not part of this.
- **Pause a Sensor** (a menu item and an action) quietens one sensor for 1 to 1,440 minutes: no alerts and nothing switched for it until the pause ends. A sensor that still reads wet then is checked again from the start, with the usual five-second second look, so a real leak is still caught. **Resume a Sensor** ends a pause early. A pause is kept through a restart, and the status device and **Show Plugin Info** say which sensors are paused and until when. A pause runs for the minutes you chose even across a clock change, and never lasts more than a day from now, even if the Mac's clock is set back. Pausing a sensor whose leak is still on record says so in the Event Log and on the status device, and if that leak's first alert has not got through yet, the pause does not stop it being tried.
- **Freeze warning:** a new optional setting, **Warn when a leak sensor reads below (degrees)**. It uses the sensor's own temperature, sends one normal-priority message when it drops below, one when it is a degree above again, and no more than one warning every six hours for each sensor. Built from the documents, not yet proven here.
- **The room in the alert:** when a sensor sits in an Indigo device folder, the alert says "in" that folder's name, unless the sensor's name already says it.
- **Leak history:** the last 20 confirmed leaks are kept, with when each was found, when it ended, how long it lasted, what was switched and whether an alert got through. **Show Leak History** writes them to the Event Log in plain sentences.
- Two new states on the Water Leak Status device: **Sensors paused** and **Sensors paused (names and until when)**.

## 1.12.1 — 17 December 2026

This came from an independent check of 1.12.0.

- **Repeat alerts respect the ten-minute floor.** Urgent messages for one sensor never come closer than ten minutes apart. 1.12.0 said so, but a **Re-alert every (minutes)** setting from 1 to 9 still repeated that often. Now those settings repeat every ten minutes, and a repeat counts as the urgent message, so a sensor that drops out and comes back wet seconds later does not send another.
- **A possible leak held back by that floor still says the sensor read wet** before it stopped answering, in the ordinary "Leak sensor not answering" message.
- **An alert about a leak from an earlier day gives its date,** such as "3:42pm on 14 December", not only how many hours ago.
- **Simulate a Leak** goes at normal Pushover priority, never Emergency, and its message no longer says both that it is a test and that it is a real leak. The valve check after it goes at normal priority too.
- **The valve is read back about 20 seconds after the command,** not ten, so a slow motorised valve has time to close, and the message says it "has not reported turning off yet". This has still not been proven on a real valve.
- **Clear a Leak Record refuses a sensor that still reads wet,** and says so in the Event Log. The **Leak Cleared** trigger now runs for a leak on a sensor no longer watched, as its description says.
- **The record of confirmed leaks is written more safely:** synced to disk before it replaces the old one, with a temporary file of its own, one save at a time.
- **No false warning** that a trigger will never run when Indigo starts the trigger before the Water Leak Status device that names its sensor.
- Long sensor or valve names can no longer push the possible-leak or valve-check message past Pushover's 1,024 characters.

## 1.12.0 — 17 December 2026

This came from a deep review of 1.11.0.

- **An alert that did not get through keeps trying,** even if the sensor drops out in the meantime. The message says when the leak was confirmed and that the sensor has since stopped answering.
- **A confirmed leak is remembered through a restart,** so the shut-off, the action group and the trigger do not run twice.
- **The shut-off is reported as told to turn off,** and about ten seconds later the plugin reads the device once. If it does not show the new state you get one more urgent message. The command is never sent twice. This has not yet been proven on a real valve.
- **A sensor that flicks between wet and dry no longer floods you.** A leak counts as dry only after a minute, and the urgent "still a leak" message comes no more than once every ten minutes.
- **A possible leak is reported** when a sensor reads wet and then stops answering before the second look.
- **New settings, all optional:** tell me when it is dry again, a second person's Pushover key, Emergency priority, a warning when a sensor has been quiet for a number of days, and a warning at a low battery level.
- **New menu items and an action:** **Simulate a Leak** and **Clear a Leak Record**.
- **The status device** shows its state in Indigo's device list, with an icon for a leak and for a sensor not answering. The icons have not yet been seen on my own house.

New settings are off by default, so nothing changes until you turn them on.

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

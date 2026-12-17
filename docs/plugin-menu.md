---
title: The plugin menu
nav_order: 7
---

# The plugin menu

These are under **Plugins → Water Leak Monitor**.

| Menu item | What it does |
|---|---|
| **Send Test Alert (verify Pushover + email)** | First writes the same details as **Show Plugin Info** to the log, then sends a Pushover message and an email just like a real leak alert, with **(TEST)** after the name of the first sensor it watches, so you can check both reach you. The Event Log says in a sentence which of Email+ and the Pushover plugin took it, and warns if Email+ has no mail account switched on. Whether it actually arrived, your phone and inbox will tell you. |
| **Simulate a Leak...** | Sends the whole leak alert for a sensor you choose, marked TEST. Tick **Also run the shut-off and action group** to have them run for real, with the valve read back about 20 seconds later. The test goes at normal priority. Nothing is kept on record and no trigger runs. |
| **Clear a Leak Record...** | Forgets a confirmed leak on one sensor, or every sensor, for a sensor that will not read dry again because it has been removed, broken or disabled. A sensor that still reads wet is refused, with a line in the Event Log saying so: dry it, or disable it in Indigo if it is broken. The **Leak Cleared** trigger runs for each leak cleared, including one on a sensor no longer watched, and nothing is switched. There is an action of the same name for action groups and triggers. |
| **Acknowledge a Leak...** | Stops the repeat alerts for a confirmed leak on one sensor, or every sensor, once you know about it. The leak is not cleared: it stays on record, the Water Leak Status device still shows it, and **Leak Cleared** runs when the sensor has read dry for a minute. The Event Log says which leaks were acknowledged. An acknowledgement is kept through a restart and ends with the leak. It has nothing to do with acknowledging a Pushover Emergency message on your phone, which you still do in the Pushover app. |
| **Pause a Sensor...** | Quietens one watched sensor for the number of minutes you type, from 1 to 1,440 (a day). While it is paused it sends no alerts and nothing is switched for it. When the pause ends, the sensor is read again from the start, so if it is still wet you get the usual check five seconds later and then the alert. The pause is kept through a restart. Pausing a sensor whose leak is still on record is allowed, but the Event Log and the status device say so, and no repeat alerts go out for it until the pause ends. If that leak's first alert has not got through yet, it is still tried every minute until it does. A pause runs for the minutes you chose even across a clock change, and never lasts more than a day from now. |
| **Resume a Sensor...** | Ends a pause straight away, for one sensor or every paused one. |
| **Show Leak History** | Writes the last 20 confirmed leaks to the Event Log, oldest first, one short paragraph each: when it was found, when it read dry or was cleared by hand and how long that was, what was switched, whether an alert got through and whether it was acknowledged. A leak still on record is listed after them. |
| **Toggle Timestamps in Log (on/off)** | The plugin's lines in the Event Log start with the time to the thousandth of a second, which helps when lining events up. This turns that on or off. It starts on, and stays as you leave it. |
| **Show Plugin Info** | Writes the plugin's version and details of your Mac and Indigo to the log, together with each sensor being watched (and where it was chosen: in Configure, the older ID box, or a status device), what it does about a leak, the leak alert priority, how many status devices there are, the alert email address, the repeat-alert setting, the freeze warning (and which sensors have no temperature, so are skipped), any paused sensor and until when, any acknowledged leak, how many leaks the history holds, and whether timestamps are on. It is useful to include if you ask for help on the Indigo forum. |

## The actions

In an action group, a trigger or a schedule, choose **Water Leak Monitor** and then one of these. Each does what the menu item of the same name does.

- **Clear a Leak Record**: one sensor or every sensor.
- **Acknowledge a Leak**: one sensor or every sensor.
- **Pause a Sensor**: one sensor and a number of minutes from 1 to 1,440. The dialog refuses anything else.
- **Resume a Sensor**: one paused sensor or every one.

A schedule that pauses a sensor at a set time, for instance while the washing machine fills, is the way to make a regular quiet spell.

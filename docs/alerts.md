---
title: The alerts
nav_order: 3
---

# The alerts

When one of your sensors finds water and is still wet five seconds later, the plugin sends two alerts at once, a Pushover message and an email. Both name the sensor, using the name you gave it in Indigo, so with several sensors you know where to go.

## The Pushover message

| Part | What it says |
|---|---|
| **Title** | Water leak at *your sensor's name* |
| **Message** | For example: "Kitchen Under Sink found water at 3:42pm and was still wet when checked again 5 seconds later, so this is a real leak, not a splash." |
| **How it arrives** | At high priority, which Pushover shows even during the quiet hours you set in its app, and with the phone set to vibrate rather than play a sound. Set **Leak alert priority** to Emergency and Pushover repeats it every ten minutes until you acknowledge it. |

If you have set the plugin to shut a valve or run an action group, the message ends by saying what it did, such as "Mains Valve has been told to turn off." If the device is disabled in Indigo, or Indigo shows it as not answering, the message says so, so you know to go and turn it by hand. About 20 seconds after the command the plugin reads the device once, which gives a slow motorised valve time to close. If it has not reported the state it was told to take, you get one more urgent message, **Check Mains Valve now**. The plugin never sends the command a second time. That read-back is built from Indigo's documents and has not yet been proven on a real valve.

The message goes to whoever the Pushover plugin is set up to send to, and to a second person too if you fill in **Also send Pushover to user key**.

## The email

| Part | What it says |
|---|---|
| **To** | The address in **Alert Email Address**, or in the shared `IndigoSecrets.py` file if you keep it there |
| **Subject** | The title of the Pushover message, such as `[URGENT ALERT] Water leak at Kitchen Under Sink`. If you have set your own **Email Subject**, it goes in front, followed by a colon. |
| **Body** | The same words as the Pushover message |

The email goes out through Indigo's own Email+ plugin, using the mail account set up there.

## More than one leak

Each sensor has its own alert. If two sensors find water, you get two pairs of alerts, one naming each.

## Repeat alerts

If you set **Re-alert every (minutes)** to a number above nought, the plugin sends both alerts again each time that many minutes pass while a sensor stays wet. Urgent messages for one sensor never come closer than ten minutes apart, so a setting from 1 to 9 repeats every ten minutes, and a repeat also counts as the urgent message for a sensor that drops out and comes back wet. A repeat is titled "Still a water leak at *your sensor's name*" and says when the leak was found and how long ago. It starts as nought, which means one alert per leak.

To stop the repeats for a leak you already know about, choose **Acknowledge a Leak** in the Plugins menu, or use the action of the same name. The leak stays on record and the status device still shows it until the sensor reads dry for a minute. While a sensor is paused with **Pause a Sensor**, it sends nothing at all. Both are described under [the plugin menu](plugin-menu.md).

## The room

If a sensor sits in an Indigo device folder, such as one called Utility Room, the alert says so: "Water leak at Leak Sensor in Utility Room". If the sensor's name already holds the folder's name, as "Utility Room Leak Sensor" does, nothing is added. A sensor at the top level of the device list, or a folder that cannot be read, gives just the sensor's name. The possible-leak and freeze messages name the room the same way.

## Test alerts

**Send Test Alert** in the Plugins menu sends a Pushover message titled **Water leak test** and an email with the same subject, with **(TEST)** after the name of the first sensor the plugin watches. They go at the same priority as a real alert, so the test shows you how a real one arrives on your phone.

**Simulate a Leak** sends the whole leak alert for a sensor you choose, titled **TEST: Water leak at** *the sensor's name*, at normal Pushover priority even if you chose Emergency, and can run the shut-off and action group as well if you tick the box. The message says plainly that it is a test, not a real leak.

## When a sensor stops answering

If Indigo shows a sensor with an error, or you disable it, the plugin cannot see whether it is wet, so it tells you. This is not a leak alert, so the Pushover message goes at normal priority.

| Part | What it says |
|---|---|
| **Pushover title** | Leak sensor not answering |
| **Email subject** | Water Leak Monitor: Leak sensor not answering |
| **Message** | *Your sensor's name* has stopped answering, with what Indigo shows for it, such as "no ack", and a promise of another message when it is back |

When the sensor answers again, a second message titled **Leak sensor back** says how long it was gone, such as "after 12 minutes". You get no more than one "not answering" message every half an hour for each sensor, however often it drops in and out. If neither Pushover nor email takes the message, the plugin tries again every minute.

The same message goes out when a sensor has been deleted from Indigo, or gives no wet or dry reading at all (a device chosen by mistake).

If a sensor reads wet and then stops answering before the second look five seconds later, you get an urgent **Possible water leak at** *the sensor's name* instead, because a flooded sensor can go quiet.

If a leak has been confirmed and the sensor then stops answering, the leak alert still goes out, and keeps being tried until it does. It says when the leak was confirmed and that the sensor has since stopped answering.

## Other warnings you can ask for

- **Warn if not heard from for (days)**: a message once a sensor has said nothing to Indigo for that many days.
- **Warn when battery is at or below (%)**: a message once a sensor's battery reading falls that low.

Both go at normal priority, once, and again only after the sensor has been put right.

- **Warn when a leak sensor reads below (degrees)**: a frost warning from the sensor's own temperature, titled **Freezing at** *the sensor's name*, and a second message titled **Warmer at** *the sensor's name* once it reads a degree above the figure again. A sensor gets no more than one frost warning every six hours. A sensor with no temperature is skipped. This is built from the documents and has not yet been proven on a cold night here.

## When the water clears

When a sensor with a confirmed leak has read dry for a minute, the Event Log says so, the **Leak Cleared** trigger runs, and the next time the sensor reads wet the plugin alerts you afresh. A sensor that flicks between wet and dry inside that minute stays one leak, so it cannot set off a stream of alerts. Tick **Tell me when it is dry again** for a normal-priority message saying how long it was wet. If the leak was over before its alert could be sent, you get one late message instead, **Earlier water leak at** *the sensor's name*, with the times, whether that box is ticked or not. The plugin never turns a valve or plug back on by itself.

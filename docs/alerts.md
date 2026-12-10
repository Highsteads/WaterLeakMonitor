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
| **How it arrives** | At high priority, which Pushover shows even during the quiet hours you set in its app, and with the phone set to vibrate rather than play a sound |

If you have set the plugin to shut a valve or run an action group, the message ends by saying what it did, such as "Mains Valve has been turned off." If it tried and could not, it says so, so you know to go and turn it by hand.

The message goes to whoever the Pushover plugin is set up to send to.

## The email

| Part | What it says |
|---|---|
| **To** | The address in **Alert Email Address**, or in the shared `IndigoSecrets.py` file if you keep it there |
| **Subject** | The **Email Subject** setting, which starts as `[URGENT ALERT] Water Leak Detected` |
| **Body** | The same words as the Pushover message |

The email goes out through Indigo's own Email+ plugin, using the mail account set up there.

## More than one leak

Each sensor has its own alert. If two sensors find water, you get two pairs of alerts, one naming each.

## Repeat alerts

If you set **Re-alert every (minutes)** to a number above nought, the plugin sends both alerts again each time that many minutes pass while a sensor stays wet. A repeat is titled "Still a water leak at *your sensor's name*" and says when the leak was found and how long ago. It starts as nought, which means one alert per leak.

## Test alerts

**Send Test Alert** in the Plugins menu sends a Pushover message titled **Water leak test** and an email, with **(TEST)** after the name of the first sensor the plugin watches. They go at the same priority as a real alert, so the test shows you how a real one arrives on your phone.

## When a sensor stops answering

If Indigo shows a sensor with an error, or you disable it, the plugin cannot see whether it is wet, so it tells you. This is not a leak alert, so the Pushover message goes at normal priority.

| Part | What it says |
|---|---|
| **Pushover title** | Leak sensor not answering |
| **Email subject** | Water Leak Monitor: Leak sensor not answering |
| **Message** | *Your sensor's name* has stopped answering, with what Indigo shows for it, such as "no ack", and a promise of another message when it is back |

When the sensor answers again, a second message titled **Leak sensor back** says how long it was gone, such as "after 12 minutes". You get no more than one "not answering" message every half an hour for each sensor, however often it drops in and out.

## When the water clears

The plugin sends no all-clear message. When a sensor with a confirmed leak reads dry again, the Event Log says so, the **Leak Cleared** trigger runs, and the next time the sensor reads wet the plugin alerts you afresh. It never turns a valve or plug back on by itself.

---
title: How it works
nav_order: 4
---

# How it works

You do not need to know any of this to use the plugin. It is here for anyone who likes to know what is going on.

## Checking every two seconds

Every two seconds the plugin looks at each of your leak sensors in Indigo and reads whether it is wet.

- If the sensor has its own **water leak** reading, as Zigbee sensors added through Zigbee2MQTT do, the plugin reads that.
- If not, it reads whether the sensor shows **on**, which is how Z-Wave and most other leak sensors show water.

It watches every sensor picked in the settings, the one in the older **Also watch sensor ID** box, and any sensor a [Water Leak Status device](triggers.md) names. Each sensor is checked on its own, so a sensor with a problem never stops the plugin watching the others.

## Checking twice before it alerts

When a sensor first reads wet, the Event Log says **LEAK DETECTED** at that sensor. Five seconds later the plugin looks at it again. It keeps watching the other sensors while it waits.

- **Still wet** — the log says **LEAK CONFIRMED**, the plugin does whatever you set it to do about a leak (see below), and sends the alerts.
- **Dry again** — the log says the leak cleared and calls it a false alarm. No alert goes out.

If the sensor reads wet again later, the whole check starts again, so a leak that comes and goes is still caught.

## Doing something about it

If you have chosen a **Shut-off device** or an action group in the [settings](settings.md), the plugin switches the device and runs the group the moment a leak is confirmed, before it sends the alerts, and whether or not the alerts get through. It does this once for each leak, not again with repeat alerts or when it retries a failed alert, and it never turns anything back on. The **Leak Confirmed** trigger runs at the same moment.

## Making sure the alert gets out

The plugin sends the email and the Pushover message together. It counts the alert as sent when at least one of them is accepted — by Email+ for the email, or by the Pushover plugin for the message — without an error.

If neither is accepted, the Event Log shows a red line saying the leak is confirmed but no alert could be delivered, and the plugin tries again every 60 seconds for as long as the sensor stays wet. It never marks a leak as dealt with until an alert has gone out. If Pushover fails and only the email is accepted, Pushover is tried again every five minutes and later every quarter of an hour, because Email+ accepts a message before it knows whether it can send it. The email goes only once.

Once one alert has gone out, the plugin does not send another for the same leak unless you have asked for repeats with **Re-alert every (minutes)**.

## When the sensor reads dry

When a sensor with a confirmed leak reads dry, the plugin waits until it has stayed dry for a minute. Then the Event Log says it is dry again, the **Leak Cleared** trigger runs, and the plugin is ready for the next leak. If it reads wet again inside the minute, it is the same leak: nothing is switched or run again and no new alert goes out. It sends an all-clear message only if you ask for one in the [settings](settings.md), except that a leak nobody could be told about while it lasted gets one late message once no sensor is wet. That is kept in `unsent_leaks.json` beside the other files, and is given up after a week.

## After a restart

The plugin keeps a small record of each confirmed leak in a file of its own, `confirmed_leaks.json`, in Indigo's `Preferences/Plugins/com.clives.indigoplugin.waterleakmonitor` folder. When the plugin or Indigo restarts, or a Water Leak Status device is stopped and started, a sensor that is still wet is the same leak: the shut-off, the action group, the **Leak Confirmed** trigger and the first alert do not run again. An alert that had not yet got through is still sent. If the file is damaged, the plugin starts with no leaks on record and says so once in the Event Log. **Clear a Leak Record** in the [plugin menu](plugin-menu.md), or the action of the same name, forgets a leak on a sensor that will never read dry again. It refuses a sensor that still reads wet.

## When the sensor itself has a problem

If Indigo shows the sensor with an error, which is how many plugins show a device that has stopped answering, or you disable the sensor, the plugin cannot see whether it is wet. It tells you so, once, with a line in the Event Log, a Pushover message and an email, and tells you again when the sensor is back. The [alerts](alerts.md) page shows what these messages say.

A sensor that keeps dropping out for a moment and coming back would otherwise send a stream of messages, so the plugin sends no more than one "not answering" message every half an hour. If the sensor is still not answering when the half hour is up, you hear about it then.

If the error comes in the middle of a leak, the confirmed leak stays on record. If the first alert has not yet got through, the plugin keeps trying, and the alert says the leak was confirmed and the sensor has since stopped answering. Repeat alerts carry on too. If the sensor comes back still wet you get one "Still a water leak" alert, no more than one every ten minutes however often it drops out, and the shut-off and the **Leak Confirmed** trigger do not run again.

If a sensor reads wet and then stops answering before the five-second second look, the plugin cannot tell whether it is a leak, so it sends an urgent **Possible water leak** message straight away rather than the ordinary "not answering" one.

## When no sensor is chosen

If no sensor is chosen anywhere, the plugin watches nothing, and says so once in the Event Log each time it starts or you save the settings. If a chosen sensor has been deleted from Indigo, the Event Log shows a red line for it once an hour until you put it right.

## What goes in the log

The plugin's lines in the Event Log start with the time to the thousandth of a second, such as `[09:15:04.271]`, which helps when lining events up. The [plugin menu](plugin-menu.md) has an item to turn that off.

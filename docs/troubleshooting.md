---
title: When something goes wrong
nav_order: 8
---

# When something goes wrong

Each section starts with what you see, then what it means and what to do.

## The log says "No leak sensor chosen yet"

No sensor is chosen, so nothing is being watched. Open **Plugins → Water Leak Monitor → Configure** and pick your sensors in **Leak sensors**.

## The log says "Leak sensor not found"

One of the sensors the plugin was told to watch no longer exists in Indigo, so it is not being watched. The line gives its ID number and comes back once an hour until you put it right. The other sensors are still watched.

- If the number is in **Also watch sensor ID**, empty that box and pick the sensor in **Leak sensors** instead.
- If you deleted the sensor and added it again, it has a new ID number, so pick it again in **Leak sensors**, or in the Water Leak Status device that names it.

When you click **Save** with the right number, the lines stop.

## The log says "No alert email configured"

Neither the **Alert Email Address** setting nor the shared `IndigoSecrets.py` file has an address, so no email alerts can go out. Pushover alerts still can. Fill in the address as the [Settings](settings.md) page describes.

## The log says "Pushover plugin not available — skipping push alert"

The Pushover plugin is not installed, or is disabled. Install it from the Indigo Plugin Store, or enable it in **Plugins → Manage Plugins**, and set it up to send to your phone. Email alerts still go out without it.

## The log says a leak is confirmed but no alert could be delivered

Neither the email nor the Pushover message could be sent. The plugin tries again every 60 seconds for as long as the sensor stays wet, so deal with the leak first, then:

- Check the Pushover plugin is enabled.
- Check Email+ has a working outgoing mail account.
- Look at the lines just above in the Event Log, which say what went wrong with each.

## The test alert says it was delivered, but nothing arrived

The plugin handed the alerts over without an error, so the trouble lies further along.

- For the email, check the Email+ plugin's mail account, and your junk mail folder.
- For the Pushover message, check the Pushover plugin is set up with your details, and that the Pushover app on your phone is signed in.

## The test alert failed on both

Neither Email+ nor the Pushover plugin would take the alert. The Event Log lines just above say why for each one. The two sections above cover the usual causes.

## I was told my leak sensor is not answering

Indigo shows the sensor with an error, or it is disabled, so the plugin cannot see whether it is wet, and no leak alert can go out until it is back. Check its battery if it runs on one, and that the plugin it belongs to, such as Zigbee2MQTT or Z-Wave, is running. You get another message when the sensor answers again.

If these messages come often, the sensor is dropping in and out. The plugin sends no more than one every half an hour, but it is worth moving the sensor closer to a repeater or fitting a fresh battery.

## The valve or plug did not switch

The alert says whether the plugin switched it. If it says it could not, the Event Log line just above says why, most often that the device was deleted or its plugin is not running. If the alert says it was turned off but the valve is still open, the valve may close when turned on: change **To shut it off** in the settings. Either way, check by hand once with a little water on a sensor.

## I keep getting the same alert every few minutes

**Re-alert every (minutes)** is set above nought, and the sensor is still wet. Once the sensor is dry the repeats stop. To have one alert per leak, set it to 0.

## Still stuck?

Choose **Plugins → Water Leak Monitor → Show Plugin Info**, copy the lines it writes to the Event Log, and post them on the [Indigo forum](https://forums.indigodomo.com) with a description of what you see. You can also [raise an issue on GitHub](https://github.com/Highsteads/WaterLeakMonitor/issues).

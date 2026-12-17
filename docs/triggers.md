---
title: Status device and triggers
nav_order: 6
---

# The status device and the triggers

You do not need either of these for the alerts. They are for anyone who wants a leak to show on a control page, or wants Indigo to do something of its own when one is found.

## The Water Leak Status device

Make one with **New Device**, choosing **Water Leak Monitor** as the type and **Water Leak Status** as the model. Its one setting, **Show**, picks what it watches:

- **Every watched sensor** shows them all together, which suits a single "is the house dry?" on a control page.
- **One sensor** shows only that one, so you can have a device per room. A sensor chosen here is watched even if you have not picked it in **Configure**, so you can set the plugin up from devices alone. If you then disable the device, or turn its communication off, the sensor is no longer watched unless it is also picked in **Configure**; the Event Log warns you when that happens.

The device reads **on** while a leak is confirmed and **off** when everything is dry. In Indigo's device list it reads `leak`, `dry`, `checking`, `not answering` or `paused`, with a tripped icon for a leak and an error icon while a sensor is not answering. While the plugin is stopped its **Status** reads `not watching`. It also has these states, which you can show on a control page or use in a trigger:

| State | What it holds |
|---|---|
| **Status** | `dry`, `checking` (wet, waiting for the second look), `leak`, `not answering`, `paused` (a sensor is paused and none of the others is leaking, checking or not answering), `no sensor`, or `not watching` (the plugin is stopped) |
| **Sensors leaking** | How many sensors have a confirmed leak |
| **Leaking sensors** | Their names, such as "Kitchen Under Sink and Bathroom Boiler" |
| **Leaking since** | When the first of those leaks was confirmed |
| **Sensors watched** | How many sensors the device covers |
| **Sensors not answering** | How many of them Indigo shows with an error, are disabled, or cannot be found |
| **Sensors not answering (names)** | Their names |
| **Sensors paused** | How many of them are paused with **Pause a Sensor** |
| **Sensors paused (names and until when)** | Such as "Kitchen Under Sink until 3:42pm". A paused sensor whose leak is still on record adds "(leak on record, no repeat alerts)" |
| **Last leak at** | The sensor that found the most recent leak |
| **Last leak time** | When it was confirmed |
| **Last dry again time** | When the most recent confirmed leak dried up |

## The triggers

In **New Trigger**, choose **Water Leak Monitor Event** as the type, and then one of these:

| Event | When it happens |
|---|---|
| **Leak Confirmed** | A sensor was still wet five seconds after it first read wet. This is the moment the alerts go out. |
| **Leak Cleared (dry again)** | A sensor with a confirmed leak has read dry for a minute, or its leak record was cleared by hand. A false alarm does not count. |
| **Sensor Not Answering** | A sensor shows an error, is disabled, has been deleted, or gives no wet or dry reading. It comes with the "not answering" message, so no more than once every half an hour per sensor. |
| **Sensor Answering Again** | A sensor you were told about answers again. |

Each has one setting, **Sensor**: **Any watched sensor**, or one of the sensors the plugin watches. A trigger set for a sensor the plugin does not watch would never run, so the Event Log warns about it. With a trigger per sensor you can do something different for each room, such as switch off the washing machine's plug only when the sensor behind it is wet. Indigo's own trigger conditions work as usual, so you can make a trigger act only when you are away, for instance.

## Proven or not

The status device's state and icons are built from Indigo's documents and have not yet been seen on my own house. The same goes for the valve read-back in the leak alert, which is described under [alerts](alerts.md).

The device and the triggers use only Indigo's own machinery, and the plugin's tests cover them, but they have not yet been run on my own house. If you use them, I would be glad to hear how they behave, on the [GitHub page](https://github.com/Highsteads/WaterLeakMonitor/issues).

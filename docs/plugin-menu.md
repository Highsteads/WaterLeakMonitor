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
| **Toggle Timestamps in Log (on/off)** | The plugin's lines in the Event Log start with the time to the thousandth of a second, which helps when lining events up. This turns that on or off. It starts on, and stays as you leave it. |
| **Show Plugin Info** | Writes the plugin's version and details of your Mac and Indigo to the log, together with each sensor being watched (and where it was chosen: in Configure, the older ID box, or a status device), what it does about a leak, the leak alert priority, how many status devices there are, the alert email address, the repeat-alert setting and whether timestamps are on. It is useful to include if you ask for help on the Indigo forum. |

## The action

In an action group, a trigger or a schedule, choose **Water Leak Monitor** and then **Clear a Leak Record**, and pick one sensor or every sensor. It does what the menu item of the same name does.

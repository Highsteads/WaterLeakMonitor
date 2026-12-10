#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    plugin.py
# Description: Water Leak Monitor - watches any number of water leak sensors,
#              confirms a leak with a retest, then alerts (Pushover + email),
#              can shut a valve or plug off and run an action group, and keeps
#              a Water Leak Status device and four trigger events up to date.
# Author:      CliveS & Claude Fable 5.1 & Claude Opus 5.5
# Date:        10-12-2026
# Version:     1.11.0
#
# v1.11.0 (10-12-2026, Claude Opus 5.5): the competitor-review rebuild.
# - Any number of sensors: a pick list in Configure, plus the old Leak Sensor
#   Device ID box (still honoured, so an install from 1.10 keeps watching its
#   sensor unchanged), plus any sensor a Water Leak Status device names. Each
#   sensor has its own record (_Watch): confirmation, alert latch, delivery
#   retry, re-alert, offline notices and not-found logging.
# - The five-second retest no longer blocks the loop: the first wet reading
#   starts a confirmation, and the tick at or after five seconds reads the
#   sensor again, exactly once, as the old blocking retest did. Other sensors
#   keep being watched meanwhile.
# - A confirmed leak can turn a device off (or on) and run an action group,
#   once per confirmed leak, whether or not the alert could be delivered.
# - New Water Leak Status device (one sensor, or all) and four events: Leak
#   Confirmed, Leak Cleared, Sensor Not Answering, Sensor Answering Again.
# - The leak alert is written in plain sentences and says what was done.
#
# v1.10.2 (01-11-2026, Claude Opus 5.5): the leak confirmation retest uses the
# same _unavailable_reason() test as the main loop. It checked only the error
# state, so a sensor disabled during the 5 s window was still read as live and
# its last reading could confirm a leak. Found in the 01-11-2026 review.
#
# v1.10.1 (01-11-2026, Claude Opus 5.5): the Timestamps and Show Debug Info
# settings are read with plugin_utils.as_bool() instead of bool(). Indigo can
# hand a saved checkbox back as the string "false", and bool("false") is True,
# so Timestamps could not be turned off (the 1.9.1 note below describes the
# trap; as_bool existed but was not used here). Found in the 01-11-2026 review.
#
# v1.10.0 (27-09-2026, Claude Opus 5.5): a sensor in error or disabled is now
# reported once (WARNING + Pushover/email, at most one notice per 30 min) and
# again when it answers; no personal default sensor ID (blank = not configured,
# logged once at INFO); "Leak sensor not found" repeats at most hourly; the
# stale bundle CLAUDE.md is gone.
#
# v1.9.1 (21-07-2026): shared plugin_utils.py refreshed to v1.3 — the
# estate-wide propagation of the four Appliance Monitor deep-review fixes.
# * install_timestamp_filter() is idempotent — a second call used to stack a
#   second filter, so every log line came out with two timestamps.
# * `import indigo` is soft, so the module imports outside the Indigo host and
#   can be exercised by offline tests.
# * A malformed log call keeps its arguments in the log instead of dropping
#   them, so a %-placeholder mismatch is visible.
# * New shared as_bool() — a pref re-serialised as the string "false" is
#   truthy, which is exactly the wrong answer.
#
# v1.9 (18-07-2026) — deep-review IMPROVEMENTS batch:
# - New "Send Test Alert" menu item — fires the Pushover + email path with a
#   TEST label so users can confirm delivery works without a real leak.
# - Optional re-alert escalation: a new "Re-alert every (minutes)" config
#   (default 0 = off) re-sends the alert while a confirmed leak keeps flowing,
#   so a persisting flood keeps nagging.
# - Show Plugin Info now reports the monitored sensor, its resolved leak state
#   key, the alert email and the re-alert setting.
# - DEFAULT_EMAIL_SUBJECT + the PluginConfig subject default no longer name
#   "Bathroom Boiler" (the alert body already uses the real sensor name).
# - Declined/deferred: monitoring MULTIPLE leak sensors at once — a valuable
#   feature but a structural change to the (now safety-hardened + tested) state
#   machine and the config contract, so planned as its own focused batch rather
#   than rushed into this release. See repo CLAUDE.md.
#
# v1.8 (18-07-2026) — deep-review SAFETY-FIX batch:
# - CRITICAL: a CONFIRMED leak whose alert could not be delivered is no longer
#   silently latched as "alerted". _send_email / _send_pushover now return a
#   delivery-success bool, _send_alerts returns True only if at least one
#   channel delivered, and alert_sent latches only on that success. A confirmed
#   leak with a mail/Pushover outage keeps retrying (bounded back-off,
#   ALERT_RETRY_BACKOFF) and logs a loud ERROR, so a real leak is never dropped.
# - The runConcurrentThread tick body is fully isolated: an unexpected exception
#   is logged and the loop continues (previously only the device lookup was
#   guarded, so a stray error would silently stop leak monitoring for good).
# - The confirmation retest no longer permanently misses a leak that flickers
#   clear during the 5s window — while the sensor still reads active and no
#   alert has been delivered, it re-confirms and re-attempts.
# - New _leak_state reader: prefers the Zigbee2MQTT "waterLeak" state but falls
#   back to the native onOffState, so Z-Wave (and other) leak sensors that
#   expose only onOffState are monitored too (they were silently unwatched).
# - Alert body + Pushover message now name the ACTUAL configured sensor instead
#   of the hardcoded "Bathroom Boiler".
# - First-ever test suite: test_plugin.py, 14 tests.
#
# v1.6 (23-05-2026):
# - Add millisecond timestamp prefix [HH:MM:SS.mmm] on every log line, matching
#   Device Activity Monitor convention. Driven by a MillisecondTimestampFilter
#   installed on self.logger via plugin_utils.install_timestamp_filter().
# - New menu item "Toggle Timestamps in Log (on/off)" — flips the
#   timestampEnabled pluginPref live. Default ON so existing installs are
#   unchanged in feel but gain millisecond precision.
# - showPluginInfo now reports Timestamps state alongside the standard banner.
#
# v1.5 (13-05-2026):
# - Alert email moved to IndigoSecrets.py (WATERLEAK_ALERT_EMAIL) with
#   PluginConfig fallback. No more hardcoded email address.
# - Leak sensor ID moved to PluginConfig (was a module constant — broke
#   plugin for anyone with a different sensor ID).
# - Drop unused PUSHOVER_USER_TOKEN import (msgUser is optional when only one
#   Pushover user is configured, and we never passed it anyway).
# - Add PluginConfig.xml so users can configure without editing source.

import indigo
import os as _os
import sys as _sys
import time as _time
from datetime import datetime

_sys.path.insert(0, _os.getcwd())
try:
    from plugin_utils import log_startup_banner
except ImportError:
    log_startup_banner = None
try:
    from plugin_utils import install_timestamp_filter
except ImportError:
    install_timestamp_filter = None
try:
    from plugin_utils import as_bool
except ImportError:
    def as_bool(value, default=False):
        """Fallback if plugin_utils is missing: never let "false" read as True."""
        if isinstance(value, bool):
            return value
        s = str(value).strip().lower() if value is not None else ""
        if s in ("true", "1", "yes", "on"):
            return True
        if s in ("false", "0", "no", "off"):
            return False
        return default

_sys.path.insert(0, "/Library/Application Support/Perceptive Automation")
try:
    from IndigoSecrets import WATERLEAK_ALERT_EMAIL as _SECRETS_EMAIL
except ImportError:
    _SECRETS_EMAIL = ""

# ================================
# CONFIGURATION (defaults — overridden by PluginConfig / IndigoSecrets)
# ================================

# No default leak sensor: nothing picked and a blank Leak Sensor Device ID
# means "not configured". (Until v1.10.0 the default was the author's own
# device ID, which does not exist on anyone else's system.)
DEFAULT_EMAIL_SUBJECT  = "[URGENT ALERT] Water Leak Detected"

PUSHOVER_PLUGIN_ID  = "io.thechad.indigoplugin.pushover"

POLL_INTERVAL       = 2.0   # seconds between sensor checks
QUICK_RETEST_DELAY  = 5     # seconds between the first wet reading and the retest
QUICK_RETEST_COUNT  = 1     # one retest (kept for the start-up line and Plugin Info)
ALERT_RETRY_BACKOFF = 60    # seconds between delivery retries when a CONFIRMED
                            # leak's alert could not be delivered (SMTP/Pushover
                            # down) — keep trying so a real leak is never silently
                            # dropped, without hammering the channels every tick.
SENSOR_NOTICE_GAP   = 1800  # at most one "sensor not answering" notice per 30 min
                            # per sensor, so a sensor that drops in and out cannot
                            # flood the phone. A drop that outlasts the gap is
                            # still reported.
NOT_FOUND_LOG_GAP   = 3600  # repeat the "Leak sensor not found" error at most hourly

STATUS_DEVICE_TYPE  = "leakStatus"
EVENT_IDS           = ("leakConfirmed", "leakCleared", "sensorNotAnswering", "sensorAnswering")
STATE_TIME_FORMAT   = "%Y-%m-%d %H:%M:%S"

# Props a Water Leak Status device needs so Indigo gives it a native on/off
# state (wet = on) and no sensor value. The ConfigUI sets them as hidden
# fields; deviceStartComm puts them right on a device made any other way.
STATUS_DEVICE_PROPS = {
    "SupportsOnState":       True,
    "SupportsSensorValue":   False,
    "SupportsStatusRequest": False,
}


def _same_setting(have, want):
    """True if a stored device setting equals the wanted one. A host may hand
    a bool back as the text "true"/"false", which is not a different setting."""
    if isinstance(want, bool):
        if isinstance(have, str):
            return have.strip().lower() == ("true" if want else "false")
        return have is want or (isinstance(have, bool) and have == want)
    return have == want


def _as_int(value, default):
    """Coerce a config value to int, returning default on blank/non-numeric input."""
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return default


def _parse_ids(value):
    """Device ids from a list field (indigo.List or list of strings), or from a
    comma-separated string. Blank and non-numeric entries are dropped; order is
    kept and duplicates removed."""
    if value is None:
        return []
    if isinstance(value, str):
        items = value.replace(";", ",").split(",")
    else:
        try:
            items = list(value)
        except TypeError:
            items = [value]
    found = []
    for item in items:
        dev_id = _as_int(item, 0)
        if dev_id > 0 and dev_id not in found:
            found.append(dev_id)
    return found


def _describe_duration(seconds):
    """How long, as a person would say it: 'a minute', '12 minutes', 'about 3 hours'."""
    minutes = int(round(max(0.0, seconds) / 60.0))
    if minutes < 1:
        return "less than a minute"
    if minutes == 1:
        return "a minute"
    if minutes < 90:
        return f"{minutes} minutes"
    return f"about {int(round(minutes / 60.0))} hours"


def _say_clock(when):
    """A time as a person says it: '3:42pm', '9am', '12:05am'."""
    hour12 = when.hour % 12 or 12
    suffix = "am" if when.hour < 12 else "pm"
    if when.minute == 0:
        return f"{hour12}{suffix}"
    return f"{hour12}:{when.minute:02d}{suffix}"


def _join_names(names):
    """'a', 'a and b', 'a, b and c'."""
    names = [n for n in names if n]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def _class_is(dev, class_name):
    """True if dev is an Indigo object of class_name (indigo.SensorDevice etc.).
    Falls back to the class name where the stand-in has no such class."""
    cls = getattr(indigo, class_name, None)
    if isinstance(cls, type):
        try:
            if isinstance(dev, cls):
                return True
        except TypeError:
            pass
    return type(dev).__name__ == class_name


class _Watch:
    """Everything the plugin knows about one watched leak sensor."""

    def __init__(self, dev_id):
        self.dev_id              = dev_id
        self.name                = f"sensor {dev_id}"
        self.last_state          = None    # last wet/dry reading (None = unknown)
        self.confirm_at          = None    # monotonic time of the retest, while checking
        self.confirmed           = False   # a leak confirmed and not yet dry again
        self.responded           = False   # shut-off and action group done for this leak
        self.leaking_since       = None    # datetime the leak was confirmed
        self.response_text       = ""      # what the plugin did about it, for the alert
        self.alert_sent          = False   # True only once an alert has been DELIVERED
        self.alert_retry_at      = 0.0     # monotonic time of the next delivery retry
        self.realert_at          = 0.0     # monotonic time of the next re-alert
        self.offline_since       = None    # monotonic time the sensor went unavailable
        self.offline_notified    = False   # user told it is down, not yet told it is back
        self.offline_notice_next = 0.0     # earliest monotonic time for another down notice
        self.wet_after_outage    = False   # a latched leak lost its sensor; alert when it returns wet
        self.missing             = False   # the id matches no device
        self.missing_log_next    = 0.0

    @property
    def not_answering(self):
        return self.offline_since is not None or self.missing

    def reset_leak(self):
        self.confirm_at     = None
        self.confirmed      = False
        self.responded      = False
        self.leaking_since  = None
        self.response_text  = ""
        self.alert_sent     = False
        self.alert_retry_at = 0.0
        self.wet_after_outage = False


class Plugin(indigo.PluginBase):
    def __init__(self, pluginId, pluginDisplayName, pluginVersion, pluginPrefs):
        super(Plugin, self).__init__(pluginId, pluginDisplayName, pluginVersion, pluginPrefs)
        self.timestamp_enabled = as_bool(pluginPrefs.get("timestampEnabled"), True)
        if install_timestamp_filter:
            self._ts_filter = install_timestamp_filter(self, enabled=self.timestamp_enabled)
        else:
            self._ts_filter = None

        self.watches             = {}    # sensor id -> _Watch
        self.status_devices      = {}    # Water Leak Status device id -> sensor id (0 = all)
        self.event_triggers      = {}    # trigger id -> trigger, from triggerStartProcessing
        self._status_written     = {}    # status device id -> {state: value} last written
        self._config_note_logged = False
        self.shutoff_device_id   = 0
        self._load_prefs(pluginPrefs, first_load=True)

        if not self.email_to:
            self.logger.error(
                "No alert email configured. Set WATERLEAK_ALERT_EMAIL in IndigoSecrets.py "
                "OR fill in the Alert Email field via Plugins -> Water Leak Monitor -> Configure."
            )
        # Startup banner moved to showPluginInfo on demand (revised 25-May-2026 per Jay).

    # ----------------------------------------------------------------
    # Settings
    # ----------------------------------------------------------------

    def _load_prefs(self, prefs, first_load=False):
        """Read every setting from the plugin prefs or a saved Configure dialog.
        Every number is coerced and guarded: a blank or junk field never raises."""
        self.debug             = as_bool(prefs.get("showDebugInfo"), False)
        self._sensor_id_raw    = prefs.get("leakSensorId", "")
        self.leak_sensor_id    = _as_int(self._sensor_id_raw, 0)     # the 1.10 single-sensor box
        self.picked_sensor_ids = _parse_ids(prefs.get("leakSensorIds"))
        self.email_to          = _SECRETS_EMAIL or prefs.get("alertEmail", "")
        self.email_subject     = prefs.get("alertSubject", "") or DEFAULT_EMAIL_SUBJECT
        self.realert_minutes   = max(0, _as_int(prefs.get("reAlertMinutes"), 0))
        new_shutoff            = max(0, _as_int(prefs.get("shutoffDeviceId"), 0))
        command                = str(prefs.get("shutoffCommand", "off") or "off").strip().lower()
        self.shutoff_command   = "on" if command == "on" else "off"
        self.response_action_group_id = max(0, _as_int(prefs.get("responseActionGroupId"), 0))
        if new_shutoff and new_shutoff != self.shutoff_device_id and not first_load:
            # The shut-off response uses Indigo's own on/off commands, but it has
            # not yet been run against a real valve (standing rule, 07-12-2026).
            self.logger.info(
                "The shut-off response has not yet been proven with a real valve. It sends "
                "Indigo's ordinary on or off command, so check it once by hand, and please "
                "report how it went on the plugin's GitHub page."
            )
        self.shutoff_device_id = new_shutoff
        self._sync_watches()

    def _watched_ids(self):
        """Every sensor to watch: the Configure pick list, the old single-sensor
        box, and any sensor a Water Leak Status device names."""
        ids = list(self.picked_sensor_ids)
        if self.leak_sensor_id > 0 and self.leak_sensor_id not in ids:
            ids.append(self.leak_sensor_id)
        for sensor_id in self.status_devices.values():
            if sensor_id and sensor_id not in ids:
                ids.append(sensor_id)
        return ids

    def _sync_watches(self):
        """Make self.watches match the settings: add new sensors, drop old ones.
        A sensor that stays keeps its record, so a settings save mid-leak does
        not re-alert or forget an offline notice."""
        wanted = self._watched_ids()
        for dev_id in list(self.watches):
            if dev_id not in wanted:
                del self.watches[dev_id]
        for dev_id in wanted:
            if dev_id not in self.watches:
                self.watches[dev_id] = _Watch(dev_id)
        if wanted:
            self._config_note_logged = False

    def startup(self):
        count = len(self.watches)
        if count:
            self.logger.info(
                f"Water Leak Monitor started, watching {count} leak sensor"
                f"{'' if count == 1 else 's'}")
        else:
            self.logger.info("Water Leak Monitor started, no leak sensor chosen yet")

    def shutdown(self):
        self.logger.info("Water Leak Monitor stopped")

    def closedPrefsConfigUi(self, valuesDict, userCancelled):
        if userCancelled:
            return
        self._config_note_logged = False
        self._load_prefs(valuesDict)
        for watch in self.watches.values():
            watch.missing_log_next = 0.0
        self.logger.info("Plugin configuration updated")

    # ----------------------------------------------------------------
    # Lists for the dialogs
    # ----------------------------------------------------------------

    def _sensor_candidates(self):
        """Devices that could be leak sensors: any sensor-class device, or any
        device with a Zigbee2MQTT waterLeak state. Never this plugin's own."""
        found = []
        for dev in indigo.devices:
            dev = indigo.devices[dev] if isinstance(dev, int) else dev
            if getattr(dev, "pluginId", "") == self.pluginId:
                continue
            states = getattr(dev, "states", {}) or {}
            if _class_is(dev, "SensorDevice") or "waterLeak" in states:
                found.append((str(dev.id), dev.name))
        return sorted(found, key=lambda pair: pair[1].lower())

    def leakSensorChoices(self, filter="", valuesDict=None, typeId="", targetId=0):
        """Configure: every device that could be a leak sensor."""
        return self._sensor_candidates()

    def sensorFilterChoices(self, filter="", valuesDict=None, typeId="", targetId=0):
        """Status device and event dialogs: 'all' (value "0") or one sensor."""
        first = "Every watched sensor" if filter == "all" else "Any watched sensor"
        return [("0", first)] + self._sensor_candidates()

    def shutoffDeviceChoices(self, filter="", valuesDict=None, typeId="", targetId=0):
        """Configure: relays and dimmers (valves, plugs) that can be turned off."""
        found = []
        for dev in indigo.devices:
            dev = indigo.devices[dev] if isinstance(dev, int) else dev
            if getattr(dev, "pluginId", "") == self.pluginId:
                continue
            if _class_is(dev, "RelayDevice") or _class_is(dev, "DimmerDevice"):
                found.append((str(dev.id), dev.name))
        found.sort(key=lambda pair: pair[1].lower())
        return [("0", "Nothing")] + found

    def actionGroupChoices(self, filter="", valuesDict=None, typeId="", targetId=0):
        """Configure: action groups to run on a confirmed leak."""
        found = []
        for ag in indigo.actionGroups:
            ag = indigo.actionGroups[ag] if isinstance(ag, int) else ag
            found.append((str(ag.id), ag.name))
        found.sort(key=lambda pair: pair[1].lower())
        return [("0", "None")] + found

    # ----------------------------------------------------------------
    # Water Leak Status devices and trigger events
    # ----------------------------------------------------------------

    def deviceStartComm(self, dev):
        if dev.deviceTypeId != STATUS_DEVICE_TYPE:
            return
        props = dev.pluginProps
        wrong = {k: v for k, v in STATUS_DEVICE_PROPS.items() if not _same_setting(props.get(k), v)}
        if wrong:
            # Indigo restarts the device after a props change, which calls this
            # again with the props right, so nothing else happens on this pass.
            props.update(wrong)
            dev.replacePluginPropsOnServer(props)
            return
        self.status_devices[dev.id] = max(0, _as_int(props.get("sensorId"), 0))
        self._status_written.pop(dev.id, None)
        self._sync_watches()

    def deviceStopComm(self, dev):
        if self.status_devices.pop(dev.id, None) is not None:
            self._status_written.pop(dev.id, None)
            self._sync_watches()

    def triggerStartProcessing(self, trigger):
        self.event_triggers[trigger.id] = trigger

    def triggerStopProcessing(self, trigger):
        self.event_triggers.pop(trigger.id, None)

    def _fire_event(self, event_id, sensor_id):
        """Run every enabled trigger for this event whose sensor choice is
        'any watched sensor' (0) or this sensor."""
        for trigger in list(self.event_triggers.values()):
            if trigger.pluginTypeId != event_id:
                continue
            wanted = _as_int(trigger.pluginProps.get("sensorId"), 0)
            if wanted and wanted != sensor_id:
                continue
            try:
                indigo.trigger.execute(trigger)
            except Exception as exc:
                self.logger.error(f"Could not run trigger '{trigger.name}': {exc}")

    def _status_ids_for(self, sensor_id):
        """Status devices that show this sensor (their own sensor, or all)."""
        return [dev_id for dev_id, wanted in self.status_devices.items()
                if wanted in (0, sensor_id)]

    def _write_status(self, dev_id, values):
        """Write only the states that changed since the last write, so SQL
        Logger gets no row for a value that did not move."""
        written = self._status_written.setdefault(dev_id, {})
        changed = [{"key": k, "value": v} for k, v in values.items() if written.get(k) != v]
        if not changed:
            return
        try:
            indigo.devices[dev_id].updateStatesOnServer(changed)
            written.update({item["key"]: item["value"] for item in changed})
        except Exception as exc:
            self.logger.error(f"Could not update Water Leak Status device {dev_id}: {exc}")

    def _record_event_on_devices(self, watch, values):
        """Event-time states (last leak, last cleared) on every status device
        that shows this sensor."""
        for dev_id in self._status_ids_for(watch.dev_id):
            self._write_status(dev_id, values)

    def _update_status_devices(self):
        """The live summary on each Water Leak Status device."""
        for dev_id, wanted in list(self.status_devices.items()):
            if wanted:
                watches = [self.watches[wanted]] if wanted in self.watches else []
            else:
                watches = list(self.watches.values())
            leaking  = [w for w in watches if w.confirmed]
            checking = [w for w in watches if w.confirm_at is not None and not w.confirmed]
            silent   = [w for w in watches if w.not_answering]
            if leaking:
                status = "leak"
            elif checking:
                status = "checking"
            elif silent:
                status = "not answering"
            elif not watches:
                status = "no sensor"
            else:
                status = "dry"
            starts = [w.leaking_since for w in leaking if w.leaking_since]
            self._write_status(dev_id, {
                "onOffState":          bool(leaking),
                "status":              status,
                "leakCount":           len(leaking),
                "leakingSensors":      _join_names([w.name for w in leaking]),
                "leakingSince":        min(starts).strftime(STATE_TIME_FORMAT) if starts else "",
                "sensorsWatched":      len(watches),
                "sensorsNotAnswering": len(silent),
                "notAnsweringSensors": _join_names([w.name for w in silent]),
            })

    # ----------------------------------------------------------------
    # The watch loop
    # ----------------------------------------------------------------

    def runConcurrentThread(self):
        try:
            while True:
                # Isolate the whole tick: an unexpected exception must NOT kill
                # the monitor thread (that would stop leak detection silently).
                try:
                    self._check_leak_sensor()
                except self.StopThread:
                    raise
                except Exception as exc:
                    self.logger.error(f"Leak-check tick failed: {exc}", exc_info=True)
                self.sleep(POLL_INTERVAL)
        except self.StopThread:
            pass

    def _check_leak_sensor(self):
        """One tick: check every watched sensor, then refresh the status devices.
        One sensor's fault cannot stop the others being watched."""
        if not self.watches:
            self._note_unconfigured()
        for watch in list(self.watches.values()):
            try:
                self._check_one(watch)
            except self.StopThread:
                raise
            except Exception as exc:
                self.logger.error(f"Checking leak sensor '{watch.name}' failed: {exc}", exc_info=True)
        if self.status_devices:
            self._update_status_devices()

    def _leak_state(self, sensor):
        """Read the sensor's leak state. Prefers the Zigbee2MQTT 'waterLeak'
        state; falls back to the native onOffState so Z-Wave and other leak
        sensors (which expose only onOffState) are monitored too."""
        if "waterLeak" in sensor.states:
            return bool(sensor.states.get("waterLeak", False))
        return bool(getattr(sensor, "onState", sensor.states.get("onOffState", False)))

    @staticmethod
    def _unavailable_reason(sensor):
        """Why the sensor cannot be read, or "" if it can: Indigo's error text
        for a device that has stopped answering, or "disabled"."""
        err = getattr(sensor, "errorState", None)
        if err:
            return str(err)
        if getattr(sensor, "enabled", True) is False:
            return "disabled"
        return ""

    def _note_unconfigured(self):
        """No usable sensor: say so ONCE (per start or settings save)."""
        if self._config_note_logged:
            return
        self._config_note_logged = True
        raw = str(self._sensor_id_raw or "").strip()
        if raw and not self.leak_sensor_id:
            self.logger.warning(
                f"Leak Sensor Device ID '{raw}' is not a number, so no leak sensor is being "
                f"watched. Pick your sensors in Plugins -> Water Leak Monitor -> Configure."
            )
        else:
            self.logger.info(
                "No leak sensor chosen yet, so nothing is being watched. Pick your sensors "
                "in Plugins -> Water Leak Monitor -> Configure."
            )

    def _note_sensor_missing(self, watch):
        """The configured ID matches no device. Rate-limited ERROR."""
        watch.missing = True
        now = _time.monotonic()
        if now < watch.missing_log_next:
            return
        watch.missing_log_next = now + NOT_FOUND_LOG_GAP
        self.logger.error(
            f"Leak sensor not found (ID: {watch.dev_id}) — it is not being watched. "
            f"Check the sensors chosen in Configure. (Repeats hourly until fixed.)"
        )

    def _note_sensor_unavailable(self, watch, sensor, reason):
        """The sensor is in error or disabled. Tell the user once (WARNING +
        Pushover/email + trigger), no more than once per SENSOR_NOTICE_GAP."""
        now = _time.monotonic()
        if watch.offline_since is None:
            watch.offline_since = now
        if watch.offline_notified or now < watch.offline_notice_next:
            return
        watch.offline_notified    = True
        watch.offline_notice_next = now + SENSOR_NOTICE_GAP
        self.logger.warning(
            f"Leak sensor '{sensor.name}' is not answering ({reason}) — a leak cannot be "
            f"seen until it is back"
        )
        self._send_status_notice(
            "Leak sensor not answering",
            f"{sensor.name} has stopped answering, so Water Leak Monitor cannot see whether "
            f"it is wet. Indigo shows it as \"{reason}\". You will get another message "
            f"when it is back.",
        )
        self._fire_event("sensorNotAnswering", watch.dev_id)

    def _note_sensor_back(self, watch, sensor):
        """The sensor answers again after being unavailable. If the user was
        told it was down, tell them it is back (INFO + Pushover/email + trigger)."""
        if watch.offline_since is None:
            return
        away = _time.monotonic() - watch.offline_since
        watch.offline_since = None
        if not watch.offline_notified:
            self.logger.debug(f"Leak sensor '{sensor.name}' answered again after a short drop")
            return
        watch.offline_notified = False
        self.logger.info(f"Leak sensor '{sensor.name}' is answering again — watching resumed")
        body = (f"{sensor.name} is answering again after {_describe_duration(away)}, and "
                f"Water Leak Monitor is watching it once more.")
        if watch.confirmed and self._leak_state(sensor):
            body += " It still reads wet, from the leak found earlier."
        self._send_status_notice("Leak sensor back", body)
        self._fire_event("sensorAnswering", watch.dev_id)

    def _check_one(self, watch):
        """Check one sensor; confirm, respond and alert on a leak, retrying
        delivery if a confirmed alert could not be sent."""
        try:
            sensor = indigo.devices[watch.dev_id]
        except KeyError:
            if watch.confirmed or watch.confirm_at is not None:
                watch.reset_leak()
            watch.last_state = None
            self._note_sensor_missing(watch)
            return
        watch.name = sensor.name
        if watch.missing:
            watch.missing          = False
            watch.missing_log_next = 0.0
            self.logger.info(f"Leak sensor found again (ID: {watch.dev_id}) — watching resumed")

        reason = self._unavailable_reason(sensor)
        if reason:
            if watch.alert_sent or watch.last_state:
                self.logger.debug(f"Sensor '{sensor.name}' unavailable — resetting leak state")
            # Not known to be dry, so no "cleared" event. A confirmed leak stays
            # latched (response done, status device on) until the sensor reads
            # dry; only a leak still being checked is dropped.
            if watch.confirmed:
                watch.confirm_at = None
                watch.wet_after_outage = True
            else:
                watch.reset_leak()
            watch.last_state = None
            self._note_sensor_unavailable(watch, sensor, reason)
            return
        self._note_sensor_back(watch, sensor)

        if not self._leak_state(sensor):
            if watch.confirmed:
                self._leak_cleared(watch)
            elif watch.last_state:
                self.logger.info(f"Leak sensor '{sensor.name}' cleared")
            watch.reset_leak()
            watch.last_state = False
            return

        now = _time.monotonic()
        if watch.confirmed and watch.wet_after_outage:
            # A latched leak reads wet again after the sensor dropped out: send
            # the urgent alert once per return, whatever the offline-notice gap.
            # No second shut-off or action group (watch.responded stays set).
            watch.wet_after_outage = False
            if watch.alert_sent:
                self.logger.warning(f"[!] LEAK STILL WET after the sensor returned "
                                    f"({sensor.name}) — alerting again")
                self._send_alerts(watch, still=True)
                watch.realert_at = _time.monotonic() + self.realert_minutes * 60
        if not watch.confirmed:
            if watch.confirm_at is None:
                self.logger.warning(
                    f"[!] LEAK DETECTED at {sensor.name} — checking again in "
                    f"{QUICK_RETEST_DELAY}s before alerting")
                watch.confirm_at = now + QUICK_RETEST_DELAY
            if now >= watch.confirm_at:
                watch.confirm_at = None
                if self._quick_confirm_leak(watch):
                    self._leak_confirmed(watch)
                # A false alarm does not latch: if the sensor still reads wet on
                # the next tick, a fresh confirmation starts, so a leak that
                # flickered dry at the retest is still caught.

        if watch.confirmed and not watch.alert_sent and now >= watch.alert_retry_at:
            if self._send_alerts(watch):
                watch.alert_sent = True
                watch.realert_at = _time.monotonic() + self.realert_minutes * 60
            else:
                # Confirmed leak, but nothing was delivered — keep trying.
                watch.alert_retry_at = _time.monotonic() + ALERT_RETRY_BACKOFF
                self.logger.error(
                    f"[!] LEAK CONFIRMED at {sensor.name} but NO alert could be delivered — "
                    f"retrying in {ALERT_RETRY_BACKOFF}s"
                )
        elif watch.alert_sent and self.realert_minutes > 0 and now >= watch.realert_at:
            # Escalation: the leak is still active and was already alerted —
            # re-notify every reAlertMinutes so a persisting flood keeps nagging.
            self.logger.warning(f"[!] LEAK STILL ACTIVE — re-alerting ({sensor.name})")
            self._send_alerts(watch, still=True)
            watch.realert_at = _time.monotonic() + self.realert_minutes * 60

        watch.last_state = True

    def _quick_confirm_leak(self, watch):
        """The retest, QUICK_RETEST_DELAY after the first wet reading: read the
        sensor once more. Unavailable or dry means no leak (yet)."""
        try:
            sensor = indigo.devices[watch.dev_id]
            # The same test as the main loop (v1.10.2): an error OR a
            # disabled sensor.
            reason = self._unavailable_reason(sensor)
            if reason:
                self.logger.info(f"Sensor '{sensor.name}' unavailable on the retest "
                                 f"({reason}) — cancelling")
                return False
            if not self._leak_state(sensor):
                self.logger.info(f"Leak at '{sensor.name}' cleared on the retest — false alarm")
                return False
        except Exception as exc:
            self.logger.error(f"Error during the leak retest: {exc}")
            return False
        self.logger.error(f"[!] LEAK CONFIRMED at {watch.name} after the retest")
        return True

    def _leak_confirmed(self, watch):
        """A confirmed leak: latch it, respond, record it and run the triggers.
        Alerts are sent by the caller (and retried until delivered)."""
        watch.confirmed     = True
        watch.leaking_since = datetime.now()
        if not watch.responded:
            watch.responded     = True
            watch.response_text = self._run_response(watch)
        self._record_event_on_devices(watch, {
            "lastLeakSensor": watch.name,
            "lastLeakTime":   watch.leaking_since.strftime(STATE_TIME_FORMAT),
        })
        self._fire_event("leakConfirmed", watch.dev_id)

    def _leak_cleared(self, watch):
        """A confirmed leak now reads dry."""
        self.logger.info(f"Leak sensor '{watch.name}' is dry again")
        self._record_event_on_devices(watch, {
            "lastClearedTime": datetime.now().strftime(STATE_TIME_FORMAT),
        })
        self._fire_event("leakCleared", watch.dev_id)

    def _run_response(self, watch):
        """On a confirmed leak: turn the shut-off device off (or on) and run the
        action group, if set. Returns a sentence saying what was done, for the
        alert, or "" if nothing was set up. Never re-opens anything."""
        said = []
        if self.shutoff_device_id:
            try:
                target = indigo.devices[self.shutoff_device_id]
                if self.shutoff_command == "on":
                    indigo.device.turnOn(target.id)
                    verb = "turned on"
                else:
                    indigo.device.turnOff(target.id)
                    verb = "turned off"
                self.logger.warning(f"Leak at {watch.name}: {target.name} {verb}")
                said.append(f"{target.name} has been {verb}.")
            except Exception as exc:
                self.logger.error(f"Leak at {watch.name}: could not switch the shut-off device "
                                  f"({self.shutoff_device_id}): {exc}")
                said.append("The plugin tried to switch the shut-off device and could not, "
                            "so check it now.")
        if self.response_action_group_id:
            try:
                group = indigo.actionGroups[self.response_action_group_id]
                indigo.actionGroup.execute(group.id)
                self.logger.warning(f"Leak at {watch.name}: action group '{group.name}' run")
                said.append(f"The action group {group.name} has been run.")
            except Exception as exc:
                self.logger.error(f"Leak at {watch.name}: could not run the action group "
                                  f"({self.response_action_group_id}): {exc}")
                said.append("The plugin tried to run its action group and could not.")
        return " ".join(said)

    # ----------------------------------------------------------------
    # Alerting
    # ----------------------------------------------------------------

    def _compose_alert(self, location, found_at=None, response="", still=False, test=False):
        """(title, body) in plain sentences."""
        when = found_at or datetime.now()
        if test:
            title = "Water leak test"
            body = (f"This is a test of the leak alert for {location}. If you can read it, "
                    f"leak alerts reach you.")
        elif still:
            title = f"Still a water leak at {location}"
            body = (f"{location} is still wet. The leak was found at {_say_clock(when)}, "
                    f"{_describe_duration((datetime.now() - when).total_seconds())} ago.")
        else:
            title = f"Water leak at {location}"
            body = (f"{location} found water at {_say_clock(when)} and was still wet when "
                    f"checked again {QUICK_RETEST_DELAY} seconds later, so this is a real "
                    f"leak, not a splash.")
        if response:
            body = f"{body} {response}"
        return title, body

    def _send_alerts(self, watch, still=False):
        """Send Email+ and Pushover alerts for a leak. Returns True if AT LEAST
        ONE channel delivered, so the caller only latches on a real delivery."""
        title, body = self._compose_alert(watch.name, watch.leaking_since,
                                          watch.response_text, still=still)
        email_ok = self._send_email(body)
        push_ok  = self._send_pushover(title, body)
        return email_ok or push_ok

    def _send_email(self, body):
        """Send alert via indigo.server.sendEmailTo (uses first SMTP device).
        Returns True on success, False on any failure."""
        if not self.email_to:
            self.logger.error("Cannot send leak alert email — no recipient configured")
            return False
        try:
            indigo.server.sendEmailTo(self.email_to, subject=self.email_subject, body=body)
            self.logger.info("[OK] Email alert sent")
            return True
        except Exception as exc:
            self.logger.error(f"Failed to send email: {exc}")
            return False

    def _send_pushover(self, title, body):
        """Send alert via Pushover plugin. Returns True on success, False on any
        failure (plugin missing/disabled, or the send raised)."""
        try:
            pushover = indigo.server.getPlugin(PUSHOVER_PLUGIN_ID)
            if pushover is None or not pushover.isEnabled():
                self.logger.warning("Pushover plugin not available — skipping push alert")
                return False
            pushover.executeAction("send", props={
                "msgTitle":    title,
                "msgBody":     body,
                "msgPriority": "1",
                "msgSound":    "vibrate",
            })
            self.logger.info("[OK] Pushover alert sent")
            return True
        except Exception as exc:
            self.logger.error(f"Failed to send Pushover alert: {exc}")
            return False

    def _send_status_notice(self, title, body):
        """Send a sensor-status notice (not a leak): email + normal-priority
        Pushover. Returns True if at least one channel accepted it."""
        email_ok = False
        if self.email_to:
            try:
                indigo.server.sendEmailTo(self.email_to, subject=f"Water Leak Monitor: {title}", body=body)
                email_ok = True
            except Exception as exc:
                self.logger.error(f"Failed to send sensor status email: {exc}")
        push_ok = False
        try:
            pushover = indigo.server.getPlugin(PUSHOVER_PLUGIN_ID)
            if pushover is not None and pushover.isEnabled():
                pushover.executeAction("send", props={
                    "msgTitle":    title,
                    "msgBody":     body,
                    "msgPriority": "0",
                    "msgSound":    "vibrate",
                })
                push_ok = True
        except Exception as exc:
            self.logger.error(f"Failed to send sensor status Pushover message: {exc}")
        if not (email_ok or push_ok):
            self.logger.debug(f"Sensor status notice '{title}' went nowhere (no email or Pushover available)")
        return email_ok or push_ok

    # ----------------------------------------------------------------
    # Menu handlers
    # ----------------------------------------------------------------

    def _sensor_name(self, dev_id):
        try:
            return indigo.devices[dev_id].name
        except KeyError:
            return f"sensor {dev_id}"

    def sendTestAlert(self, valuesDict=None, typeId=None):
        """Menu: Send Test Alert — fires the Pushover + email path so the user
        can confirm delivery works WITHOUT waiting for a real leak."""
        ids  = self._watched_ids()
        name = self._sensor_name(ids[0]) if ids else "your leak sensor"
        self.logger.info("Sending TEST leak alert (Pushover + email) ...")
        title, body = self._compose_alert(f"{name} (TEST)", test=True)
        email_ok = self._send_email(body)
        push_ok  = self._send_pushover(title, body)
        if email_ok or push_ok:
            self.logger.info(f"[OK] Test alert delivered — email={email_ok} pushover={push_ok}")
        else:
            self.logger.error("Test alert FAILED on BOTH channels — check email + Pushover config")

    def showPluginInfo(self, valuesDict=None, typeId=None):
        extras = []
        ids = self._watched_ids()
        if not ids:
            extras.append(("Leak sensors:", "none chosen yet"))
        for number, dev_id in enumerate(ids, 1):
            try:
                sensor = indigo.devices[dev_id]
                key    = "waterLeak" if "waterLeak" in sensor.states else "onOffState"
                line   = f"{sensor.name} (ID {dev_id}, state '{key}')"
            except KeyError:
                line = f"ID {dev_id} — NOT FOUND"
            extras.append((f"Leak sensor {number}:", line))
        if self.shutoff_device_id:
            shutoff = f"turn {self.shutoff_command} {self._sensor_name(self.shutoff_device_id)}"
        else:
            shutoff = "nothing"
        extras += [
            ("On a leak:",         shutoff),
            ("Action group:",      str(self.response_action_group_id or "none")),
            ("Status devices:",    str(len(self.status_devices))),
            ("Alert email:",       self.email_to or "(not set)"),
            ("Re-alert every:",    f"{self.realert_minutes} min" if self.realert_minutes > 0 else "off"),
            ("Timestamps in Log:", "ON" if self.timestamp_enabled else "OFF"),
        ]
        if log_startup_banner:
            log_startup_banner(self.pluginId, self.pluginDisplayName, self.pluginVersion, extras=extras)
        else:
            indigo.server.log(f"{self.pluginDisplayName} v{self.pluginVersion}")
            for label, value in extras:
                indigo.server.log(f"  {label} {value}")

    def menuToggleTimestamps(self):
        self.timestamp_enabled = not self.timestamp_enabled
        self.pluginPrefs["timestampEnabled"] = self.timestamp_enabled
        if self._ts_filter:
            self._ts_filter.enabled = self.timestamp_enabled
        state = "ON" if self.timestamp_enabled else "OFF"
        indigo.server.log(f"[{self.pluginDisplayName}] Timestamps in Log -> {state}")

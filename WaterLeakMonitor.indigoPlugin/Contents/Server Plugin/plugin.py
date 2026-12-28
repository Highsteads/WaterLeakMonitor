#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    plugin.py
# Description: Water Leak Monitor - watches any number of water leak sensors,
#              confirms a leak with a retest, then alerts (Pushover + email),
#              can shut a valve or plug off and run an action group, and keeps
#              a Water Leak Status device and four trigger events up to date.
# Author:      CliveS & Claude Opus 5.5, Claude Opus 5.6
# Date:        28-12-2026
# Version:     1.13.1
#
# v1.13.0 (17-12-2026, Claude Opus 5.5): five small features rivals have, each
# off or unchanged by default. Acknowledge a Leak stops the repeat alerts for a
# confirmed leak without clearing it. Pause a Sensor (1 to 1440 minutes, kept in
# paused_sensors.json through a restart) and Resume a Sensor; a sensor still wet
# when the pause ends is checked from scratch. An optional freeze warning from a
# sensor's own temperature. The alert says the sensor's room (its Indigo device
# folder). The last 20 confirmed leaks are kept in leak_history.json and shown by
# Show Leak History.
#
# v1.12.1 (17-12-2026, Claude Opus 5.5): fold-ins from the independent audit of
# 1.12.0. A re-alert never comes inside the ten-minute urgent floor and moves it
# on; a held possible-leak notice says the sensor read wet; old leaks are said
# with their date; Simulate a Leak reads as a test at normal priority; the valve
# is read back after 20 s; Clear a Leak Record refuses a wet sensor and fires
# Leak Cleared for an orphan record; the leak file is fsynced, uses a unique temp
# name and a lock; urgent bodies are cut to 1024; triggers are checked only
# after device starts settle; the source is ASCII.
#
# v1.12.0 (17-12-2026, Claude Opus 5.5): the 17-12-2026 deep review of 1.11.0
# (34 findings). An undelivered confirmed leak keeps being sent while its sensor
# is lost; confirmed leaks are kept in confirmed_leaks.json so a restart does
# not respond twice; the shut-off is told once and read back about 10 s later,
# never resent; a wet-then-lost sensor sends a possible-leak alert; a one-minute
# dry hold and a ten-minute urgent floor stop flapping floods. New optional
# settings (all off by default): tell when dry, a second Pushover user,
# Emergency priority, quiet-sensor days, low battery %. New Simulate a Leak and
# Clear a Leak Record menu items and action; status device state and icon.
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
# v1.9.1 (21-07-2026): shared plugin_utils.py refreshed to v1.3 - the
# estate-wide propagation of the four Appliance Monitor deep-review fixes.
# * install_timestamp_filter() is idempotent - a second call used to stack a
#   second filter, so every log line came out with two timestamps.
# * `import indigo` is soft, so the module imports outside the Indigo host and
#   can be exercised by offline tests.
# * A malformed log call keeps its arguments in the log instead of dropping
#   them, so a %-placeholder mismatch is visible.
# * New shared as_bool() - a pref re-serialised as the string "false" is
#   truthy, which is exactly the wrong answer.
#
# v1.9 (18-07-2026) - deep-review IMPROVEMENTS batch:
# - New "Send Test Alert" menu item - fires the Pushover + email path with a
#   TEST label so users can confirm delivery works without a real leak.
# - Optional re-alert escalation: a new "Re-alert every (minutes)" config
#   (default 0 = off) re-sends the alert while a confirmed leak keeps flowing,
#   so a persisting flood keeps nagging.
# - Show Plugin Info now reports the monitored sensor, its resolved leak state
#   key, the alert email and the re-alert setting.
# - DEFAULT_EMAIL_SUBJECT + the PluginConfig subject default no longer name
#   "Bathroom Boiler" (the alert body already uses the real sensor name).
# - Declined/deferred: monitoring MULTIPLE leak sensors at once - a valuable
#   feature but a structural change to the (now safety-hardened + tested) state
#   machine and the config contract, so planned as its own focused batch rather
#   than rushed into this release. See repo CLAUDE.md.
#
# v1.8 (18-07-2026) - deep-review SAFETY-FIX batch:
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
#   clear during the 5s window - while the sensor still reads active and no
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
# - New menu item "Toggle Timestamps in Log (on/off)" - flips the
#   timestampEnabled pluginPref live. Default ON so existing installs are
#   unchanged in feel but gain millisecond precision.
# - showPluginInfo now reports Timestamps state alongside the standard banner.
#
# v1.5 (13-05-2026):
# - Alert email moved to IndigoSecrets.py (WATERLEAK_ALERT_EMAIL) with
#   PluginConfig fallback. No more hardcoded email address.
# - Leak sensor ID moved to PluginConfig (was a module constant - broke
#   plugin for anyone with a different sensor ID).
# - Drop unused PUSHOVER_USER_TOKEN import (msgUser is optional when only one
#   Pushover user is configured, and we never passed it anyway).
# - Add PluginConfig.xml so users can configure without editing source.


import indigo
import json as _json
import os as _os
import sys as _sys
import tempfile as _tempfile
import threading as _threading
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
try:
    from IndigoSecrets import WATERLEAK_PUSHOVER_USER2 as _SECRETS_PUSHOVER_USER2
except ImportError:
    _SECRETS_PUSHOVER_USER2 = ""

# ================================
# CONFIGURATION (defaults - overridden by PluginConfig / IndigoSecrets)
# ================================

# No default leak sensor: nothing picked and a blank Leak Sensor Device ID
# means "not configured". (Until v1.10.0 the default was the author's own
# device ID, which does not exist on anyone else's system.)
DEFAULT_EMAIL_SUBJECT  = "[URGENT ALERT] Water Leak Detected"

PUSHOVER_PLUGIN_ID  = "io.thechad.indigoplugin.pushover"
EMAIL_PLUGIN_ID     = "com.indigodomo.email"

POLL_INTERVAL       = 2.0   # seconds between sensor checks
QUICK_RETEST_DELAY  = 5     # seconds between the first wet reading and the retest
QUICK_RETEST_COUNT  = 1     # one retest (kept for the start-up line and Plugin Info)
ALERT_RETRY_BACKOFF = 60    # seconds between delivery retries when a CONFIRMED
                            # leak's alert could not be delivered (SMTP/Pushover
                            # down) - keep trying so a real leak is never silently
                            # dropped, without hammering the channels every tick.
SENSOR_NOTICE_GAP   = 1800  # at most one "sensor not answering" notice per 30 min
                            # per sensor, so a sensor that drops in and out cannot
                            # flood the phone. A drop that outlasts the gap is
                            # still reported.
NOT_FOUND_LOG_GAP   = 3600  # repeat the "Leak sensor not found" error at most hourly
DRY_HOLD_SECONDS    = 60    # a confirmed leak must read dry this long before it is
                            # cleared, so a sensor flapping wet and dry is one leak,
                            # not a new leak (and a new shut-off) on every wet edge
URGENT_FLOOR        = 600   # at least 10 minutes between the urgent "still wet" and
                            # "possible leak" alerts for one sensor. A new leak after
                            # a dry spell is not held back by it.
SHUTOFF_CHECK_DELAY = 20    # seconds after the shut-off command before its state is read back
                            # (a motorised valve can take ten seconds or more to close)
TRIGGER_CHECK_DELAY = 10    # seconds after the last device or trigger start before
                            # triggers are checked against the watched sensors, so a
                            # status device starting after its trigger is not missed
STATUS_ERROR_LOG_GAP = 3600  # repeat a failing status-device write error at most hourly

STATUS_DEVICE_TYPE  = "leakStatus"
EVENT_IDS           = ("leakConfirmed", "leakCleared", "sensorNotAnswering", "sensorAnswering")
STATE_TIME_FORMAT   = "%Y-%m-%d %H:%M:%S"

LEAK_FILE_NAME      = "confirmed_leaks.json"
LEAK_FILE_VERSION   = 1
PAUSE_FILE_NAME     = "paused_sensors.json"     # 1.13.0: sensors paused, and until when
HISTORY_FILE_NAME   = "leak_history.json"       # 1.13.0: the last confirmed leaks
UNSENT_FILE_NAME    = "unsent_leaks.json"       # 1.13.1: leaks over before anyone could be told
EXTRA_FILE_VERSION  = 1
UNSENT_MAX_AGE      = 7 * 86400  # given up after a week, with a line in the log
UNSENT_FAST_TRIES   = 10    # every UNSENT_GAP this many times, then UNSENT_SLOW_GAP
LATE_SEND_QUIET     = 15    # no late message this soon after any send, so the sensors are read between
LATE_SEND_CLEAR     = 150   # nor when a repeat alert falls due within this
UNSENT_GAP          = 300   # long, because a send that hangs keeps the sensors from being read
UNSENT_SLOW_GAP     = 900
HISTORY_KEEP        = 20    # confirmed leaks kept in the history

PAUSE_MIN_MINUTES   = 1
PAUSE_MAX_MINUTES   = 1440  # a day at most, so a pause cannot be forgotten for good
FREEZE_GAP          = 6 * 3600  # at most one freeze warning per sensor every 6 hours
FREEZE_HYSTERESIS   = 1.0   # back above the limit plus one degree before "warm again"

TITLE_MAX           = 250   # Pushover title limit
BODY_MAX            = 1024  # Pushover body limit (truncated silently above it)

# Why a sensor cannot be read, beyond Indigo's own error text.
REASON_MISSING      = "deleted from Indigo"
REASON_NO_READING   = "no wet or dry reading"
REASON_DISABLED     = "disabled"

# Props a Water Leak Status device needs so Indigo gives it a native on/off
# state (wet = on) and no sensor value. The ConfigUI sets them as hidden
# fields; deviceStartComm puts them right on a device made any other way.
STATUS_DEVICE_PROPS = {
    "SupportsOnState":       True,
    "SupportsSensorValue":   False,
    "SupportsStatusRequest": False,
}

# What the status device's on/off reads as in Indigo's device list.
STATUS_UI_TEXT = {
    "leak":          "leak",
    "checking":      "checking",
    "not answering": "not answering",
    "paused":        "paused",
    "no sensor":     "no sensor",
    "dry":           "dry",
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


def _now():
    """The wall clock as local time, for what is said and recorded. One seam,
    so tests can move it."""
    return datetime.now()


def _epoch():
    """Seconds since the epoch, for pause end times: unlike local time it does
    not jump an hour at a clock change. One seam, so tests can move it."""
    return _time.time()


def _local(epoch_seconds):
    """An epoch time as local time, for saying it."""
    return datetime.fromtimestamp(epoch_seconds)


def _as_float(value):
    """A number from a setting or a device state, or None when blank or not a number."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(text)
    except (ValueError, TypeError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _say_degrees(value):
    """12 -> '12 degrees', 2.5 -> '2.5 degrees'."""
    if float(value).is_integer():
        return f"{int(value)} degrees"
    return f"{round(float(value), 1)} degrees"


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
    """How long, as a person would say it: 'a minute', '12 minutes',
    'about an hour and a half', 'about 3 hours'."""
    minutes = int(max(0.0, seconds) / 60.0 + 0.5)
    if minutes < 1:
        return "less than a minute"
    if minutes == 1:
        return "a minute"
    if minutes < 90:
        return f"{minutes} minutes"
    if minutes < 105:
        return "about an hour and a half"
    return f"about {int(minutes / 60.0 + 0.5)} hours"


def _say_clock(when):
    """A time as a person says it: '3:42pm', '9am', '12:05am'."""
    hour12 = when.hour % 12 or 12
    suffix = "am" if when.hour < 12 else "pm"
    if when.minute == 0:
        return f"{hour12}{suffix}"
    return f"{hour12}:{when.minute:02d}{suffix}"


_MONTHS = ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December")


def _say_when(when, today=None):
    """A time as a person says it, with the date when it is not today:
    '3:42pm', or '3:42pm on 14 December'."""
    today = today or _now().date()
    if when.date() == today:
        return _say_clock(when)
    return f"{_say_clock(when)} on {when.day} {_MONTHS[when.month - 1]}"


def _join_names(names):
    """'a', 'a and b', 'a, b and c'."""
    names = [n for n in names if n]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def _trim(text, limit):
    """Cut text to limit characters, ending with '...' when cut."""
    text = str(text)
    if len(text) <= limit:
        return text
    return text[:limit - 3].rstrip() + "..."


def _reason_phrase(reason):
    """Why a sensor cannot be read, as a clause: 'it is disabled in Indigo'."""
    if reason == REASON_MISSING:
        return "it can no longer be found in Indigo"
    if reason == REASON_NO_READING:
        return "it gives no wet or dry reading"
    if reason == REASON_DISABLED:
        return "it is disabled in Indigo"
    return f"Indigo shows it as \"{reason}\""


def _sentence_start(text):
    """Capital first letter only (str.capitalize() lowers the rest, 'Indigo' too)."""
    return text[:1].upper() + text[1:]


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


def _has_leak_reading(dev):
    """True if the device has something the plugin can read as wet or dry."""
    states = getattr(dev, "states", {}) or {}
    if "waterLeak" in states or "onOffState" in states:
        return True
    try:
        return getattr(dev, "onState", None) is not None
    except Exception:
        return False


class _Watch:
    """Everything the plugin knows about one watched leak sensor."""

    def __init__(self, dev_id):
        self.dev_id              = dev_id
        self.name                = f"sensor {dev_id}"
        self.last_state          = None    # last wet/dry reading (None = unknown)
        self.confirm_at          = None    # monotonic time of the retest, while checking
        self.wet_seen_at         = None    # datetime of the first wet reading being checked
        self.confirmed           = False   # a leak confirmed and not yet dry again
        self.responded           = False   # shut-off and action group done for this leak
        self.leaking_since       = None    # datetime the leak was confirmed
        self.response_text       = ""      # what the plugin did about it, for the alert
        self.alert_sent          = False   # True only once an alert has been DELIVERED
        self.push_owed           = False   # the email was taken, but Pushover FAILED: only it is owed
        self.push_tries          = 0
        self.push_retry_at       = 0.0     # monotonic time of the next try of Pushover alone
        self.alert_retry_at      = 0.0     # monotonic time of the next delivery retry
        self.realert_at          = 0.0     # monotonic time of the next re-alert
        self.urgent_next         = 0.0     # earliest monotonic time for another "still wet" alert
        self.dry_since           = None    # monotonic time a confirmed leak first read dry
        self.offline_since       = None    # monotonic time the sensor went unavailable
        self.offline_notified    = False   # user told it is down, not yet told it is back
        self.offline_notice_next = 0.0     # earliest monotonic time for another down notice
        self.offline_event_fired = False   # sensorNotAnswering fired for this drop
        self.possible_at         = None    # datetime: read wet, then stopped answering unconfirmed
        self.possible_done       = False   # the "possible leak" alert sent (or held back) for this drop
        self.possible_retry_at   = 0.0
        self.wet_after_outage    = False   # a latched leak lost its sensor; alert when it returns wet
        self.missing             = False   # the id matches no device
        self.missing_log_next    = 0.0
        self.quiet_notified      = False   # told the sensor has not been heard from for days
        self.battery_notified    = False   # told the sensor's battery is low
        self.health_next         = 0.0     # earliest monotonic time to retry a health notice
        self.acknowledged        = False   # 1.13.0: someone acknowledged this confirmed leak
        self.freeze_cold         = False   # 1.13.0: read below the freeze limit, not yet warm again
        self.freeze_told         = False   # the cold warning for this cold spell was delivered
        self.freeze_next         = 0.0     # earliest monotonic time for another cold warning
        self.freeze_retry_at     = 0.0     # earliest monotonic time to retry an undelivered one

    @property
    def not_answering(self):
        return self.offline_since is not None or self.missing

    def reset_leak(self):
        self.confirm_at       = None
        self.wet_seen_at      = None
        self.confirmed        = False
        self.responded        = False
        self.leaking_since    = None
        self.response_text    = ""
        self.alert_sent       = False
        self.push_owed        = False
        self.push_tries       = 0
        self.push_retry_at    = 0.0
        self.alert_retry_at   = 0.0
        self.dry_since        = None
        self.wet_after_outage = False
        self.acknowledged     = False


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
        self._status_written     = {}    # status device id -> {state: (value, uiValue)} last written
        self._status_image       = {}    # status device id -> status its image was set for
        self._status_error_next  = {}    # status device id -> monotonic time of the next error line
        self._triggers_checked   = set()  # trigger ids already checked against the watched sensors
        self._trigger_check_after = 0.0  # monotonic time before which triggers are not checked
        self._shutoff_checks     = []    # shut-off commands waiting to be read back
        self._config_note_logged = False
        self._wlm_stopping       = False
        self.shutoff_device_id   = 0
        self._leak_file_lock     = _threading.RLock()   # one save at a time (loop, menus, devices)
        self._leak_file          = self._leak_file_path(pluginId)
        self._orphan_leaks       = self._load_leak_file()   # confirmed leaks with no watch yet
        self._paused             = self._load_pauses()      # sensor id -> epoch seconds the pause ends
        self._history            = self._load_history()     # the last confirmed leaks, oldest first
        self._push_failed        = False   # the last Pushover was tried and not taken
        self._push_taken         = False
        self._last_send_end      = float("-inf")   # monotonic time the last Pushover try ended
        self._unsent             = self._load_unsent()      # past leaks nobody has been told about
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
        self.leak_sensor_id    = max(0, _as_int(self._sensor_id_raw, 0))   # the 1.10 single-sensor box
        self.picked_sensor_ids = _parse_ids(prefs.get("leakSensorIds"))
        self.email_to          = _SECRETS_EMAIL or prefs.get("alertEmail", "")
        self.email_subject     = prefs.get("alertSubject", "") or DEFAULT_EMAIL_SUBJECT
        self.realert_minutes   = max(0, _as_int(prefs.get("reAlertMinutes"), 0))
        priority               = str(prefs.get("leakPriority", "1") or "1").strip()
        self.leak_priority     = "2" if priority == "2" else "1"
        self.pushover_user2    = (_SECRETS_PUSHOVER_USER2
                                  or str(prefs.get("pushoverUser2", "") or "").strip())
        self.tell_when_dry     = as_bool(prefs.get("tellWhenDry"), False)
        self.quiet_days        = max(0, _as_int(prefs.get("quietDays"), 0))
        self.low_battery       = min(100, max(0, _as_int(prefs.get("lowBatteryPercent"), 0)))
        self.freeze_below      = _as_float(prefs.get("freezeWarnBelow"))   # None = off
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
        raw = str(self._sensor_id_raw or "").strip()
        self._sensor_id_bad = bool(raw) and _as_int(raw, 0) <= 0
        if self._sensor_id_bad:
            self.logger.warning(
                f"Also watch sensor ID '{raw}' is not a number, so it is not watched. Pick "
                f"your sensors in Plugins -> Water Leak Monitor -> Configure.")
        self._sync_watches()

    def validatePrefsConfigUi(self, valuesDict):
        """Refuse a setting that would silently do nothing."""
        errors = indigo.Dict()
        raw = str(valuesDict.get("leakSensorId", "") or "").strip()
        if raw:
            dev_id = _as_int(raw, 0)
            if dev_id <= 0:
                errors["leakSensorId"] = "Enter a device ID number, or leave this blank."
            else:
                try:
                    known = dev_id in indigo.devices
                except Exception:
                    known = True
                if not known:
                    errors["leakSensorId"] = f"No device in Indigo has the ID {dev_id}."
        for key, top in (("reAlertMinutes", None), ("quietDays", None), ("lowBatteryPercent", 100)):
            text = str(valuesDict.get(key, "") or "").strip()
            if not text:
                continue
            number = _as_int(text, -1)
            if number < 0 or (top is not None and number > top):
                limit = f" from 0 to {top}" if top is not None else ""
                errors[key] = f"Enter a whole number{limit}, or 0 for off."
        freeze = str(valuesDict.get("freezeWarnBelow", "") or "").strip()
        if freeze and _as_float(freeze) is None:
            errors["freezeWarnBelow"] = "Enter a number of degrees, or leave this blank for off."
        email = str(valuesDict.get("alertEmail", "") or "").strip()
        if email and "@" not in email:
            errors["alertEmail"] = "This does not look like an email address."
        if errors:
            return (False, valuesDict, errors)
        return (True, valuesDict)

    def _realert_gap(self):
        """Seconds between repeat alerts: the Re-alert every setting, but never
        less than the ten-minute urgent floor, so a setting of 1 to 9 minutes
        repeats every ten minutes."""
        return max(self.realert_minutes * 60, URGENT_FLOOR)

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

    def _sensor_source(self, dev_id):
        """Where a watched sensor comes from, for Plugin Info."""
        said = []
        if dev_id in self.picked_sensor_ids:
            said.append("picked in Configure")
        if dev_id == self.leak_sensor_id:
            said.append("the Also watch sensor ID box")
        for status_id, sensor_id in self.status_devices.items():
            if sensor_id == dev_id:
                said.append(f"named by status device {self._sensor_name(status_id)}")
        return _join_names(said) or "unknown"

    def _sync_watches(self):
        """Make self.watches match the settings: add new sensors, drop old ones.
        A sensor that stays keeps its record, so a settings save mid-leak does
        not re-alert or forget an offline notice. A confirmed leak on a sensor
        that is dropped is kept on record, so watching it again (a status device
        stop and start, a settings change) does not respond to it a second time."""
        wanted = self._watched_ids()
        dropped_leak = False
        for dev_id in list(self.watches):
            if dev_id not in wanted:
                watch = self.watches.pop(dev_id)
                if watch.confirmed:
                    self._orphan_leaks[dev_id] = self._leak_entry(watch)
                    dropped_leak = True
        for dev_id in wanted:
            if dev_id not in self.watches:
                watch = _Watch(dev_id)
                entry = self._orphan_leaks.pop(dev_id, None)
                if entry:
                    self._restore_leak(watch, entry)
                self.watches[dev_id] = watch
        if dropped_leak:
            self._save_leak_file()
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
        if self.email_to and self._email_device_ready() is False:
            self.logger.warning(
                "No enabled Email+ mail account was found, so leak alert emails may not go "
                "out. Check Plugins -> Email+.")

    def shutdown(self):
        self._wlm_stopping = True
        self.logger.info("Water Leak Monitor stopped")

    def closedPrefsConfigUi(self, valuesDict, userCancelled):
        if userCancelled:
            return
        self._config_note_logged = False
        self._load_prefs(valuesDict)
        for watch in self.watches.values():
            watch.missing_log_next = 0.0
        self._triggers_checked.clear()
        self.logger.info("Plugin configuration updated")

    # ----------------------------------------------------------------
    # Confirmed leaks kept on disk, so a restart does not respond twice
    # ----------------------------------------------------------------

    @staticmethod
    def _leak_file_path(plugin_id):
        """<install>/Preferences/Plugins/<bundle id>/confirmed_leaks.json, or
        None if the install folder cannot be found (then nothing is kept)."""
        try:
            base = indigo.server.getInstallFolderPath()
        except Exception:
            return None
        if not isinstance(base, str) or not base or not plugin_id:
            return None
        return _os.path.join(base, "Preferences", "Plugins", str(plugin_id), LEAK_FILE_NAME)

    def _load_leak_file(self):
        """The confirmed leaks saved before the last stop: {sensor id: entry}.
        A missing file is empty; a damaged or unknown one starts empty, once warned."""
        path = self._leak_file
        if not path or not _os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = _json.load(handle)
            if not isinstance(data, dict) or data.get("version") != LEAK_FILE_VERSION:
                raise ValueError("not a version 1 leak record")
            leaks = data.get("leaks")
            if not isinstance(leaks, dict):
                raise ValueError("no leak list")
            found = {}
            for key, entry in leaks.items():
                dev_id = _as_int(key, 0)
                if dev_id > 0 and isinstance(entry, dict):
                    found[dev_id] = entry
            return found
        except Exception as exc:
            self.logger.warning(
                f"The saved record of confirmed leaks could not be read ({exc}), so the "
                f"plugin starts with none on record.")
            return {}

    @staticmethod
    def _leak_entry(watch):
        return {
            "name":          watch.name,
            "since":         watch.leaking_since.strftime(STATE_TIME_FORMAT)
                             if watch.leaking_since else "",
            "responded":     bool(watch.responded),
            "response_text": watch.response_text or "",
            "alert_sent":    bool(watch.alert_sent),
            "push_owed":     bool(watch.push_owed),
            "acknowledged":  bool(watch.acknowledged),
        }

    def _restore_leak(self, watch, entry):
        """Put a saved confirmed leak back on a new watch: no second response,
        and no second alert if one was delivered."""
        try:
            since = datetime.strptime(str(entry.get("since", "")), STATE_TIME_FORMAT)
        except (ValueError, TypeError):
            since = datetime.now()
        watch.confirmed      = True
        watch.leaking_since  = since
        watch.responded      = as_bool(entry.get("responded"), True)
        watch.response_text  = str(entry.get("response_text", "") or "")
        watch.alert_sent     = as_bool(entry.get("alert_sent"), False)
        watch.push_owed      = as_bool(entry.get("push_owed"), False)      # absent before 1.13.1
        watch.acknowledged   = as_bool(entry.get("acknowledged"), False)   # absent before 1.13.0
        watch.name           = str(entry.get("name", "") or watch.name)
        now = _time.monotonic()
        watch.realert_at     = now + self._realert_gap()
        watch.urgent_next    = now + URGENT_FLOOR
        self.logger.info(
            f"The leak at {watch.name} confirmed at {_say_clock(since)} on "
            f"{since.strftime('%d-%m-%Y')} is still on record, so it is not responded to again.")

    def _save_leak_file(self):
        """Write every confirmed leak (watched or not) to disk."""
        path = self._leak_file
        if not path:
            return
        with self._leak_file_lock:
            try:
                leaks = {str(dev_id): entry for dev_id, entry in list(self._orphan_leaks.items())}
                for watch in list(self.watches.values()):
                    if watch.confirmed:
                        leaks[str(watch.dev_id)] = self._leak_entry(watch)
            except Exception as exc:
                self.logger.error(f"Could not save the record of confirmed leaks: {exc}")
                return
            self._write_json(path, {"version": LEAK_FILE_VERSION, "leaks": leaks},
                             "the record of confirmed leaks")

    def _write_json(self, path, data, what):
        """Write data to path, utf-8, atomically: a unique temporary file in the
        same folder, flushed and synced, then renamed over the old one. One
        write at a time, so the loop, a menu and a device start or stop cannot
        write over each other. A failure is logged, never raised."""
        with self._leak_file_lock:
            temp = None
            try:
                folder = _os.path.dirname(path)
                _os.makedirs(folder, exist_ok=True)
                handle_fd, temp = _tempfile.mkstemp(prefix=_os.path.basename(path) + ".",
                                                    suffix=".tmp", dir=folder)
                with _os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
                    _json.dump(data, handle, indent=1)
                    handle.flush()
                    _os.fsync(handle.fileno())
                _os.replace(temp, path)
                temp = None
            except Exception as exc:
                self.logger.error(f"Could not save {what}: {exc}")
            finally:
                if temp:
                    try:
                        _os.remove(temp)
                    except OSError:
                        pass

    def _data_file(self, name):
        """A file beside the leak record, or None when there is no leak record path."""
        if not self._leak_file:
            return None
        return _os.path.join(_os.path.dirname(self._leak_file), name)

    def _read_extra(self, name, key, kind, what):
        """The `key` part of a 1.13.0 data file, or None if missing. A damaged
        file is warned about once and read as empty."""
        path = self._data_file(name)
        if not path or not _os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = _json.load(handle)
            if not isinstance(data, dict) or data.get("version") != EXTRA_FILE_VERSION:
                raise ValueError("not a version 1 file")
            found = data.get(key)
            if not isinstance(found, kind):
                raise ValueError(f"no {key} list")
            return found
        except Exception as exc:
            self.logger.warning(f"The saved {what} could not be read ({exc}), so the plugin "
                                f"starts with none.")
            return None

    # ----------------------------------------------------------------
    # Paused sensors (1.13.0), kept on disk so a pause survives a restart
    # ----------------------------------------------------------------

    def _load_pauses(self):
        """{sensor id: epoch seconds the pause ends}. A pause that ended while
        the plugin was stopped is dropped: that sensor is checked from scratch.
        An end more than PAUSE_MAX_MINUTES ahead (a clock set back, an edited
        file) is brought in to PAUSE_MAX_MINUTES from now. An entry written as a
        local time string (the first 1.13.0 build) is converted once."""
        found = {}
        now_e = _epoch()
        changed = False
        for key, entry in (self._read_extra(PAUSE_FILE_NAME, "paused", dict, "list of paused "
                                            "sensors") or {}).items():
            dev_id = _as_int(key, 0)
            if dev_id <= 0 or not isinstance(entry, dict):
                continue
            until = _as_float(entry.get("until_epoch"))
            if until is None:
                try:
                    until = datetime.strptime(str(entry.get("until")), STATE_TIME_FORMAT).timestamp()
                except (ValueError, TypeError, OverflowError, OSError):
                    continue
                changed = True
            name = str(entry.get("name") or f"sensor {dev_id}")
            if until <= now_e:
                self.logger.info(f"The pause on {name} ended while the plugin was stopped, so "
                                 f"it is watched again from scratch.")
                changed = True
                continue
            if until - now_e > PAUSE_MAX_MINUTES * 60:
                until = now_e + PAUSE_MAX_MINUTES * 60
                changed = True
                self.logger.warning(f"The pause on {name} ended more than a day ahead, so it now "
                                    f"ends a day from now.")
            found[dev_id] = until
            self.logger.info(f"{name} is still paused until {_say_when(_local(until))}, so it "
                             f"gives no alerts until then.")
        if changed:
            self._paused = found
            self._save_pauses()
        return found

    def _save_pauses(self):
        path = self._data_file(PAUSE_FILE_NAME)
        if not path:
            return
        paused = {str(dev_id): {"until_epoch": until,
                                "until": _local(until).strftime(STATE_TIME_FORMAT),
                                "name": self._sensor_name(dev_id)}
                  for dev_id, until in list(self._paused.items())}
        self._write_json(path, {"version": EXTRA_FILE_VERSION, "paused": paused},
                         "the list of paused sensors")

    def _is_paused(self, dev_id):
        return dev_id in self._paused

    def _pause_sensor(self, dev_id, minutes):
        """Pause one watched sensor for 1 to 1440 minutes. Returns True if paused."""
        minutes_n = _as_int(minutes, 0)
        if dev_id not in self.watches:
            self.logger.error("Choose a sensor Water Leak Monitor watches to pause it.")
            return False
        if not PAUSE_MIN_MINUTES <= minutes_n <= PAUSE_MAX_MINUTES:
            self.logger.error(f"A pause must be from {PAUSE_MIN_MINUTES} to {PAUSE_MAX_MINUTES} "
                              f"minutes, so {self._sensor_name(dev_id)} was not paused.")
            return False
        watch = self.watches[dev_id]
        watch.name = self._sensor_name(dev_id) if dev_id in indigo.devices else watch.name
        until = _epoch() + minutes_n * 60
        self._paused[dev_id] = until
        if not watch.confirmed:
            watch.confirm_at  = None     # a check in progress is dropped; it starts again after
            watch.wet_seen_at = None
        self._save_pauses()
        length = _describe_duration(minutes_n * 60)
        said_until = _say_when(_local(until))
        if watch.confirmed:
            first = ("" if watch.alert_sent or watch.acknowledged else
                     " Its first alert has not got through yet, so that is still tried.")
            self.logger.warning(
                f"{watch.name} is paused for {length}, until {said_until}, while its "
                f"confirmed leak is still on record. No repeat alerts are sent for it until "
                f"then, and it still shows as a leak.{first}")
        else:
            self.logger.info(
                f"{watch.name} is paused for {length}, until {said_until}. It gives no "
                f"alerts and nothing is switched for it until then. If it still reads wet when "
                f"the pause ends, it is checked again from the start.")
        return True

    def _end_pause(self, dev_id, by_hand=False):
        """End a pause: the sensor is read again from scratch, so a wet reading
        starts a fresh five second check."""
        if self._paused.pop(dev_id, None) is None:
            return False
        watch = self.watches.get(dev_id)
        name = watch.name if watch else self._sensor_name(dev_id)
        if watch is not None:
            watch.last_state = None
            if not watch.confirmed:
                watch.confirm_at  = None
                watch.wet_seen_at = None
        self._save_pauses()
        how = "was resumed by hand" if by_hand else "has ended"
        self.logger.info(f"The pause on {name} {how}, so it is watched again from scratch.")
        return True

    def _check_pause(self, watch):
        """True while the sensor is paused (the tick then leaves it alone);
        ends a pause whose time is up."""
        until = self._paused.get(watch.dev_id)
        if until is None:
            return False
        now_e = _epoch()
        if now_e >= until:
            self._end_pause(watch.dev_id)
            return False
        if until - now_e > PAUSE_MAX_MINUTES * 60:
            # The clock went back: never let a pause last more than a day from now.
            self._paused[watch.dev_id] = now_e + PAUSE_MAX_MINUTES * 60
            self._save_pauses()
            self.logger.warning(f"The clock moved back, so the pause on {watch.name} now ends a "
                                f"day from now at the latest.")
        return True

    def _paused_text(self, watches):
        """'Kitchen Under Sink until 3:42pm', with a leak still on record said."""
        said = []
        for watch in watches:
            until = self._paused.get(watch.dev_id)
            if until is None:
                continue
            text = f"{watch.name} until {_say_when(_local(until))}"
            if watch.confirmed:
                text += " (leak on record, no repeat alerts)"
            said.append(text)
        return _join_names(said)

    # ----------------------------------------------------------------
    # Leak history (1.13.0)
    # ----------------------------------------------------------------

    def _load_history(self):
        found = self._read_extra(HISTORY_FILE_NAME, "leaks", list, "leak history") or []
        return [entry for entry in found if isinstance(entry, dict)][-HISTORY_KEEP:]

    def _add_history(self, name, dev_id, since, response_text, alerted, acknowledged, how):
        """Keep one ended confirmed leak, the newest last, HISTORY_KEEP at most."""
        ended = _now()
        entry = {
            "sensor":        str(name),
            "sensor_id":     int(dev_id),
            "confirmed_at":  since.strftime(STATE_TIME_FORMAT) if since else "",
            "ended_at":      ended.strftime(STATE_TIME_FORMAT),
            "seconds":       int((ended - since).total_seconds()) if since else None,
            "how":           how,
            "response_text": str(response_text or ""),
            "alerted":       bool(alerted),
            "acknowledged":  bool(acknowledged),
        }
        with self._leak_file_lock:
            self._history = (self._history + [entry])[-HISTORY_KEEP:]
            path = self._data_file(HISTORY_FILE_NAME)
            if path:
                self._write_json(path, {"version": EXTRA_FILE_VERSION, "leaks": list(self._history)},
                                 "the leak history")

    @staticmethod
    def _history_sentence(entry):
        """One past leak in plain sentences."""
        name = str(entry.get("sensor") or "a sensor")
        try:
            since = datetime.strptime(str(entry.get("confirmed_at")), STATE_TIME_FORMAT)
        except (ValueError, TypeError):
            since = None
        try:
            ended = datetime.strptime(str(entry.get("ended_at")), STATE_TIME_FORMAT)
        except (ValueError, TypeError):
            ended = None
        if since:
            text = f"{name} found a leak at {_say_clock(since)} on {since.day} " \
                   f"{_MONTHS[since.month - 1]} {since.year}."
        else:
            text = f"{name} found a leak."
        today = _now().date()
        if ended:
            seconds = entry.get("seconds")
            length = (f", {_describe_duration(seconds)} later"
                      if isinstance(seconds, (int, float)) else "")
            if entry.get("how") == "by hand":
                text += f" Its record was cleared by hand at {_say_when(ended, today)}{length}."
            else:
                text += f" It read dry again at {_say_when(ended, today)}{length}."
        done = str(entry.get("response_text") or "").strip()
        text += f" {done}" if done else " Nothing was switched."
        text += " An alert was sent." if entry.get("alerted") else " No alert got through."
        if entry.get("acknowledged"):
            text += " It was acknowledged."
        return text

    def showLeakHistory(self, valuesDict=None, typeId=None):
        """Menu: Show Leak History - the last confirmed leaks, as sentences."""
        current = [w for w in self.watches.values() if w.confirmed]
        if not self._history and not current:
            self.logger.info("No confirmed leak is on record yet.")
            return
        count = len(self._history)
        if count == 1:
            self.logger.info("Leak history, one confirmed leak:")
        elif count:
            self.logger.info(f"Leak history, the last {count} confirmed leaks, oldest first:")
        for entry in self._history:
            self.logger.info(self._history_sentence(entry))
        for watch in current:
            since = watch.leaking_since
            when = f" since {_say_when(since, _now().date())}" if since else ""
            self.logger.info(f"{watch.name} has a confirmed leak on record{when}, which has not "
                             f"read dry yet.")

    # ----------------------------------------------------------------
    # Acknowledge (1.13.0)
    # ----------------------------------------------------------------

    def _acknowledge(self, sensor_id):
        """Stop the repeat alerts for a confirmed leak (one sensor, or every one
        for 0), without clearing it: the latch, the status device and Leak
        Cleared stay as they are."""
        done = [w for w in self.watches.values()
                if w.confirmed and not w.acknowledged and sensor_id in (0, w.dev_id)]
        if not done:
            self.logger.info("There is no confirmed leak to acknowledge.")
            return False
        for watch in done:
            watch.acknowledged = True
        self._save_leak_file()
        names = _join_names([w.name for w in done])
        self.logger.warning(
            f"The leak at {names} {'is' if len(done) == 1 else 'are'} acknowledged, so no more "
            f"repeat alerts are sent for {'it' if len(done) == 1 else 'them'}. "
            f"{'It stays' if len(done) == 1 else 'They stay'} on record until the sensor has "
            f"read dry for a minute.")
        return True

    def acknowledgeLeak(self, valuesDict=None, typeId=None):
        """Menu: Acknowledge a Leak."""
        self._acknowledge(_as_int((valuesDict or {}).get("sensorId"), 0))
        return True

    def acknowledgeLeakAction(self, pluginAction, dev=None, callerWaitingForResult=None):
        """Action: Acknowledge a Leak."""
        self._acknowledge(_as_int(pluginAction.props.get("sensorId"), 0))

    def pauseSensor(self, valuesDict=None, typeId=None):
        """Menu: Pause a Sensor (menu dialogs are not validated, so it is checked here)."""
        values = valuesDict or {}
        self._pause_sensor(_as_int(values.get("sensorId"), 0), values.get("minutes"))
        return True

    def pauseSensorAction(self, pluginAction, dev=None, callerWaitingForResult=None):
        """Action: Pause a Sensor."""
        self._pause_sensor(_as_int(pluginAction.props.get("sensorId"), 0),
                           pluginAction.props.get("minutes"))

    def _resume(self, sensor_id):
        ids = [d for d in list(self._paused) if sensor_id in (0, d)]
        if not ids:
            self.logger.info("No sensor is paused.")
            return
        for dev_id in ids:
            self._end_pause(dev_id, by_hand=True)

    def resumeSensor(self, valuesDict=None, typeId=None):
        """Menu: Resume a Sensor."""
        self._resume(_as_int((valuesDict or {}).get("sensorId"), 0))
        return True

    def resumeSensorAction(self, pluginAction, dev=None, callerWaitingForResult=None):
        """Action: Resume a Sensor."""
        self._resume(_as_int(pluginAction.props.get("sensorId"), 0))

    def validateActionConfigUi(self, valuesDict, typeId, actionId):
        """Pause a Sensor: a watched sensor and 1 to 1440 minutes."""
        errors = indigo.Dict()
        if typeId == "pauseSensor":
            if _as_int(valuesDict.get("sensorId"), 0) <= 0:
                errors["sensorId"] = "Choose the sensor to pause."
            minutes = _as_int(valuesDict.get("minutes"), 0)
            if not PAUSE_MIN_MINUTES <= minutes <= PAUSE_MAX_MINUTES:
                errors["minutes"] = (f"Enter a whole number of minutes from {PAUSE_MIN_MINUTES} "
                                     f"to {PAUSE_MAX_MINUTES}.")
        if errors:
            return (False, valuesDict, errors)
        return (True, valuesDict)

    # ----------------------------------------------------------------
    # Room and freeze warning (1.13.0)
    # ----------------------------------------------------------------

    def _place(self, dev_id, name):
        """The sensor's name with 'in <folder>' when it sits in an Indigo device
        folder whose name it does not already carry. Just the name otherwise."""
        try:
            folder_id = getattr(indigo.devices[dev_id], "folderId", 0) or 0
            if not folder_id:
                return name
            room = str(indigo.devices.folders[folder_id].name or "").strip()
        except Exception:
            return name
        if not room or room.lower() in str(name).lower():
            return name
        return f"{name} in {room}"

    @staticmethod
    def _sensor_temperature(sensor):
        """The sensor's own temperature, or None: a 'temperature' state, or
        sensorValue only on a device whose type says it is a temperature."""
        states = getattr(sensor, "states", {}) or {}
        if "temperature" in states:
            return _as_float(states.get("temperature"))
        if "sensorValue" in states:
            sub = getattr(sensor, "subType", None)
            enum = getattr(getattr(indigo, "kSensorDeviceSubType", None), "Temperature", None)
            if sub is not None and (sub == enum or str(sub).split(".")[-1].lower() == "temperature"):
                return _as_float(states.get("sensorValue"))
        return None

    def _check_freeze(self, watch, sensor, now):
        """Optional: one normal-priority warning when the sensor reads below the
        freeze limit, one when it is back above the limit plus a degree. At most
        one cold warning per sensor every six hours. No temperature: skipped."""
        if self.freeze_below is None:
            return
        temp = self._sensor_temperature(sensor)
        if temp is None:
            return
        limit = self.freeze_below
        if temp < limit:
            if watch.freeze_told or now < watch.freeze_retry_at:
                return
            if now < watch.freeze_next:
                watch.freeze_cold = True     # inside the six hours: no second warning
                return
            watch.freeze_cold = True
            place = self._place(watch.dev_id, sensor.name)
            body = (f"{place} reads {_say_degrees(temp)}, below the {_say_degrees(limit)} you "
                    f"chose, so the pipes near it could freeze. Keep the heating on or lag the "
                    f"pipes.")
            if not watch.freeze_retry_at:
                # Said once per cold spell; a retry logs only the "reached nobody" line.
                self.logger.warning(f"{place} reads {_say_degrees(temp)}, below the freeze limit")
            if self._send_status_notice(f"Freezing at {place}", body):
                watch.freeze_told = True
                watch.freeze_next = now + FREEZE_GAP
            else:
                watch.freeze_retry_at = now + ALERT_RETRY_BACKOFF
        elif temp > limit + FREEZE_HYSTERESIS and watch.freeze_cold:
            told = watch.freeze_told
            watch.freeze_cold = False
            watch.freeze_told = False
            watch.freeze_retry_at = 0.0
            if told:
                place = self._place(watch.dev_id, sensor.name)
                self.logger.info(f"{place} reads {_say_degrees(temp)}, above the freeze limit again")
                self._send_status_notice(
                    f"Warmer at {place}",
                    f"{place} reads {_say_degrees(temp)} again, back above the "
                    f"{_say_degrees(limit)} freeze limit.")

    # ----------------------------------------------------------------
    # Lists for the dialogs
    # ----------------------------------------------------------------

    def _sensor_candidates(self):
        """Devices that could be leak sensors: a sensor-class device or a device
        with a Zigbee2MQTT waterLeak state, that has a wet or dry reading.
        Never this plugin's own."""
        found = []
        for dev in indigo.devices:
            dev = indigo.devices[dev] if isinstance(dev, int) else dev
            if getattr(dev, "pluginId", "") == self.pluginId:
                continue
            states = getattr(dev, "states", {}) or {}
            if (_class_is(dev, "SensorDevice") or "waterLeak" in states) and _has_leak_reading(dev):
                found.append((str(dev.id), dev.name))
        return sorted(found, key=lambda pair: pair[1].lower())

    def leakSensorChoices(self, filter="", valuesDict=None, typeId="", targetId=0):
        """Configure: every device that could be a leak sensor."""
        return self._sensor_candidates()

    def sensorFilterChoices(self, filter="", valuesDict=None, typeId="", targetId=0):
        """Status device ('all'): every possible sensor, as choosing one there
        watches it. Events ('any'): only the sensors watched, as an event on any
        other sensor would never run."""
        if filter == "all":
            return [("0", "Every watched sensor")] + self._sensor_candidates()
        return [("0", "Any watched sensor")] + self._watched_choices()

    def _watched_choices(self):
        return sorted(((str(dev_id), self._sensor_name(dev_id)) for dev_id in self._watched_ids()),
                      key=lambda pair: pair[1].lower())

    def watchedSensorChoices(self, filter="", valuesDict=None, typeId="", targetId=0):
        """Menus and actions: the sensors watched now ('all' adds 'every sensor')."""
        found = self._watched_choices()
        if filter == "all":
            return [("0", "Every sensor")] + found
        return found

    def pausedSensorChoices(self, filter="", valuesDict=None, typeId="", targetId=0):
        """Resume a Sensor: every paused sensor, with when its pause ends."""
        found = sorted(((str(dev_id),
                         f"{self._sensor_name(dev_id)} (until {_say_when(_local(until))})")
                        for dev_id, until in list(self._paused.items())),
                       key=lambda pair: pair[1].lower())
        return [("0", "Every paused sensor")] + found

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
        # A device made before a state was added to Devices.xml does not have
        # it until Indigo is told the list changed.
        refresh = getattr(dev, "stateListOrDisplayStateIdChanged", None)
        if callable(refresh):
            try:
                refresh()
            except Exception as exc:
                self.logger.debug(f"Could not refresh the state list of {dev.name}: {exc}")
        self.status_devices[dev.id] = max(0, _as_int(props.get("sensorId"), 0))
        self._trigger_check_after = _time.monotonic() + TRIGGER_CHECK_DELAY
        self._status_written.pop(dev.id, None)
        self._status_image.pop(dev.id, None)
        self._sync_watches()

    def deviceStopComm(self, dev):
        sensor_id = self.status_devices.pop(dev.id, None)
        if sensor_id is None:
            return
        self._status_written.pop(dev.id, None)
        self._status_image.pop(dev.id, None)
        self._sync_watches()
        if sensor_id and sensor_id not in self.watches and not self._wlm_stopping:
            self.logger.warning(
                f"Leak sensor {self._sensor_name(sensor_id)} is no longer watched, because "
                f"the Water Leak Status device {dev.name}, the only place it was chosen, has "
                f"stopped. Pick it in Configure to keep watching it.")
        # Say on the device that it is not live, leaving on/off alone so no
        # trigger runs for a plugin restart.
        try:
            dev.updateStateOnServer("status", value="not watching")
        except Exception as exc:
            self.logger.debug(f"Could not mark {dev.name} as not watching: {exc}")

    def actionControlSensor(self, action, dev):
        """The status device's on/off is read only; Request Status rewrites every state."""
        if action.sensorAction == indigo.kSensorAction.RequestStatus:
            self._status_written.pop(dev.id, None)
            self._status_image.pop(dev.id, None)
            self.logger.info(f"{dev.name} will be brought up to date on the next check")
        else:
            self.logger.info(
                f"{dev.name} shows whether a leak is confirmed, so it cannot be turned on or off")

    def triggerStartProcessing(self, trigger):
        self.event_triggers[trigger.id] = trigger
        self._triggers_checked.discard(trigger.id)
        self._trigger_check_after = _time.monotonic() + TRIGGER_CHECK_DELAY

    def triggerStopProcessing(self, trigger):
        self.event_triggers.pop(trigger.id, None)
        self._triggers_checked.discard(trigger.id)

    def _check_trigger_sensors(self):
        """Once per trigger: warn when a trigger names a sensor the plugin does
        not watch, as it would never run. Waits TRIGGER_CHECK_DELAY after the last
        device or trigger start, as Indigo may start a trigger before the status
        device that names its sensor."""
        if _time.monotonic() < self._trigger_check_after:
            return
        watched = None
        for trigger in list(self.event_triggers.values()):
            if trigger.id in self._triggers_checked:
                continue
            self._triggers_checked.add(trigger.id)
            wanted = _as_int(trigger.pluginProps.get("sensorId"), 0)
            if not wanted:
                continue
            if watched is None:
                watched = self._watched_ids()
            if wanted not in watched:
                self.logger.warning(
                    f"Trigger '{trigger.name}' is set for {self._sensor_name(wanted)}, which "
                    f"Water Leak Monitor does not watch, so it will never run. Pick that sensor "
                    f"in Configure, or choose another in the trigger.")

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

    def _status_write_failed(self, dev_id, exc):
        now = _time.monotonic()
        if now < self._status_error_next.get(dev_id, 0.0):
            return
        self._status_error_next[dev_id] = now + STATUS_ERROR_LOG_GAP
        self.logger.error(f"Could not update Water Leak Status device {dev_id}: {exc} "
                          f"(repeats at most hourly)")

    def _write_status(self, dev_id, values, ui=None):
        """Write only the states that changed since the last write, so SQL
        Logger gets no row for a value that did not move. If the batch is
        refused, each state is tried on its own, so one bad state cannot hold
        back the rest."""
        ui = ui or {}
        written = self._status_written.setdefault(dev_id, {})
        changed = []
        for key, value in values.items():
            pair = (value, ui.get(key))
            if written.get(key) != pair:
                item = {"key": key, "value": value}
                if key in ui:
                    item["uiValue"] = ui[key]
                changed.append((item, pair))
        if not changed:
            return
        try:
            dev = indigo.devices[dev_id]
        except KeyError as exc:
            self._status_write_failed(dev_id, exc)
            return
        try:
            dev.updateStatesOnServer([item for item, _ in changed])
            written.update({item["key"]: pair for item, pair in changed})
            return
        except Exception as exc:
            first_error = exc
        failed = 0
        for item, pair in changed:
            try:
                dev.updateStatesOnServer([item])
                written[item["key"]] = pair
            except Exception:
                failed += 1
        if failed:
            self._status_write_failed(dev_id, first_error)

    def _record_event_on_devices(self, watch, values):
        """Event-time states (last leak, last cleared) on every status device
        that shows this sensor."""
        for dev_id in self._status_ids_for(watch.dev_id):
            self._write_status(dev_id, values)

    def _set_status_image(self, dev_id, status):
        """The device list icon: tripped for a leak, an error mark when a sensor
        is not answering, plain otherwise. Set only when the status changes."""
        if self._status_image.get(dev_id) == status:
            return
        try:
            if status == "leak":
                image = indigo.kStateImageSel.SensorTripped
            elif status == "not answering":
                image = indigo.kStateImageSel.Error
            else:
                image = indigo.kStateImageSel.SensorOff
            indigo.devices[dev_id].updateStateImageOnServer(image)
            self._status_image[dev_id] = status
        except Exception as exc:
            self.logger.debug(f"Could not set the icon of status device {dev_id}: {exc}")

    def _update_status_devices(self):
        """The live summary on each Water Leak Status device."""
        for dev_id, wanted in list(self.status_devices.items()):
            if wanted:
                watches = [self.watches[wanted]] if wanted in self.watches else []
            else:
                watches = list(self.watches.values())
            leaking  = [w for w in watches if w.confirmed]
            checking = [w for w in watches if w.confirm_at is not None and not w.confirmed]
            paused   = [w for w in watches if self._is_paused(w.dev_id)]
            silent   = [w for w in watches if w.not_answering and not self._is_paused(w.dev_id)]
            if leaking:
                status = "leak"
            elif checking:
                status = "checking"
            elif silent:
                status = "not answering"
            elif paused:
                status = "paused"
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
                "sensorsPaused":       len(paused),
                "pausedSensors":       self._paused_text(paused),
            }, ui={"onOffState": STATUS_UI_TEXT[status]})
            self._set_status_image(dev_id, status)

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
            self._wlm_stopping = True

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
        for step in (self._check_shutoff_readback, self._check_trigger_sensors,
                     self._send_owed_push, self._send_unsent):
            try:
                step()
            except self.StopThread:
                raise
            except Exception as exc:
                self.logger.error(f"Leak-check step failed: {exc}", exc_info=True)
        if self.status_devices:
            self._update_status_devices()

    def _leak_state(self, sensor):
        """Read the sensor's leak state: True wet, False dry, None when it has
        no reading at all. Prefers the Zigbee2MQTT 'waterLeak' state; falls back
        to the native on/off, so Z-Wave and other leak sensors are watched too."""
        states = getattr(sensor, "states", {}) or {}
        if "waterLeak" in states:
            return as_bool(states.get("waterLeak"), None)
        on = getattr(sensor, "onState", None)
        if on is None and "onOffState" in states:
            on = states.get("onOffState")
        if on is None:
            return None
        return as_bool(on, None)

    @staticmethod
    def _unavailable_reason(sensor):
        """Why the sensor cannot be read, or "" if it can: Indigo's error text
        for a device that has stopped answering, or "disabled"."""
        err = getattr(sensor, "errorState", None)
        if err:
            return str(err)
        if getattr(sensor, "enabled", True) is False:
            return REASON_DISABLED
        return ""

    def _note_unconfigured(self):
        """No usable sensor: say so ONCE (per start or settings save)."""
        if self._config_note_logged:
            return
        self._config_note_logged = True
        if self._sensor_id_bad:
            return      # _load_prefs has already warned about the box
        self.logger.info(
            "No leak sensor chosen yet, so nothing is being watched. Pick your sensors "
            "in Plugins -> Water Leak Monitor -> Configure."
        )

    def _log_sensor_missing(self, watch):
        """The configured ID matches no device. Rate-limited ERROR."""
        now = _time.monotonic()
        if now < watch.missing_log_next:
            return
        watch.missing_log_next = now + NOT_FOUND_LOG_GAP
        self.logger.error(
            f"Leak sensor not found (ID: {watch.dev_id}) - it is not being watched. "
            f"Check the sensors chosen in Configure. (Repeats hourly until fixed.)"
        )

    def _sensor_lost(self, watch, name, reason, now):
        """The sensor cannot be read (error, disabled, deleted, no reading).
        A confirmed leak stays on record and its alerts carry on; a wet reading
        still being checked becomes a 'possible leak' alert."""
        was_wet = watch.last_state is True or watch.confirm_at is not None
        if watch.confirmed:
            watch.confirm_at = None
            watch.dry_since = None
            watch.wet_after_outage = True
        else:
            if was_wet and watch.possible_at is None and watch.offline_since is None:
                watch.possible_at = watch.wet_seen_at or datetime.now()
            watch.reset_leak()
        watch.last_state = None
        if watch.offline_since is None:
            watch.offline_since = now
        if watch.possible_at is not None and not watch.possible_done:
            self._note_possible_leak(watch, name, reason, now)
        else:
            self._note_sensor_unavailable(watch, name, reason, now)
        if watch.confirmed:
            self._deliver(watch, now, lost_reason=reason)

    def _note_possible_leak(self, watch, name, reason, now):
        """A sensor read wet and stopped answering before the retest: an urgent
        alert, outside the not-answering gap but inside the urgent floor."""
        if now < watch.possible_retry_at:
            return
        if now < watch.urgent_next:
            # Inside the urgent floor: no second urgent alert, but the ordinary
            # not-answering message still says it read wet, sent even inside
            # the not-answering gap, and tried again until someone gets it.
            self.logger.warning(
                f"Leak sensor '{name}' read wet and then stopped answering; an urgent alert "
                f"went out for it less than {URGENT_FLOOR // 60} minutes ago, so no new one")
            if self._note_sensor_unavailable(watch, name, reason, now,
                                             wet_at=watch.possible_at, force=True):
                watch.possible_done = True
            else:
                watch.possible_retry_at = now + ALERT_RETRY_BACKOFF
            return
        self.logger.error(f"[!] POSSIBLE LEAK at {name}: it read wet, then stopped answering "
                          f"({reason}) before the retest")
        place = self._place(watch.dev_id, name)
        title = f"Possible water leak at {place}"
        body = (f"{place} read wet at {_say_when(watch.possible_at)}, then stopped answering "
                f"before the {QUICK_RETEST_DELAY} second check, so Water Leak Monitor cannot "
                f"tell whether there is a leak. {_sentence_start(_reason_phrase(reason))}. "
                f"Check it now.")
        delivered = self._send_urgent(title, body)
        if not watch.offline_event_fired:
            watch.offline_event_fired = True
            self._fire_event("sensorNotAnswering", watch.dev_id)
        if delivered:
            watch.possible_done = True
            watch.offline_notified = True
            watch.offline_notice_next = now + SENSOR_NOTICE_GAP
            watch.urgent_next = now + URGENT_FLOOR
        else:
            watch.possible_retry_at = now + ALERT_RETRY_BACKOFF
            self.logger.error(f"The possible leak alert for {name} could not be delivered; "
                              f"trying again in {ALERT_RETRY_BACKOFF}s")

    def _note_sensor_unavailable(self, watch, name, reason, now, wet_at=None, force=False):
        """The sensor cannot be read. Tell the user once (WARNING + Pushover/
        email + trigger), no more than once per SENSOR_NOTICE_GAP. A notice that
        reaches nobody is tried again. wet_at: it read wet then, just before it
        stopped answering (said in the message). force: send even inside the gap.
        Returns True if the message was delivered, False if not, None if not sent."""
        if not force and (watch.offline_notified or now < watch.offline_notice_next):
            return None
        self.logger.warning(
            f"Leak sensor '{name}' is not answering ({reason}) - a leak cannot be "
            f"seen until it is back"
        )
        if reason == REASON_MISSING:
            body = (f"{name} can no longer be found in Indigo, so Water Leak Monitor cannot see "
                    f"whether it is wet. Check the sensors chosen in its settings.")
        elif reason == REASON_NO_READING:
            body = (f"{name} gives no wet or dry reading, so Water Leak Monitor cannot see "
                    f"whether it is wet. Check that the right device is chosen in its settings.")
        else:
            body = (f"{name} has stopped answering, so Water Leak Monitor cannot see whether "
                    f"it is wet. {_sentence_start(_reason_phrase(reason))}. You will get another "
                    f"message when it is back.")
        if wet_at is not None:
            body += (f" It read wet at {_say_when(wet_at)}, just before it stopped answering, "
                     f"so check it for a leak now.")
        if watch.confirmed and watch.leaking_since:
            body += (f" The leak it found at {_say_when(watch.leaking_since)} is still on "
                     f"record.")
        delivered = self._send_status_notice("Leak sensor not answering", body)
        if delivered:
            watch.offline_notified    = True
            watch.offline_notice_next = now + SENSOR_NOTICE_GAP
        else:
            watch.offline_notice_next = now + ALERT_RETRY_BACKOFF
            self.logger.warning(f"The not-answering message for {name} reached nobody; "
                                f"trying again in {ALERT_RETRY_BACKOFF}s")
        if not watch.offline_event_fired:
            watch.offline_event_fired = True
            self._fire_event("sensorNotAnswering", watch.dev_id)
        return delivered

    def _note_sensor_back(self, watch, sensor, wet):
        """The sensor answers again after being unavailable. If the user was
        told it was down, tell them it is back (INFO + Pushover/email); run the
        trigger if 'not answering' ran."""
        watch.possible_at       = None
        watch.possible_done     = False
        watch.possible_retry_at = 0.0
        if watch.offline_since is None:
            return
        away = _time.monotonic() - watch.offline_since
        watch.offline_since = None
        fired = watch.offline_event_fired
        watch.offline_event_fired = False
        if watch.offline_notified:
            watch.offline_notified = False
            self.logger.info(f"Leak sensor '{sensor.name}' is answering again - watching resumed")
            body = (f"{sensor.name} is answering again after {_describe_duration(away)}, and "
                    f"Water Leak Monitor is watching it once more.")
            if watch.confirmed and wet:
                body += " It still reads wet, from the leak found earlier."
            self._send_status_notice("Leak sensor back", body)
        else:
            self.logger.debug(f"Leak sensor '{sensor.name}' answered again after a short drop")
        if fired:
            self._fire_event("sensorAnswering", watch.dev_id)

    def _check_one(self, watch):
        """Check one sensor; confirm, respond and alert on a leak, retrying
        delivery if a confirmed alert could not be sent."""
        now = _time.monotonic()
        try:
            sensor = indigo.devices[watch.dev_id]
        except KeyError:
            if self._check_pause(watch):
                self._deliver_while_paused(watch, now, REASON_MISSING)
                return
            watch.missing = True
            self._log_sensor_missing(watch)
            self._sensor_lost(watch, watch.name, REASON_MISSING, now)
            return
        watch.name = sensor.name
        if self._check_pause(watch):
            # Paused: no alerts, no response, no notices until it ends, except
            # the first alert of a confirmed leak that has not got through yet.
            self._deliver_while_paused(watch, now)
            return
        if watch.missing:
            watch.missing          = False
            watch.missing_log_next = 0.0
            self.logger.info(f"Leak sensor found again (ID: {watch.dev_id}) - watching resumed")

        reason = self._unavailable_reason(sensor)
        wet = None
        if not reason:
            wet = self._leak_state(sensor)
            if wet is None:
                reason = REASON_NO_READING
        if reason:
            if watch.alert_sent or watch.last_state:
                self.logger.debug(f"Sensor '{sensor.name}' unavailable ({reason})")
            self._sensor_lost(watch, sensor.name, reason, now)
            return
        self._note_sensor_back(watch, sensor, wet)
        self._check_health(watch, sensor, now)
        self._check_freeze(watch, sensor, now)

        if not wet:
            if watch.confirmed:
                if watch.dry_since is None:
                    watch.dry_since = now
                    self.logger.info(
                        f"Leak sensor '{sensor.name}' reads dry; the leak is cleared once it "
                        f"has stayed dry for {DRY_HOLD_SECONDS} seconds")
                if now - watch.dry_since >= DRY_HOLD_SECONDS:
                    self._leak_cleared(watch)
                elif not watch.alert_sent:
                    self._deliver(watch, now)
                watch.last_state = False
                return
            if watch.last_state:
                self.logger.info(f"Leak sensor '{sensor.name}' cleared")
            watch.reset_leak()
            watch.last_state = False
            return

        watch.dry_since = None
        if watch.confirmed and watch.wet_after_outage:
            # A latched leak reads wet again after the sensor dropped out: send
            # the urgent alert once per return, no more often than URGENT_FLOOR.
            # No second shut-off or action group (watch.responded stays set).
            watch.wet_after_outage = False
            if watch.acknowledged:
                self.logger.warning(f"[!] LEAK STILL WET after the sensor returned "
                                    f"({sensor.name}); it is acknowledged, so no new alert")
            elif watch.alert_sent:
                if now >= watch.urgent_next:
                    self.logger.warning(f"[!] LEAK STILL WET after the sensor returned "
                                        f"({sensor.name}) - alerting again")
                    self._send_alerts(watch, still=True)
                    watch.urgent_next = now + URGENT_FLOOR
                    watch.realert_at = now + self._realert_gap()
                else:
                    self.logger.warning(
                        f"[!] LEAK STILL WET after the sensor returned ({sensor.name}); an "
                        f"urgent alert went out less than {URGENT_FLOOR // 60} minutes ago, "
                        f"so no new one")
        if not watch.confirmed:
            if watch.confirm_at is None:
                self.logger.warning(
                    f"[!] LEAK DETECTED at {sensor.name} - checking again in "
                    f"{QUICK_RETEST_DELAY}s before alerting")
                watch.confirm_at = now + QUICK_RETEST_DELAY
                watch.wet_seen_at = datetime.now()
            if now >= watch.confirm_at:
                watch.confirm_at = None
                if self._quick_confirm_leak(watch):
                    self._leak_confirmed(watch)
                # A false alarm does not latch: if the sensor still reads wet on
                # the next tick, a fresh confirmation starts, so a leak that
                # flickered dry at the retest is still caught.

        if watch.confirmed:
            self._deliver(watch, now)
        watch.last_state = True

    def _deliver_while_paused(self, watch, now, lost_reason=None):
        """A pause never stops the first alert of a confirmed leak from being
        retried until it gets through; it stops only the repeats."""
        if watch.confirmed and not watch.alert_sent and not watch.acknowledged:
            self._deliver(watch, now, lost_reason=lost_reason)

    def _deliver(self, watch, now, lost_reason=None):
        """A confirmed leak's alert: send it until one channel takes it, then
        repeat it every reAlertMinutes if set. Runs whether or not the sensor is
        answering, so a leak is never dropped because its sensor went quiet.
        An acknowledged leak gets no more alerts (1.13.0)."""
        if watch.acknowledged:
            return
        if not watch.alert_sent:
            if now < watch.alert_retry_at:
                return
            if self._send_alerts(watch, lost_reason=lost_reason):
                watch.alert_sent = True
                watch.realert_at = now + self._realert_gap()
                watch.urgent_next = now + URGENT_FLOOR
                self._save_leak_file()
            else:
                # Confirmed leak, but nothing was delivered - keep trying. The
                # wait runs from the end of the send, which can itself be slow.
                watch.alert_retry_at = _time.monotonic() + ALERT_RETRY_BACKOFF
                self.logger.error(
                    f"[!] LEAK CONFIRMED at {watch.name} but NO alert could be delivered - "
                    f"retrying in {ALERT_RETRY_BACKOFF}s"
                )
        elif self.realert_minutes > 0 and now >= watch.realert_at:
            # Escalation: the leak is still active and was already alerted -
            # re-notify every reAlertMinutes (never under the ten-minute urgent
            # floor) so a persisting flood keeps nagging. It moves the floor on,
            # so a "still wet" alert after an outage cannot follow seconds later.
            self.logger.warning(f"[!] LEAK STILL ACTIVE - re-alerting ({watch.name})")
            self._send_alerts(watch, still=True, lost_reason=lost_reason)
            watch.realert_at = now + self._realert_gap()
            watch.urgent_next = now + URGENT_FLOOR

    def _late_must_wait(self):
        """True while a late message may not hold up the loop: a sensor is being
        checked, a leak has reached nobody, something was sent a moment ago, or
        a repeat alert or a "dry again" is about to go. Each send can hang, and
        two together would keep a second sensor's shut-off waiting for both."""
        now = _time.monotonic()
        if now - self._last_send_end < LATE_SEND_QUIET:
            return True
        return any(w.confirm_at is not None
                   or (w.confirmed and not w.acknowledged
                       and (not w.alert_sent or w.dry_since is not None
                            or (self.realert_minutes > 0
                                and w.realert_at - now < LATE_SEND_CLEAR)))
                   for w in list(self.watches.values()))

    def _send_owed_push(self):
        """Try Pushover again, alone, for a leak whose email was taken while
        Pushover failed. Email+ says yes before it has sent anything, so with
        the internet down that yes proves nothing (1.13.1)."""
        if self._late_must_wait():
            return
        for watch in list(self.watches.values()):
            if (not watch.confirmed or not watch.push_owed or watch.acknowledged
                    or _time.monotonic() < watch.push_retry_at):
                continue
            title, body = self._compose_alert(self._place(watch.dev_id, watch.name),
                                              watch.leaking_since, watch.response_text)
            if not self._send_pushover(_trim(title, TITLE_MAX), _trim(body, BODY_MAX)):
                watch.push_tries += 1
                watch.push_retry_at = _time.monotonic() + (
                    UNSENT_GAP if watch.push_tries < UNSENT_FAST_TRIES else UNSENT_SLOW_GAP)
            else:
                watch.push_owed = False
                self._save_leak_file()
            return                                  # one send a tick

    def _quick_confirm_leak(self, watch):
        """The retest, QUICK_RETEST_DELAY after the first wet reading: read the
        sensor once more. Unavailable or dry means no leak (yet)."""
        try:
            sensor = indigo.devices[watch.dev_id]
            # The same test as the main loop (v1.10.2): an error OR a
            # disabled sensor, or no reading at all.
            reason = self._unavailable_reason(sensor)
            wet = None if reason else self._leak_state(sensor)
            if reason or wet is None:
                self.logger.info(f"Sensor '{sensor.name}' unavailable on the retest "
                                 f"({reason or REASON_NO_READING}) - cancelling")
                return False
            if not wet:
                self.logger.info(f"Leak at '{sensor.name}' cleared on the retest - false alarm")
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
        watch.leaking_since = _now()
        if not watch.responded:
            watch.responded     = True
            watch.response_text = self._run_response(watch.name)
        self._save_leak_file()
        self._record_event_on_devices(watch, {
            "lastLeakSensor": watch.name,
            "lastLeakTime":   watch.leaking_since.strftime(STATE_TIME_FORMAT),
        })
        self._fire_event("leakConfirmed", watch.dev_id)

    def _leak_cleared(self, watch, by_hand=False):
        """A confirmed leak is over: it read dry long enough, or was cleared by hand."""
        since = watch.leaking_since
        responded_shutoff = bool(watch.responded and self.shutoff_device_id)
        if by_hand:
            self.logger.info(f"The leak record for '{watch.name}' was cleared by hand")
        else:
            self.logger.info(f"Leak sensor '{watch.name}' is dry again")
        self._record_event_on_devices(watch, {
            "lastClearedTime": _now().strftime(STATE_TIME_FORMAT),
        })
        self._fire_event("leakCleared", watch.dev_id)
        self._add_history(watch.name, watch.dev_id, since, watch.response_text,
                          watch.alert_sent, watch.acknowledged,
                          "by hand" if by_hand else "dry")
        untold = not by_hand and not watch.alert_sent and not watch.acknowledged
        if untold:
            # Over before any alert got through: say so once, late, in place of
            # the "dry again" message. It is only a message: nothing is shut off
            # or run again for it.
            self._add_unsent(watch, since)
        elif not by_hand and watch.push_owed and not watch.acknowledged:
            self._add_unsent(watch, since)      # the email went; Pushover is still owed
        if self.tell_when_dry and not by_hand and not untold:
            body = f"{watch.name} is dry again."
            if since:
                body += (f" It was wet for {_describe_duration((_now() - since).total_seconds())}, "
                         f"from {_say_when(since, _now().date())}.")
            if responded_shutoff:
                body += " Nothing has been turned back on, so open the water again yourself once it is safe."
            self._send_status_notice(f"{watch.name} is dry again", body)
        watch.reset_leak()
        self._save_leak_file()

    # ----------------------------------------------------------------
    # Leaks that were over before anyone could be told (1.13.1)
    # ----------------------------------------------------------------

    def _load_unsent(self):
        found = self._read_extra(UNSENT_FILE_NAME, "leaks", list, "unsent leak messages") or []
        kept = []
        for entry in found:
            try:
                good = {"dev_id": int(entry["dev_id"]), "name": str(entry["name"]),
                        "since": float(entry["since"]), "ended": float(entry["ended"]),
                        "times": max(1, int(entry.get("times", 1))),
                        "emailed": entry.get("emailed") is True,
                        "push_owed": entry.get("push_owed") is True,
                        "response_text": str(entry.get("response_text", "") or "")}
                for key in ("since", "ended"):
                    datetime.fromtimestamp(good[key])       # a time the clock can show
                kept.append(good)
            except Exception:
                self.logger.warning("One saved message about a past leak was damaged and has "
                                    "been dropped")
        return kept

    def _save_unsent(self):
        path = self._data_file(UNSENT_FILE_NAME)
        if path:
            keys = ("dev_id", "name", "since", "ended", "times", "emailed", "push_owed",
                    "response_text")
            self._write_json(path, {"version": EXTRA_FILE_VERSION,
                                    "leaks": [{k: e[k] for k in keys} for e in self._unsent]},
                             "the unsent leak messages")

    def _add_unsent(self, watch, since):
        """One entry a sensor: leaks that follow each other make one message."""
        ended = _now()
        entry = next((e for e in self._unsent if e["dev_id"] == watch.dev_id), None)
        if entry is None:
            entry = {"dev_id": watch.dev_id, "since": (since or ended).timestamp(), "times": 0,
                     "emailed": True, "push_owed": False, "response_text": ""}
            self._unsent.append(entry)
        entry["name"] = self._place(watch.dev_id, watch.name)
        entry["ended"] = ended.timestamp()
        entry["times"] += 1
        # Email+ already has every one of these leaks: only Pushover is still owed.
        entry["emailed"] = entry["emailed"] and watch.push_owed
        entry["push_owed"] = entry["push_owed"] or watch.push_owed
        entry["response_text"] = watch.response_text or entry["response_text"]
        self._save_unsent()
        self.logger.warning(f"The leak at {watch.name} is over, but the alert about it did not "
                            f"get through. One message about it will be sent as soon as it can be.")

    def _send_unsent(self):
        """Send one message for a past leak nobody was told about, until it is
        taken. One a tick, and none while any sensor is wet: a live leak comes
        first, and a send can be slow. A leak that is acknowledged, or whose
        sensor has stopped answering, does not hold it up: that could be for ever."""
        if not self._unsent or self._late_must_wait() \
                or any((w.confirmed or w.last_state) and not w.acknowledged and not w.not_answering
                       for w in list(self.watches.values())):
            return
        entry = next((e for e in self._unsent if _time.monotonic() >= e.get("next", 0.0)), None)
        if entry is None:
            return
        since = datetime.fromtimestamp(entry["since"])
        ended = datetime.fromtimestamp(entry["ended"])
        today = _now().date()
        times = f", {entry['times']} times in all" if entry["times"] > 1 else ""
        body = (f"{entry['name']} found water at {_say_when(since, today)} and was dry again by "
                f"{_say_when(ended, today)}{times}. The alert could not be sent at the time, so "
                f"this is late. Check there for damage and for what caused it.")
        if entry["response_text"]:
            body += f" At the time of the leak the alert would have said: {entry['response_text']}"
            if self.shutoff_device_id:
                body += " The plugin has not turned anything back on."
        title = _trim(f"Earlier water leak at {entry['name']}", TITLE_MAX)
        body = _trim(body, BODY_MAX)
        if not entry["emailed"] and self._send_email(title, body):
            entry["emailed"] = True
            self._save_unsent()                     # so that a restart does not email it again
        pushed = self._send_pushover(title, body, priority="1")
        # Once Pushover has failed, only Pushover will do: one that is missing for
        # a moment, while its plugin restarts, has not delivered anything.
        entry["push_owed"] = entry["push_owed"] or self._push_failed
        done = pushed or (entry["emailed"] and not entry["push_owed"])
        if not done:
            entry["tries"] = entry.get("tries", 0) + 1
            entry["next"] = _time.monotonic() + (
                UNSENT_GAP if entry["tries"] < UNSENT_FAST_TRIES else UNSENT_SLOW_GAP)
            if _now().timestamp() - entry["ended"] <= UNSENT_MAX_AGE:
                return
            self.logger.warning(f"The message about the past leak at {entry['name']} could not "
                                f"be sent for a week, so it has been given up")
        self._unsent.remove(entry)
        self._save_unsent()

    def _run_response(self, location, test=False):
        """On a confirmed leak: tell the shut-off device to turn off (or on) and
        run the action group, if set. Returns a sentence saying what was done,
        for the alert, or "" if nothing was set up. Never re-opens anything, and
        sends the shut-off command once; it is read back, not resent."""
        said = []
        if self.shutoff_device_id:
            command = self.shutoff_command
            try:
                target = indigo.devices[self.shutoff_device_id]
            except KeyError:
                target = None
                self.logger.error(f"Leak at {location}: the shut-off device "
                                  f"({self.shutoff_device_id}) is not in Indigo")
                said.append("The plugin tried to switch the shut-off device and could not, "
                            "so check it now.")
            if target is not None:
                if getattr(target, "enabled", True) is False:
                    self.logger.error(f"Leak at {location}: {target.name} is disabled in Indigo, "
                                      f"so it was not told to turn {command}")
                    said.append(f"{target.name} is disabled in Indigo, so it could not be told "
                                f"to turn {command}. Check it now.")
                else:
                    error = getattr(target, "errorState", None)
                    try:
                        if command == "on":
                            indigo.device.turnOn(target.id)
                        else:
                            indigo.device.turnOff(target.id)
                    except Exception as exc:
                        self.logger.error(f"Leak at {location}: could not switch the shut-off "
                                          f"device ({self.shutoff_device_id}): {exc}")
                        said.append("The plugin tried to switch the shut-off device and could "
                                    "not, so check it now.")
                    else:
                        self.logger.warning(f"Leak at {location}: {target.name} told to turn {command}")
                        text = f"{target.name} has been told to turn {command}."
                        if error:
                            text += (" Indigo shows it as not answering, so it may not have "
                                     "heard. Check it now.")
                        said.append(text)
                        self._shutoff_checks.append({
                            "dev_id":   target.id,
                            "name":     target.name,
                            "want_on":  command == "on",
                            "due":      _time.monotonic() + SHUTOFF_CHECK_DELAY,
                            "sent_at":  datetime.now(),
                            "location": location,
                            "test":     test,
                        })
        if self.response_action_group_id:
            try:
                group = indigo.actionGroups[self.response_action_group_id]
                indigo.actionGroup.execute(group.id)
                self.logger.warning(f"Leak at {location}: action group '{group.name}' run")
                said.append(f"The action group {group.name} has been run.")
            except Exception as exc:
                self.logger.error(f"Leak at {location}: could not run the action group "
                                  f"({self.response_action_group_id}): {exc}")
                said.append("The plugin tried to run its action group and could not.")
        return " ".join(said)

    def _check_shutoff_readback(self):
        """About SHUTOFF_CHECK_DELAY after a shut-off command, read the device
        once. If it does not show the wanted state, send one urgent message.
        The command is never sent again."""
        if not self._shutoff_checks:
            return
        now = _time.monotonic()
        due = [c for c in self._shutoff_checks if now >= c["due"]]
        if not due:
            return
        self._shutoff_checks = [c for c in self._shutoff_checks if now < c["due"]]
        for check in due:
            command = "on" if check["want_on"] else "off"
            try:
                dev = indigo.devices[check["dev_id"]]
                on = getattr(dev, "onState", None)
            except KeyError:
                dev, on = None, None
            # A device in error shows its last reading, not what it did just now.
            lost = dev is not None and bool(str(getattr(dev, "errorState", "") or "").strip())
            if on is not None and bool(on) == check["want_on"] and not lost:
                self.logger.info(f"{check['name']} reads {command}, as it was told")
                continue
            if dev is None:
                shown = "it can no longer be found in Indigo"
            elif lost:
                shown = "Indigo shows it as not answering, so there is no knowing whether it did"
            elif on is None:
                shown = (f"it has not reported turning {command} yet, and Indigo shows no on or "
                         f"off reading for it")
            else:
                shown = (f"it has not reported turning {command} yet, and Indigo still shows it "
                         f"{'on' if on else 'off'}")
            self.logger.error(f"[!] {check['name']} was told to turn {command} but {shown}")
            test = bool(check.get("test"))
            title = f"{'TEST: ' if test else ''}Check {check['name']} now"
            body = (f"{check['name']} was told to turn {command} at {_say_clock(check['sent_at'])} "
                    f"because of the leak at {check['location']}, but about "
                    f"{SHUTOFF_CHECK_DELAY} seconds later {shown}. A slow valve can take longer, "
                    f"but the plugin will not send the command again, so check it by hand now.")
            self._send_urgent(title, body, test=test, priority="0" if test else None)

    def _check_health(self, watch, sensor, now):
        """Optional: a sensor not heard from for quietDays, or a low battery.
        Each is said once, and again only after it has been put right."""
        if now < watch.health_next:
            return
        if self.quiet_days > 0:
            last = getattr(sensor, "lastSuccessfulComm", None)
            if isinstance(last, datetime):
                quiet = (datetime.now() - last).total_seconds() > self.quiet_days * 86400
                if quiet and not watch.quiet_notified:
                    days = (datetime.now() - last).days
                    body = (f"Water Leak Monitor has not heard from {sensor.name} for "
                            f"{days} day{'' if days == 1 else 's'}, since {_say_clock(last)} on "
                            f"{last.strftime('%d-%m-%Y')}. A leak sensor with a flat battery can "
                            f"go quiet without Indigo showing an error, so check it.")
                    if self._send_status_notice(f"{sensor.name} has gone quiet", body):
                        watch.quiet_notified = True
                    else:
                        watch.health_next = now + ALERT_RETRY_BACKOFF
                elif not quiet:
                    watch.quiet_notified = False
        if self.low_battery > 0:
            level = (getattr(sensor, "states", {}) or {}).get("battery")
            if level is None:
                level = getattr(sensor, "batteryLevel", None)
            level = _as_int(level, -1) if level is not None and level != "" else -1
            if 0 <= level <= self.low_battery and not watch.battery_notified:
                body = (f"The battery in {sensor.name} is down to {level}%, at or below the "
                        f"{self.low_battery}% you chose, so change it soon. A leak sensor with a "
                        f"flat battery cannot warn you.")
                if self._send_status_notice(f"{sensor.name} battery low", body):
                    watch.battery_notified = True
                else:
                    watch.health_next = now + ALERT_RETRY_BACKOFF
            elif level > self.low_battery + 5:
                watch.battery_notified = False

    # ----------------------------------------------------------------
    # Alerting
    # ----------------------------------------------------------------

    def _compose_alert(self, location, found_at=None, response="", still=False, test=False,
                       lost_reason=None, simulated=False):
        """(title, body) in plain sentences."""
        when = found_at or datetime.now()
        ago = _describe_duration((datetime.now() - when).total_seconds())
        if test:
            title = "Water leak test"
            body = (f"This is a test of the leak alert for {location}. If you can read it, "
                    f"leak alerts reach you.")
        elif simulated:
            title = f"TEST: Water leak at {location}"
            body = (f"This is a test, not a real leak. A real alert would say that {location} "
                    f"found water and was still wet when checked again {QUICK_RETEST_DELAY} "
                    f"seconds later.")
        elif lost_reason:
            title = f"Still a water leak at {location}" if still else f"Water leak at {location}"
            body = (f"A water leak at {location} was confirmed at {_say_when(when)}, {ago} "
                    f"ago, and {location} has since stopped answering "
                    f"({_reason_phrase(lost_reason)}), so Water Leak Monitor cannot see whether "
                    f"it is still wet. Check it now.")
        elif still:
            title = f"Still a water leak at {location}"
            body = (f"{location} is still wet. The leak was found at {_say_when(when)}, "
                    f"{ago} ago.")
        else:
            title = f"Water leak at {location}"
            body = (f"{location} found water at {_say_clock(when)} and was still wet when "
                    f"checked again {QUICK_RETEST_DELAY} seconds later, so this is a real "
                    f"leak, not a splash.")
        if response:
            body = f"{body} {response}"
        return _trim(title, TITLE_MAX), _trim(body, BODY_MAX)

    def _send_alerts(self, watch, still=False, lost_reason=None):
        """Send Email+ and Pushover alerts for a leak. Returns True if AT LEAST
        ONE channel took it, so the caller only latches on a real hand-over. A
        Pushover that failed while the email was taken is noted as still owed."""
        title, body = self._compose_alert(self._place(watch.dev_id, watch.name),
                                          watch.leaking_since,
                                          watch.response_text, still=still,
                                          lost_reason=lost_reason)
        taken = self._send_urgent(title, body)
        if self._push_taken:
            watch.push_owed = False
        elif taken and not still and self._push_failed:
            watch.push_owed = True
            watch.push_tries = 0
            watch.push_retry_at = _time.monotonic() + UNSENT_GAP
        return taken

    def _send_urgent(self, title, body, test=False, priority=None):
        """Email and Pushover, cut to Pushover's limits. priority None is the
        leak priority (high or Emergency); a test passes "0" (normal)."""
        title = _trim(title, TITLE_MAX)
        body = _trim(body, BODY_MAX)
        email_ok = self._send_email(title, body, test=test)
        push_ok  = self._send_pushover(title, body, priority=priority)
        return email_ok or push_ok

    def _email_subject_for(self, title, test=False):
        if test:
            return _trim(title, TITLE_MAX)
        prefix = self.email_subject
        if not prefix or prefix == DEFAULT_EMAIL_SUBJECT:
            prefix = "[URGENT ALERT]"
            return _trim(f"{prefix} {title}", TITLE_MAX)
        return _trim(f"{prefix}: {title}", TITLE_MAX)

    def _send_email(self, title, body, test=False):
        """Hand the alert to Email+ via indigo.server.sendEmailTo (first SMTP
        device). Returns True if it was taken without an error."""
        if not self.email_to:
            self.logger.error("Cannot send leak alert email - no recipient configured")
            return False
        try:
            indigo.server.sendEmailTo(self.email_to, subject=self._email_subject_for(title, test),
                                      body=body)
            self.logger.info("[OK] Email alert handed to Email+")
            return True
        except Exception as exc:
            self.logger.error(f"Failed to send email: {exc}")
            return False

    def _pushover_users(self):
        """None is the Pushover plugin's default user; a second key if set."""
        users = [None]
        if self.pushover_user2:
            users.append(self.pushover_user2)
        return users

    def _send_pushover(self, title, body, priority=None):
        """Hand the alert to the Pushover plugin (default user, plus the second
        user if set). Returns True if any send was taken without an error.
        _push_failed says a send was tried and none was taken."""
        self._push_failed = self._push_taken = False
        try:
            pushover = indigo.server.getPlugin(PUSHOVER_PLUGIN_ID)
            if pushover is None or not pushover.isEnabled():
                self.logger.warning("Pushover plugin not available - skipping push alert")
                return False
        except Exception as exc:
            self.logger.error(f"Failed to send Pushover alert: {exc}")
            self._push_failed = True
            return False
        taken = False
        for user in self._pushover_users():
            props = {
                "msgTitle":    title,
                "msgBody":     body,
                "msgPriority": priority or self.leak_priority,
                "msgSound":    "vibrate",
            }
            if user:
                props["msgUser"] = user
            try:
                pushover.executeAction("send", props=props)
                taken = True
            except Exception as exc:
                self.logger.error(f"Failed to send Pushover alert: {exc}")
        self._push_failed = not taken
        self._push_taken = taken
        self._last_send_end = _time.monotonic()
        if taken:
            self.logger.info("[OK] Pushover alert handed to Pushover")
        return taken

    def _send_status_notice(self, title, body):
        """Send a sensor-status notice (not a leak): email + normal-priority
        Pushover. Returns True if at least one channel accepted it."""
        title = _trim(title, TITLE_MAX)
        body = _trim(body, BODY_MAX)
        email_ok = False
        if self.email_to:
            try:
                indigo.server.sendEmailTo(self.email_to,
                                          subject=_trim(f"Water Leak Monitor: {title}", TITLE_MAX),
                                          body=body)
                email_ok = True
            except Exception as exc:
                self.logger.error(f"Failed to send sensor status email: {exc}")
        push_ok = False
        try:
            pushover = indigo.server.getPlugin(PUSHOVER_PLUGIN_ID)
            if pushover is not None and pushover.isEnabled():
                for user in self._pushover_users():
                    props = {
                        "msgTitle":    title,
                        "msgBody":     body,
                        "msgPriority": "0",
                        "msgSound":    "vibrate",
                    }
                    if user:
                        props["msgUser"] = user
                    try:
                        pushover.executeAction("send", props=props)
                        push_ok = True
                    except Exception as exc:
                        self.logger.error(f"Failed to send sensor status Pushover message: {exc}")
        except Exception as exc:
            self.logger.error(f"Failed to send sensor status Pushover message: {exc}")
        if not (email_ok or push_ok):
            self.logger.warning(f"Sensor status message '{title}' reached nobody (no email or "
                                f"Pushover took it)")
        self._last_send_end = _time.monotonic()
        return email_ok or push_ok

    def _email_device_ready(self):
        """True if an enabled Email+ mail account exists, False if none does,
        None if Indigo's device list could not be read."""
        try:
            for dev in indigo.devices:
                dev = indigo.devices[dev] if isinstance(dev, int) else dev
                if getattr(dev, "pluginId", "") == EMAIL_PLUGIN_ID and getattr(dev, "enabled", False):
                    return True
            return False
        except Exception:
            return None

    # ----------------------------------------------------------------
    # Menu handlers and actions
    # ----------------------------------------------------------------

    def _sensor_name(self, dev_id):
        try:
            return indigo.devices[dev_id].name
        except KeyError:
            return f"sensor {dev_id}"

    def sendTestAlert(self, valuesDict=None, typeId=None):
        """Menu: Send Test Alert - fires the Pushover + email path so the user
        can confirm delivery works WITHOUT waiting for a real leak."""
        self.showPluginInfo()
        if self.email_to and self._email_device_ready() is False:
            self.logger.warning("No enabled Email+ mail account was found, so the test email "
                                "may not go out. Check Plugins -> Email+.")
        ids  = self._watched_ids()
        name = self._sensor_name(ids[0]) if ids else "your leak sensor"
        self.logger.info("Sending a test leak alert by Pushover and email")
        title, body = self._compose_alert(f"{name} (TEST)", test=True)
        email_ok = self._send_email(title, body, test=True)
        push_ok  = self._send_pushover(title, body)
        if email_ok and push_ok:
            self.logger.info("[OK] The test alert was handed to both Email+ and Pushover")
        elif email_ok or push_ok:
            took, missed = ("Email+", "Pushover") if email_ok else ("Pushover", "Email+")
            self.logger.warning(f"The test alert was handed to {took}, but {missed} did not take it")
        else:
            self.logger.error("Test alert FAILED on BOTH channels - check email + Pushover config")

    def simulateLeak(self, valuesDict=None, typeId=None):
        """Menu: Simulate a Leak - sends the leak alert marked TEST for a chosen
        sensor, and if asked runs the shut-off and action group too (with the
        read-back). Nothing is latched and no trigger runs."""
        valuesDict = valuesDict or {}
        dev_id = _as_int(valuesDict.get("sensorId"), 0)
        ids = self._watched_ids()
        if not dev_id and ids:
            dev_id = ids[0]
        name = self._sensor_name(dev_id) if dev_id else "your leak sensor"
        response = ""
        if as_bool(valuesDict.get("runResponse"), False):
            self.logger.warning(f"Simulated leak at {name}: running the shut-off and action group")
            response = self._run_response(f"{name} (TEST)", test=True)
        title, body = self._compose_alert(name, response=response, simulated=True)
        # Normal priority, never Emergency: a test must not page anyone until acknowledged.
        if self._send_urgent(title, body, test=True, priority="0"):
            self.logger.info(f"[OK] Simulated leak alert for {name} handed over")
        else:
            self.logger.error("The simulated leak alert reached nobody - check email + Pushover config")
        return True

    def _reads_wet(self, dev_id):
        """True only if the sensor answers and reads wet now."""
        try:
            sensor = indigo.devices[dev_id]
        except KeyError:
            return False
        if self._unavailable_reason(sensor):
            return False
        return self._leak_state(sensor) is True

    def _clear_leak_record(self, sensor_id):
        """Forget a confirmed leak (one sensor, or every one for 0). A sensor that
        still reads wet is refused: its leak is not over. The Leak Cleared
        trigger runs for every record cleared, watched or not."""
        cleared, refused = [], []
        for watch in list(self.watches.values()):
            if watch.confirmed and sensor_id in (0, watch.dev_id):
                if self._reads_wet(watch.dev_id):
                    refused.append(watch.name)
                    continue
                cleared.append(watch.name)
                self._leak_cleared(watch, by_hand=True)
        for dev_id in list(self._orphan_leaks):
            if sensor_id in (0, dev_id):
                entry = self._orphan_leaks[dev_id]
                name = str(entry.get("name") or f"sensor {dev_id}")
                if self._reads_wet(dev_id):
                    refused.append(name)
                    continue
                self._orphan_leaks.pop(dev_id)
                cleared.append(name)
                try:
                    since = datetime.strptime(str(entry.get("since", "")), STATE_TIME_FORMAT)
                except (ValueError, TypeError):
                    since = None
                self._add_history(name, dev_id, since, entry.get("response_text", ""),
                                  as_bool(entry.get("alert_sent"), False),
                                  as_bool(entry.get("acknowledged"), False), "by hand")
                self.logger.info(f"The leak record for '{name}' was cleared by hand")
                self._fire_event("leakCleared", dev_id)
        self._save_leak_file()
        if refused:
            names = _join_names(refused)
            self.logger.warning(
                f"The leak record for {names} was not cleared, because "
                f"{'it still reads' if len(refused) == 1 else 'they still read'} wet. Dry the "
                f"sensor first, or disable it in Indigo if it is broken.")
        if cleared:
            self.logger.info(f"Leak record cleared for {_join_names(cleared)}")
        elif not refused:
            self.logger.info("There was no confirmed leak on record to clear")

    def clearLeakRecord(self, valuesDict=None, typeId=None):
        """Menu: Clear a Leak Record."""
        self._clear_leak_record(_as_int((valuesDict or {}).get("sensorId"), 0))
        return True

    def clearLeakRecordAction(self, pluginAction, dev=None, callerWaitingForResult=None):
        """Action: Clear a Leak Record."""
        self._clear_leak_record(_as_int(pluginAction.props.get("sensorId"), 0))

    def showPluginInfo(self, valuesDict=None, typeId=None):
        extras = []
        ids = self._watched_ids()
        if not ids:
            extras.append(("Leak sensors:", "none chosen yet"))
        for number, dev_id in enumerate(ids, 1):
            try:
                sensor = indigo.devices[dev_id]
                states = getattr(sensor, "states", {}) or {}
                if "waterLeak" in states:
                    key = "state 'waterLeak'"
                elif _has_leak_reading(sensor):
                    key = "state 'onOffState'"
                else:
                    key = "no leak state found"
                line = f"{sensor.name} (ID {dev_id}, {key}, {self._sensor_source(dev_id)})"
            except KeyError:
                line = f"ID {dev_id} - NOT FOUND ({self._sensor_source(dev_id)})"
            extras.append((f"Leak sensor {number}:", line))
        for watch in self.watches.values():
            if self._is_paused(watch.dev_id):
                extras.append(("Paused:", self._paused_text([watch])))
            if watch.confirmed and watch.acknowledged:
                extras.append(("Acknowledged:", f"the leak at {watch.name}, no repeat alerts"))
        if self.freeze_below is None:
            freeze = "off"
        else:
            freeze = f"below {_say_degrees(self.freeze_below)}"
            no_temp = []
            for dev_id in ids:
                try:
                    if self._sensor_temperature(indigo.devices[dev_id]) is None:
                        no_temp.append(self._sensor_name(dev_id))
                except KeyError:
                    continue
            if no_temp:
                freeze += f" (no temperature on {_join_names(no_temp)}, so skipped)"
        if self.shutoff_device_id:
            shutoff = f"turn {self.shutoff_command} {self._sensor_name(self.shutoff_device_id)}"
        else:
            shutoff = "nothing"
        extras += [
            ("On a leak:",         shutoff),
            ("Action group:",      str(self.response_action_group_id or "none")),
            ("Status devices:",    str(len(self.status_devices))),
            ("Alert email:",       self.email_to or "(not set)"),
            ("Leak priority:",     "emergency" if self.leak_priority == "2" else "high"),
            ("Re-alert every:",    f"{self.realert_minutes} min" if self.realert_minutes > 0 else "off"),
            ("Freeze warning:",    freeze),
            ("Leak history:",      f"{len(self._history)} of the last {HISTORY_KEEP} kept"),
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

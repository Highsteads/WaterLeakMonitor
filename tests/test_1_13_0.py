#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    test_1_13_0.py
# Description: Tests for the five Water Leak Monitor 1.13.0 features: Acknowledge
#              a Leak, Pause and Resume a Sensor, the freeze warning, the room in
#              the alert and the leak history. Each is off or unchanged by default,
#              so the first group proves an upgrade changes nothing. No hardware:
#              sensors, valves, folders and triggers are stand-ins; the data files
#              go in a scratch folder under TMPDIR.
# Author:      CliveS & Claude Opus 5.5
# Date:        17-12-2026
# Version:     1.0

import json
import os
import tempfile
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from _harness import indigo_stub, wlm
from test_batch_w import (A, B, VALVE, _channels, _fired, _props, _tick, _urgent, _wet,
                          house_setup)
from test_plugin import PLUGIN_ID, make_plugin
from test_rebuild_1_11 import FakeStatusDevice, FakeTrigger

START = datetime(2026, 12, 17, 9, 0, 0)


@pytest.fixture
def h(monkeypatch):
    """test_batch_w's house (two dry sensors, a valve, a group, Pushover on,
    a monotonic clock) plus a wall clock for pauses and history."""
    wall = {"now": START}
    monkeypatch.setattr(wlm, "_now", lambda: wall["now"])
    monkeypatch.setattr(wlm, "_epoch", lambda: wall["now"].timestamp())
    for house in house_setup(monkeypatch):
        house["wall"] = wall
        yield house


def _advance(h, seconds):
    """Move both clocks on, without a tick."""
    h["clock"]["t"] += seconds
    h["wall"]["now"] += timedelta(seconds=seconds)


def _normal(h):
    return [x for x in _props(h) if x["msgPriority"] == "0"]


def _logged(p, level="info"):
    return [str(c.args[0]) for c in getattr(p.logger, level).call_args_list]


def _plain(text):
    text.encode("ascii")
    assert "|" not in text and "=" not in text, text
    assert len(text) <= 1024


def _folder(path):
    return os.path.join(path, "Preferences", "Plugins", PLUGIN_ID)


# -- Upgrade: everything off or unchanged by default

def test_upgrade_defaults_change_nothing(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert p._paused == {} and p._history == [] and p.freeze_below is None
    h["s"][A].states["temperature"] = -10
    _tick(p, h, times=3)
    assert _props(h) == []                                # no freeze warning when unset
    assert not os.path.exists(os.path.join(_folder(folder), wlm.PAUSE_FILE_NAME))
    assert not os.path.exists(os.path.join(_folder(folder), wlm.HISTORY_FILE_NAME))


def test_old_leak_file_without_acknowledged_loads(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    os.makedirs(_folder(folder))
    with open(os.path.join(_folder(folder), wlm.LEAK_FILE_NAME), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "leaks": {str(A): {"name": "Kitchen Under Sink",
                                                     "since": "2026-12-16 08:00:00",
                                                     "responded": True, "response_text": "",
                                                     "alert_sent": True}}}, f)
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert p.watches[A].confirmed and not p.watches[A].acknowledged


# -- 1. Acknowledge a Leak

def test_acknowledge_stops_repeat_alerts_but_keeps_the_leak(h):
    p = make_plugin(realert_minutes=20, prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(1, "leakCleared"))
    dev = FakeStatusDevice(9201, sensor_id=A)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _wet(h["s"][A])
    _tick(p, h)
    assert len(_urgent(h)) == 1
    p.acknowledgeLeak({"sensorId": str(A)})
    _tick(p, h, seconds=1200, times=3)
    assert len(_urgent(h)) == 1                           # no re-alert
    assert p.watches[A].confirmed
    assert dev.states["onOffState"] is True and dev.states["status"] == "leak"
    said = " ".join(_logged(p, "warning"))
    assert "is acknowledged, so no more repeat alerts" in said
    _wet(h["s"][A], False)
    _tick(p, h)
    _tick(p, h, seconds=wlm.DRY_HOLD_SECONDS)
    assert _fired(h).count("leakCleared") == 1
    assert not p.watches[A].confirmed and not p.watches[A].acknowledged


def test_acknowledge_all_and_none(h):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})
    p.acknowledgeLeakAction(SimpleNamespace(props={"sensorId": "0"}))
    assert "There is no confirmed leak to acknowledge." in _logged(p)
    _wet(h["s"][A])
    _wet(h["s"][B])
    _tick(p, h)
    p.acknowledgeLeakAction(SimpleNamespace(props={"sensorId": "0"}))
    assert p.watches[A].acknowledged and p.watches[B].acknowledged
    assert any("are acknowledged" in t for t in _logged(p, "warning"))


def test_acknowledge_survives_a_restart(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    prefs = {"leakSensorId": str(A), "reAlertMinutes": "20"}
    p = make_plugin(prefs=prefs, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    p._acknowledge(A)
    q = make_plugin(realert_minutes=20, prefs=prefs, install_dir=folder)
    assert q.watches[A].acknowledged
    before = len(_urgent(h))
    _tick(q, h, seconds=1300, times=3)
    assert len(_urgent(h)) == before


def test_acknowledged_leak_gets_no_alert_when_its_sensor_returns_wet(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _wet(h["s"][A])
    _tick(p, h)
    p._acknowledge(A)
    h["s"][A].errorState = "timeout"
    _tick(p, h, seconds=700)
    h["s"][A].errorState = None
    _tick(p, h, seconds=700)
    assert [x["msgTitle"] for x in _urgent(h)].count("Still a water leak at Kitchen Under Sink") == 0


def test_acknowledged_undelivered_leak_stops_retrying(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    indigo_stub.server.sendEmailTo.side_effect = RuntimeError("down")
    h["pushover"].executeAction.side_effect = RuntimeError("down")
    _wet(h["s"][A])
    _tick(p, h)
    tries = indigo_stub.server.sendEmailTo.call_count
    p._acknowledge(A)
    _tick(p, h, seconds=120, times=3)
    assert indigo_stub.server.sendEmailTo.call_count == tries


# -- 2. Pause and Resume a Sensor

def test_paused_sensor_gives_no_alert_and_no_response(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    assert p._pause_sensor(A, "30")
    _wet(h["s"][A])
    _tick(p, h, times=5)
    assert _props(h) == [] and h["device"].turnOff.call_count == 0
    assert not p.watches[A].confirmed


def test_wet_at_the_end_of_a_pause_is_checked_from_scratch(h, monkeypatch):
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    p._pause_sensor(A, 10)
    _wet(h["s"][A])
    _tick(p, h)
    _advance(h, 600)
    _tick(p, h)                                           # pause ends: a fresh check starts
    assert A not in p._paused
    assert p.watches[A].confirm_at is not None and not p.watches[A].confirmed
    assert _urgent(h) == []
    _tick(p, h, seconds=6)
    assert p.watches[A].confirmed and len(_urgent(h)) == 1
    assert h["device"].turnOff.call_count == 1
    assert any("has ended" in t for t in _logged(p))


def test_pause_survives_a_restart(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    p._pause_sensor(A, 60)
    q = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert q._paused == {A: (START + timedelta(minutes=60)).timestamp()}
    _wet(h["s"][A])
    _tick(q, h, times=3)
    assert _props(h) == []


def test_a_pause_that_ended_while_stopped_is_dropped(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    p._pause_sensor(A, 5)
    h["wall"]["now"] += timedelta(minutes=6)
    q = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert q._paused == {}
    _wet(h["s"][A])
    _tick(q, h)
    assert len(_urgent(h)) == 1


@pytest.mark.parametrize("minutes", ["0", "1441", "abc", "", None])
def test_bad_pause_lengths_are_refused(h, minutes):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    assert not p._pause_sensor(A, minutes)
    assert p._paused == {}


def test_pause_limits_are_inclusive(h):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})
    assert p._pause_sensor(A, 1) and p._pause_sensor(B, 1440)


def test_pausing_an_unwatched_sensor_is_refused(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.pauseSensor({"sensorId": str(B), "minutes": "30"})
    assert p._paused == {}


def test_pausing_a_confirmed_leak_is_said_in_the_log_and_on_the_status_device(h):
    p = make_plugin(realert_minutes=10, prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9202, sensor_id=A)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _wet(h["s"][A])
    _tick(p, h)
    p.pauseSensorAction(SimpleNamespace(props={"sensorId": str(A), "minutes": "120"}))
    assert any("while its confirmed leak is still on record" in t for t in _logged(p, "warning"))
    _tick(p, h, seconds=700)
    assert len(_urgent(h)) == 1                           # no repeat while paused
    assert dev.states["status"] == "leak"
    assert dev.states["sensorsPaused"] == 1
    assert dev.states["pausedSensors"] == ("Kitchen Under Sink until 11am "
                                           "(leak on record, no repeat alerts)")


def test_status_device_shows_paused_and_resume_by_hand(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9203, sensor_id=0)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _tick(p, h)
    assert dev.states["status"] == "dry" and dev.states["sensorsPaused"] == 0
    p._pause_sensor(A, 45)
    _tick(p, h)
    assert dev.states["status"] == "paused"
    assert dev.states["pausedSensors"] == "Kitchen Under Sink until 9:45am"
    choices = p.pausedSensorChoices()
    assert choices[1] == (str(A), "Kitchen Under Sink (until 9:45am)")
    p.resumeSensor({"sensorId": "0"})
    assert p._paused == {}
    _wet(h["s"][A])
    _tick(p, h)
    assert len(_urgent(h)) == 1 and dev.states["status"] == "leak"


def test_validate_pause_action(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    ok = p.validateActionConfigUi({"sensorId": str(A), "minutes": "30"}, "pauseSensor", 1)
    assert ok[0] is True
    bad = p.validateActionConfigUi({"sensorId": "", "minutes": "2000"}, "pauseSensor", 1)
    assert bad[0] is False and set(bad[2]) == {"sensorId", "minutes"}
    assert p.validateActionConfigUi({}, "acknowledgeLeak", 1)[0] is True


# -- 3. Freeze warning

def _freeze_plugin(h, below="2"):
    return make_plugin(prefs={"leakSensorId": str(A), "freezeWarnBelow": below})


def test_freeze_warning_with_hysteresis_and_six_hour_limit(h):
    p = _freeze_plugin(h)
    s = h["s"][A]
    s.states["temperature"] = 5
    _tick(p, h)
    assert _normal(h) == []
    s.states["temperature"] = 1.5
    _tick(p, h, times=3)
    assert [x["msgTitle"] for x in _normal(h)] == ["Freezing at Kitchen Under Sink"]
    body = _normal(h)[0]["msgBody"]
    _plain(body)
    assert "1.5 degrees, below the 2 degrees" in body
    s.states["temperature"] = 2.8                         # above 2, not above 3
    _tick(p, h)
    assert len(_normal(h)) == 1
    s.states["temperature"] = 3.5
    _tick(p, h, times=2)
    assert [x["msgTitle"] for x in _normal(h)][-1] == "Warmer at Kitchen Under Sink"
    assert len(_normal(h)) == 2
    s.states["temperature"] = 1
    _tick(p, h, seconds=3600)                             # within six hours: no new warning
    assert len(_normal(h)) == 2
    s.states["temperature"] = 4
    _tick(p, h)                                           # never told, so no warm message
    assert len(_normal(h)) == 2
    s.states["temperature"] = 1
    _tick(p, h, seconds=6 * 3600)
    assert [x["msgTitle"] for x in _normal(h)][-1] == "Freezing at Kitchen Under Sink"


def test_freeze_warning_skips_sensors_without_a_temperature(h):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": "",
                           "freezeWarnBelow": "2"})
    h["s"][A].states["temperature"] = -1
    _tick(p, h, times=2)
    assert len(_normal(h)) == 1                           # only A has a temperature
    assert p._sensor_temperature(h["s"][B]) is None


def test_plugin_info_lists_sensors_without_a_temperature(h, monkeypatch):
    seen = {}
    monkeypatch.setattr(wlm, "log_startup_banner",
                        lambda *a, extras=None, **k: seen.update(extras=extras))
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": "",
                           "freezeWarnBelow": "-1.5"})
    h["s"][A].states["temperature"] = 4
    p.showPluginInfo()
    extras = dict(seen["extras"])
    assert extras["Freeze warning:"] == ("below -1.5 degrees (no temperature on Bathroom Boiler, "
                                         "so skipped)")


def test_sensor_value_counts_only_on_a_temperature_device(h):
    p = _freeze_plugin(h)
    plain = SimpleNamespace(states={"sensorValue": -3}, subType="Humidity")
    temp = SimpleNamespace(states={"sensorValue": -3}, subType="kSensorDeviceSubType.Temperature")
    assert p._sensor_temperature(plain) is None
    assert p._sensor_temperature(temp) == -3.0
    assert p._sensor_temperature(SimpleNamespace(states={"temperature": "n/a"})) is None


def test_freeze_setting_is_validated(h):
    p = _freeze_plugin(h)
    bad = p.validatePrefsConfigUi({"freezeWarnBelow": "cold"})
    assert bad[0] is False and "freezeWarnBelow" in bad[2]
    assert p.validatePrefsConfigUi({"freezeWarnBelow": "-2"})[0] is True
    assert p.validatePrefsConfigUi({"freezeWarnBelow": ""})[0] is True


def test_paused_sensor_gets_no_freeze_warning(h):
    p = _freeze_plugin(h)
    p._pause_sensor(A, 30)
    h["s"][A].states["temperature"] = -4
    _tick(p, h, times=3)
    assert _props(h) == []


# -- 4. Room in the alert

class _FolderDevices(dict):
    def __init__(self, base, folders):
        super().__init__(base)
        self.folders = folders


def _with_folders(h, folders):
    old = indigo_stub.devices
    indigo_stub.devices = _FolderDevices(old, folders)
    return old


def test_alert_names_the_room(h):
    h["s"][A].folderId = 55
    old = _with_folders(h, {55: SimpleNamespace(name="Utility Room")})
    try:
        p = make_plugin(prefs={"leakSensorId": str(A)})
        _wet(h["s"][A])
        _tick(p, h)
    finally:
        indigo_stub.devices = old
    assert _urgent(h)[0]["msgTitle"] == "Water leak at Kitchen Under Sink in Utility Room"
    assert _urgent(h)[0]["msgBody"].startswith("Kitchen Under Sink in Utility Room found water")


@pytest.mark.parametrize("folder_id,folders", [
    (0, {}),                                              # not in a folder
    (56, {56: SimpleNamespace(name="Kitchen")}),          # the name already says it
    (57, {}),                                             # the folder cannot be read
])
def test_alert_without_a_room(h, folder_id, folders):
    h["s"][A].folderId = folder_id
    old = _with_folders(h, folders)
    try:
        p = make_plugin(prefs={"leakSensorId": str(A)})
        _wet(h["s"][A])
        _tick(p, h)
    finally:
        indigo_stub.devices = old
    assert _urgent(h)[0]["msgTitle"] == "Water leak at Kitchen Under Sink"


# -- 5. Leak history

def test_history_records_a_leak_that_dried(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)},
                    install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    _advance(h, 1500)
    _wet(h["s"][A], False)
    _tick(p, h)
    _advance(h, 60)
    _tick(p, h)
    assert len(p._history) == 1
    entry = p._history[0]
    assert entry["how"] == "dry" and entry["alerted"] is True and entry["seconds"] == 1560
    q = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert q._history == p._history
    q.showLeakHistory()
    said = _logged(q)
    assert said[-2] == "Leak history, one confirmed leak:"
    sentence = said[-1]
    _plain(sentence)
    assert sentence.startswith("Kitchen Under Sink found a leak at 9am on 17 December 2026. "
                               "It read dry again at 9:26am, 26 minutes later.")
    assert "Mains Valve has been told to turn off." in sentence and "An alert was sent." in sentence


def test_history_keeps_the_last_twenty(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    for _ in range(wlm.HISTORY_KEEP + 3):
        _wet(h["s"][A])
        _tick(p, h, seconds=700)
        _wet(h["s"][A], False)
        _tick(p, h)
        _tick(p, h, seconds=wlm.DRY_HOLD_SECONDS)
    assert len(p._history) == wlm.HISTORY_KEEP


def test_history_records_a_leak_cleared_by_hand(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    p._acknowledge(A)
    h["s"][A].enabled = False
    p.clearLeakRecord({"sensorId": "0"})
    assert p._history[-1]["how"] == "by hand" and p._history[-1]["acknowledged"] is True
    p.showLeakHistory()
    assert "Its record was cleared by hand at" in _logged(p)[-1]
    assert "It was acknowledged." in _logged(p)[-1]


def test_history_records_an_orphan_cleared_by_hand(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    p.closedPrefsConfigUi({"leakSensorId": str(B)}, False)   # A no longer watched
    assert A in p._orphan_leaks
    _wet(h["s"][A], False)
    p.clearLeakRecord({"sensorId": str(A)})
    assert p._history[-1]["sensor_id"] == A and p._history[-1]["how"] == "by hand"


def test_show_leak_history_when_empty_and_with_a_current_leak(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.showLeakHistory()
    assert _logged(p)[-1] == "No confirmed leak is on record yet."
    _wet(h["s"][A])
    _tick(p, h)
    p.showLeakHistory()
    assert _logged(p)[-1] == ("Kitchen Under Sink has a confirmed leak on record since 9am, "
                              "which has not read dry yet.")


def test_a_damaged_history_file_starts_empty(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    os.makedirs(_folder(folder))
    with open(os.path.join(_folder(folder), wlm.HISTORY_FILE_NAME), "w", encoding="utf-8") as f:
        f.write("{not json")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert p._history == []
    assert any("leak history could not be read" in t for t in _logged(p, "warning"))


def test_new_messages_are_plain(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    for entry in ({"sensor": "X", "confirmed_at": "bad", "ended_at": "", "seconds": None},
                  {"sensor": "Y", "confirmed_at": "2026-12-01 23:05:00",
                   "ended_at": "2026-12-02 01:10:00", "seconds": 7500, "how": "dry",
                   "response_text": "", "alerted": False}):
        _plain(p._history_sentence(entry))
    assert "about 2 hours later" in p._history_sentence(
        {"sensor": "Y", "confirmed_at": "2026-12-01 23:05:00", "ended_at": "2026-12-02 01:10:00",
         "seconds": 7500, "how": "dry"})


def test_new_xml_entries_exist():
    import xml.etree.ElementTree as ET
    from _harness import SERVER_DIR
    menus = {m.get("id") for m in ET.parse(os.path.join(SERVER_DIR, "MenuItems.xml")).getroot()}
    assert {"acknowledgeLeak", "pauseSensor", "resumeSensor", "showLeakHistory"} <= menus
    actions = {a.get("id") for a in ET.parse(os.path.join(SERVER_DIR, "Actions.xml")).getroot()
               if a.tag == "Action"}
    assert {"acknowledgeLeak", "pauseSensor", "resumeSensor"} <= actions
    states = {s.get("id") for s in ET.parse(os.path.join(SERVER_DIR, "Devices.xml")).iter("State")}
    assert {"sensorsPaused", "pausedSensors"} <= states
    fields = {f.get("id") for f in ET.parse(os.path.join(SERVER_DIR, "PluginConfig.xml")).iter("Field")}
    assert "freezeWarnBelow" in fields


def test_a_wet_reading_from_before_a_pause_is_forgotten_when_it_ends(h, monkeypatch):
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _wet(h["s"][A])
    _tick(p, h)                                           # checking
    p._pause_sensor(A, 5)
    p.resumeSensorAction(SimpleNamespace(props={"sensorId": str(A)}))
    h["s"][A].errorState = "timeout"
    _tick(p, h, times=3)
    titles = [x["msgTitle"] for x in _props(h)]
    assert not [t for t in titles if t.startswith("Possible water leak")]
    assert "Leak sensor not answering" in titles


# -- Audit of eeba9e4, H1: a pause never stops an undelivered first alert

@pytest.mark.parametrize("gone", [False, True])
def test_pause_keeps_retrying_an_undelivered_first_alert(h, monkeypatch, gone):
    monkeypatch.setattr(wlm, "ALERT_RETRY_BACKOFF", 60)
    p = make_plugin(realert_minutes=10, prefs={"leakSensorId": str(A)})
    _channels(h, False)
    _wet(h["s"][A])
    _tick(p, h)
    assert p.watches[A].confirmed and not p.watches[A].alert_sent
    p._pause_sensor(A, 120)
    assert any("first alert has not got through yet" in t for t in _logged(p, "warning"))
    if gone:
        del indigo_stub.devices[A]
    _channels(h, True)
    _tick(p, h, seconds=30)
    _tick(p, h, seconds=30)
    leak = [x for x in _urgent(h) if x["msgTitle"] == "Water leak at Kitchen Under Sink"]
    assert len(leak) == 1 and p.watches[A].alert_sent and A in p._paused
    if gone:
        assert "has since stopped answering" in leak[0]["msgBody"]
    _tick(p, h, seconds=700, times=2)
    assert len(_urgent(h)) == 1                           # repeats stay held by the pause


def test_pause_does_not_retry_an_acknowledged_leak(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _channels(h, False)
    _wet(h["s"][A])
    _tick(p, h)
    p._acknowledge(A)
    p._pause_sensor(A, 60)
    _channels(h, True)
    _tick(p, h, seconds=120)
    assert _urgent(h) == []


# -- Audit H2: pause ends are epoch seconds, bounded to a day ahead

def test_a_clock_set_back_cannot_stretch_a_pause(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p._pause_sensor(A, 30)
    h["wall"]["now"] -= timedelta(hours=30)               # the clock goes back
    _tick(p, h)
    ahead = p._paused[A] - h["wall"]["now"].timestamp()
    assert 0 < ahead <= wlm.PAUSE_MAX_MINUTES * 60
    assert any("clock moved back" in t for t in _logged(p, "warning"))


def _write_pauses(folder, entry):
    os.makedirs(_folder(folder), exist_ok=True)
    with open(os.path.join(_folder(folder), wlm.PAUSE_FILE_NAME), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "paused": {str(A): entry}}, f)


def test_a_far_future_pause_is_brought_in_to_a_day(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    _write_pauses(folder, {"until": "2030-01-01 00:00:00", "name": "Kitchen Under Sink"})
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert p._paused[A] == (START + timedelta(minutes=wlm.PAUSE_MAX_MINUTES)).timestamp()
    with open(os.path.join(_folder(folder), wlm.PAUSE_FILE_NAME), encoding="utf-8") as f:
        saved = json.load(f)["paused"][str(A)]
    assert saved["until_epoch"] == p._paused[A]


def test_an_epoch_pause_far_ahead_is_brought_in_too(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    _write_pauses(folder, {"until_epoch": START.timestamp() + 10 * 86400})
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert p._paused[A] - START.timestamp() == wlm.PAUSE_MAX_MINUTES * 60


def test_an_old_format_pause_file_loads(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    _write_pauses(folder, {"until": "2026-12-17 10:00:00", "name": "Kitchen Under Sink"})
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert p._paused == {A: datetime(2026, 12, 17, 10, 0, 0).timestamp()}
    _tick(p, h)
    assert p._paused_text([p.watches[A]]) == "Kitchen Under Sink until 10am"


def test_pause_length_follows_epoch_time_not_local_time(h, monkeypatch):
    """Across the October clock change local time repeats an hour; the pause
    still ends after the minutes asked for, by the epoch clock."""
    p = make_plugin(prefs={"leakSensorId": str(A)})
    epoch = {"t": 1_000_000.0}
    monkeypatch.setattr(wlm, "_epoch", lambda: epoch["t"])
    p._pause_sensor(A, 60)
    assert p._paused[A] == 1_000_000.0 + 3600
    epoch["t"] += 3599
    _tick(p, h)
    assert A in p._paused
    epoch["t"] += 1
    _tick(p, h)
    assert A not in p._paused


# -- Audit fold-ins and surviving mutants

def test_pause_drops_an_in_progress_check_for_the_whole_pause(h, monkeypatch):
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9204, sensor_id=A)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _wet(h["s"][A])
    _tick(p, h)
    assert dev.states["status"] == "checking"
    p._pause_sensor(A, 10)
    for _ in range(5):
        _tick(p, h, seconds=10)
        assert dev.states["status"] == "paused"


def test_freeze_limits_are_strict(h):
    p = _freeze_plugin(h)
    s = h["s"][A]
    s.states["temperature"] = 2                           # at the limit: not below it
    _tick(p, h, times=2)
    assert _normal(h) == []
    s.states["temperature"] = 1.9
    _tick(p, h)
    assert len(_normal(h)) == 1
    s.states["temperature"] = 3                           # limit plus one: not above it
    _tick(p, h)
    assert len(_normal(h)) == 1
    s.states["temperature"] = 3.1
    _tick(p, h)
    assert len(_normal(h)) == 2


def test_an_undeliverable_freeze_warning_logs_once_per_retry(h, monkeypatch):
    monkeypatch.setattr(wlm, "ALERT_RETRY_BACKOFF", 60)
    p = _freeze_plugin(h)
    _channels(h, False)
    h["s"][A].states["temperature"] = -1
    _tick(p, h)
    _tick(p, h, seconds=60, times=3)
    below = [t for t in _logged(p, "warning") if "below the freeze limit" in t]
    nobody = [t for t in _logged(p, "warning") if "reached nobody" in t]
    assert len(below) == 1 and len(nobody) == 4


def test_history_load_is_bounded(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    os.makedirs(_folder(folder))
    leaks = [{"sensor": f"S{n}"} for n in range(25)]
    with open(os.path.join(_folder(folder), wlm.HISTORY_FILE_NAME), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "leaks": leaks}, f)
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert [e["sensor"] for e in p._history] == [f"S{n}" for n in range(5, 25)]


def test_a_paused_sensor_that_stops_answering_says_nothing(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(1, "sensorNotAnswering"))
    dev = FakeStatusDevice(9205, sensor_id=A)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    p._pause_sensor(A, 30)
    h["s"][A].errorState = "timeout"
    _tick(p, h, seconds=60, times=3)
    assert _props(h) == [] and _fired(h) == []
    assert dev.states["status"] == "paused" and dev.states["sensorsNotAnswering"] == 0


def test_resume_is_saved_through_a_restart(h):
    folder = tempfile.mkdtemp(prefix="wlm-113-")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    p._pause_sensor(A, 60)
    p._resume(A)
    q = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert q._paused == {}


def test_a_paused_sensor_deleted_from_indigo_says_nothing(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p._pause_sensor(A, 30)
    del indigo_stub.devices[A]
    _tick(p, h, seconds=60, times=3)
    assert _props(h) == []
    assert not [t for t in _logged(p, "error") if "not found" in t]
    assert not p.watches[A].missing


def test_a_sensor_already_not_answering_reads_paused_once_paused(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9206, sensor_id=A)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    h["s"][A].errorState = "timeout"
    _tick(p, h)
    assert dev.states["status"] == "not answering"
    p._pause_sensor(A, 30)
    _tick(p, h)
    assert dev.states["status"] == "paused" and dev.states["sensorsNotAnswering"] == 0

#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    test_rebuild_1_11.py
# Description: The 1.11.0 rebuild: many sensors, a response on a confirmed leak,
#              the Water Leak Status device and the four trigger events - and,
#              first, that a 1.10 install keeps working unchanged after the upgrade.
#              No hardware is involved: sensors, valves, action groups and
#              triggers are stand-ins with the attributes Indigo's objects have.
# Author:      CliveS & Claude Opus 5.5
# Date:        10-12-2026
# Version:     1.0

import os
import xml.etree.ElementTree as ET
from unittest.mock import MagicMock

import pytest

from _harness import FakeSensor, SERVER_DIR, indigo_stub, reset_server, wlm
from test_plugin import PLUGIN_ID, make_plugin

A, B, C = 1110001, 1110002, 1110003          # made-up sensor ids
VALVE, GROUP = 2220001, 3330001


class SensorDevice(FakeSensor):
    """Named like indigo.SensorDevice, which the dialog lists look for."""


class RelayDevice:
    def __init__(self, dev_id, name):
        self.id, self.name, self.pluginId, self.states = dev_id, name, "other", {}


class FakeStatusDevice:
    def __init__(self, dev_id, sensor_id=0, props=None):
        self.id = dev_id
        self.name = f"Leak Status {dev_id}"
        self.deviceTypeId = "leakStatus"
        self.pluginId = PLUGIN_ID
        self.states = {}
        base = {"sensorId": str(sensor_id)}
        base.update(props if props is not None else dict(wlm.STATUS_DEVICE_PROPS))
        self.pluginProps = base
        self.writes = []
        self.replaced = []

    def updateStatesOnServer(self, items):
        self.writes.append(list(items))
        for item in items:
            self.states[item["key"]] = item["value"]

    def replacePluginPropsOnServer(self, props):
        self.replaced.append(dict(props))


class FakeTrigger:
    def __init__(self, trig_id, event_id, sensor_id=0):
        self.id, self.name, self.pluginTypeId = trig_id, f"t{trig_id}", event_id
        self.pluginProps = {"sensorId": str(sensor_id)}


class FakeGroup:
    def __init__(self, gid, name):
        self.id, self.name = gid, name


@pytest.fixture
def house(monkeypatch):
    """Three dry sensors, a valve, an action group, Pushover on."""
    reset_server()
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 0)
    monkeypatch.setattr(wlm, "ALERT_RETRY_BACKOFF", 0)
    # The dry hold and the urgent floor (batch W) are tested in test_batch_w.py;
    # off here so these tests keep checking what they were written for.
    monkeypatch.setattr(wlm, "DRY_HOLD_SECONDS", 0)
    monkeypatch.setattr(wlm, "URGENT_FLOOR", 0)
    sensors = {
        A: FakeSensor(name="Kitchen Under Sink", states={"onOffState": False}),
        B: FakeSensor(name="Bathroom Boiler", states={"waterLeak": False, "onOffState": False}),
        C: FakeSensor(name="Utility Room", states={"waterLeak": False}),
    }
    for dev_id, sensor in sensors.items():
        sensor.id = dev_id
        sensor.pluginId = "other"
    valve = RelayDevice(VALVE, "Mains Valve")
    saved = dict(indigo_stub.devices)
    indigo_stub.devices.clear()          # only this house's devices, each with an id
    indigo_stub.devices.update(sensors)
    indigo_stub.devices[VALVE] = valve
    device_ns = MagicMock()
    group_ns = MagicMock()
    trigger_ns = MagicMock()
    monkeypatch.setattr(indigo_stub, "device", device_ns, raising=False)
    monkeypatch.setattr(indigo_stub, "actionGroup", group_ns, raising=False)
    monkeypatch.setattr(indigo_stub, "actionGroups", {GROUP: FakeGroup(GROUP, "Leak Lights")},
                        raising=False)
    monkeypatch.setattr(indigo_stub, "trigger", trigger_ns, raising=False)
    pushover = MagicMock()
    pushover.isEnabled.return_value = True
    indigo_stub.server.getPlugin.return_value = pushover
    yield {"s": sensors, "device": device_ns, "group": group_ns, "trigger": trigger_ns,
           "pushover": pushover}
    indigo_stub.devices.clear()
    indigo_stub.devices.update(saved)


def _urgent(pushover):
    return [c.kwargs["props"] for c in pushover.executeAction.call_args_list
            if c.kwargs["props"]["msgPriority"] == "1"]


def _wet(sensor, wet=True):
    if "waterLeak" in sensor.states:
        sensor.states["waterLeak"] = wet
    sensor.states["onOffState"] = wet
    sensor._on = wet


# ── upgrade from 1.10: the installed settings, exactly ──────────────────────

def test_a_1_10_install_still_alerts_unchanged(house):
    """The live prefs on 10-12-2026 were leakSensorId "7700123" (a string),
    reAlertMinutes "0" and the old subject: no new key at all. That sensor must
    still be watched, and a leak must still reach Pushover at high priority
    and email, with nothing switched or run."""
    p = make_plugin(prefs={"leakSensorId": str(B), "alertSubject": "[URGENT ALERT] Water Leak Detected",
                           "reAlertMinutes": "0", "showDebugInfo": False})
    assert list(p.watches) == [B]
    _wet(house["s"][B])
    p._check_leak_sensor()
    urgent = _urgent(house["pushover"])
    assert len(urgent) == 1 and "Bathroom Boiler" in urgent[0]["msgBody"]
    assert urgent[0]["msgSound"] == "vibrate"
    email = indigo_stub.server.sendEmailTo.call_args.kwargs
    assert email["subject"] == "[URGENT ALERT] Water leak at Bathroom Boiler"
    assert "Bathroom Boiler" in email["body"]
    house["device"].turnOff.assert_not_called()
    house["device"].turnOn.assert_not_called()
    house["group"].execute.assert_not_called()
    house["trigger"].execute.assert_not_called()
    p.logger.error.assert_called()   # only the "LEAK CONFIRMED" line, which is an error-level log
    assert all("could not" not in str(c.args[0]).lower() for c in p.logger.error.call_args_list)


# ── many sensors ────────────────────────────────────────────────────────────

def test_pick_list_and_old_box_are_all_watched(house):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": str(C)})
    assert list(p.watches) == [A, B, C]


@pytest.mark.parametrize("value,expected", [
    (["1", "2", "2", "", "x", "-4"], [1, 2]),
    ("1, 2;3", [1, 2, 3]),
    ("", []),
    (None, []),
    (("7",), [7]),
])
def test_parse_ids(value, expected):
    assert wlm._parse_ids(value) == expected


def test_each_sensor_alerts_by_its_own_name_and_latch(house):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})
    _wet(house["s"][B])
    p._check_leak_sensor()
    p._check_leak_sensor()
    urgent = _urgent(house["pushover"])
    assert len(urgent) == 1 and "Bathroom Boiler" in urgent[0]["msgTitle"]
    _wet(house["s"][A])
    p._check_leak_sensor()
    urgent = _urgent(house["pushover"])
    assert len(urgent) == 2 and "Kitchen Under Sink" in urgent[1]["msgTitle"]
    assert p.watches[A].alert_sent and p.watches[B].alert_sent


def test_one_sensor_failing_does_not_stop_the_others(house):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})

    class Broken:
        name = "Broken"
        errorState = None
        enabled = True

        @property
        def states(self):
            raise RuntimeError("boom")
    indigo_stub.devices[A] = Broken()
    _wet(house["s"][B])
    p._check_leak_sensor()
    assert len(_urgent(house["pushover"])) == 1


def test_one_sensor_not_answering_does_not_hide_another_leak(house):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})
    house["s"][A].errorState = "no ack"
    _wet(house["s"][B])
    p._check_leak_sensor()
    assert len(_urgent(house["pushover"])) == 1


def test_the_retest_does_not_hold_up_other_sensors(house, monkeypatch):
    """1.11.0: the 5 s retest is a time to come back, not a sleep."""
    clock = {"t": 1000.0}
    monkeypatch.setattr(wlm._time, "monotonic", lambda: clock["t"])
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})
    p.sleep = MagicMock(side_effect=AssertionError("the tick must not sleep"))
    _wet(house["s"][A])
    p._check_leak_sensor()
    assert _urgent(house["pushover"]) == []
    assert p.watches[A].confirm_at == 1005.0
    house["s"][B].errorState = "no ack"            # B is still checked in the same tick
    p._check_leak_sensor()
    assert p.watches[B].offline_since is not None
    clock["t"] += 5
    p._check_leak_sensor()
    assert len(_urgent(house["pushover"])) == 1


def test_a_dry_reading_at_the_retest_is_a_false_alarm(house, monkeypatch):
    clock = {"t": 1000.0}
    monkeypatch.setattr(wlm._time, "monotonic", lambda: clock["t"])
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _wet(house["s"][A])
    p._check_leak_sensor()
    clock["t"] += 5
    house["s"][A]._on = False      # the retest reads dry ...
    p._quick_confirm_leak = lambda _w: False
    p._check_leak_sensor()
    assert _urgent(house["pushover"]) == []
    assert not p.watches[A].confirmed


# ── the response on a confirmed leak ────────────────────────────────────────

def test_the_valve_is_shut_and_the_group_run_once_per_leak(house):
    p = make_plugin(realert_minutes=5, prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE),
                                              "responseActionGroupId": str(GROUP)})
    _wet(house["s"][A])
    p._check_leak_sensor()
    house["device"].turnOff.assert_called_once_with(VALVE)
    house["group"].execute.assert_called_once_with(GROUP)
    p.watches[A].realert_at = 0.0
    p._check_leak_sensor()                      # a re-alert, not a new leak
    assert len(_urgent(house["pushover"])) == 2
    assert house["device"].turnOff.call_count == 1
    assert house["group"].execute.call_count == 1
    body = _urgent(house["pushover"])[0]["msgBody"]
    assert "Mains Valve has been told to turn off." in body
    assert "Leak Lights has been run." in body


def test_the_response_does_not_wait_for_a_delivered_alert(house):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    indigo_stub.server.sendEmailTo.side_effect = RuntimeError("SMTP down")
    house["pushover"].executeAction.side_effect = RuntimeError("Pushover down")
    _wet(house["s"][A])
    p._check_leak_sensor()
    p._check_leak_sensor()                      # a delivery retry
    house["device"].turnOff.assert_called_once_with(VALVE)
    assert p.watches[A].alert_sent is False


def test_a_valve_that_closes_when_on_is_turned_on(house):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE),
                           "shutoffCommand": "on"})
    _wet(house["s"][A])
    p._check_leak_sensor()
    house["device"].turnOn.assert_called_once_with(VALVE)
    house["device"].turnOff.assert_not_called()


def test_no_response_on_a_false_alarm_and_nothing_reopened_when_dry(house):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    _wet(house["s"][A])
    p._quick_confirm_leak = lambda _w: False
    p._check_leak_sensor()
    house["device"].turnOff.assert_not_called()
    del p._quick_confirm_leak
    p._check_leak_sensor()
    _wet(house["s"][A], False)
    p._check_leak_sensor()
    assert house["device"].turnOff.call_count == 1
    house["device"].turnOn.assert_not_called()


def test_a_failed_shutoff_is_said_in_the_alert(house):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": "999"})   # no such device
    _wet(house["s"][A])
    p._check_leak_sensor()
    assert "could not, so check it now." in _urgent(house["pushover"])[0]["msgBody"]


def test_setting_a_shutoff_device_asks_for_a_report_once(house):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.closedPrefsConfigUi({"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)}, False)
    p.closedPrefsConfigUi({"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)}, False)
    said = [c for c in p.logger.info.call_args_list if "not yet been proven" in str(c.args[0])]
    assert len(said) == 1


@pytest.mark.parametrize("junk", ["", "x", None, "-3", "1.5"])
def test_junk_settings_never_raise(house, junk):
    p = make_plugin(prefs={"leakSensorId": junk, "leakSensorIds": junk, "shutoffDeviceId": junk,
                           "responseActionGroupId": junk, "reAlertMinutes": junk,
                           "shutoffCommand": junk})
    assert p.shutoff_device_id == 0 and p.response_action_group_id == 0
    assert p.realert_minutes == 0 and p.shutoff_command == "off"
    p._check_leak_sensor()


# ── trigger events ──────────────────────────────────────────────────────────

def _fired(house):
    return [c.args[0].pluginTypeId for c in house["trigger"].execute.call_args_list]


def test_leak_confirmed_and_cleared_fire_for_any_or_their_sensor(house):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})
    p.triggerStartProcessing(FakeTrigger(1, "leakConfirmed"))
    p.triggerStartProcessing(FakeTrigger(2, "leakConfirmed", sensor_id=B))
    p.triggerStartProcessing(FakeTrigger(3, "leakCleared", sensor_id=A))
    _wet(house["s"][A])
    p._check_leak_sensor()
    p._check_leak_sensor()
    assert [c.args[0].id for c in house["trigger"].execute.call_args_list] == [1]
    _wet(house["s"][A], False)
    p._check_leak_sensor()
    assert [c.args[0].id for c in house["trigger"].execute.call_args_list] == [1, 3]
    p.triggerStopProcessing(FakeTrigger(1, "leakConfirmed"))
    _wet(house["s"][B])
    p._check_leak_sensor()
    assert [c.args[0].id for c in house["trigger"].execute.call_args_list] == [1, 3, 2]


def test_no_cleared_event_after_a_false_alarm(house):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(3, "leakCleared"))
    _wet(house["s"][A])
    p._quick_confirm_leak = lambda _w: False
    p._check_leak_sensor()
    _wet(house["s"][A], False)
    p._check_leak_sensor()
    house["trigger"].execute.assert_not_called()


def test_not_answering_events_follow_the_notices(house):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(4, "sensorNotAnswering"))
    p.triggerStartProcessing(FakeTrigger(5, "sensorAnswering"))
    house["s"][A].errorState = "no ack"
    for _ in range(3):
        p._check_leak_sensor()
    house["s"][A].errorState = None
    for _ in range(3):
        p._check_leak_sensor()
    assert _fired(house) == ["sensorNotAnswering", "sensorAnswering"]


def test_events_xml_names_the_events_the_code_fires():
    root = ET.parse(os.path.join(SERVER_DIR, "Events.xml")).getroot()
    ids = {e.get("id") for e in root.iter("Event") if e.find("Name") is not None}
    assert ids == set(wlm.EVENT_IDS)


# ── the Water Leak Status device ────────────────────────────────────────────

def _status(p, dev):
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    return dev


def test_a_status_device_made_without_the_dialog_gets_its_props(house):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = _status(p, FakeStatusDevice(9001, props={}))
    assert dev.replaced and dev.replaced[0]["SupportsOnState"] is True
    assert dev.replaced[0]["SupportsSensorValue"] is False
    assert 9001 not in p.status_devices          # Indigo restarts it with the new props


def test_a_sensor_named_by_a_status_device_is_watched(house):
    p = make_plugin(prefs={"leakSensorId": ""})
    _status(p, FakeStatusDevice(9002, sensor_id=C))
    assert list(p.watches) == [C]
    _wet(house["s"][C])
    p._check_leak_sensor()
    assert len(_urgent(house["pushover"])) == 1
    p.deviceStopComm(indigo_stub.devices[9002])
    assert p.watches == {}


def test_status_device_states_through_a_leak(house):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})
    every = _status(p, FakeStatusDevice(9003, sensor_id=0))
    only_a = _status(p, FakeStatusDevice(9004, sensor_id=A))
    p._check_leak_sensor()
    assert every.states["status"] == "dry" and every.states["onOffState"] is False
    assert every.states["sensorsWatched"] == 2 and only_a.states["sensorsWatched"] == 1
    writes = len(every.writes)
    p._check_leak_sensor()
    assert len(every.writes) == writes, "nothing changed, so nothing is written"
    _wet(house["s"][B])
    p._check_leak_sensor()
    assert every.states["onOffState"] is True and every.states["status"] == "leak"
    assert every.states["leakCount"] == 1
    assert every.states["leakingSensors"] == "Bathroom Boiler"
    assert every.states["lastLeakSensor"] == "Bathroom Boiler"
    assert every.states["leakingSince"]
    assert only_a.states["status"] == "dry" and "lastLeakSensor" not in only_a.states
    _wet(house["s"][A])
    p._check_leak_sensor()
    assert every.states["leakingSensors"] == "Kitchen Under Sink and Bathroom Boiler"
    _wet(house["s"][A], False)
    _wet(house["s"][B], False)
    p._check_leak_sensor()
    assert every.states["status"] == "dry" and every.states["leakingSensors"] == ""
    assert every.states["lastClearedTime"]
    assert every.states["lastLeakSensor"] in ("Kitchen Under Sink", "Bathroom Boiler")


def test_status_device_shows_a_sensor_not_answering(house):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = _status(p, FakeStatusDevice(9005))
    house["s"][A].errorState = "no ack"
    p._check_leak_sensor()
    assert dev.states["status"] == "not answering"
    assert dev.states["notAnsweringSensors"] == "Kitchen Under Sink"
    assert dev.states["sensorsNotAnswering"] == 1


def test_devices_xml_declares_every_state_the_code_writes():
    root = ET.parse(os.path.join(SERVER_DIR, "Devices.xml")).getroot()
    device = [d for d in root.iter("Device") if d.get("id") == wlm.STATUS_DEVICE_TYPE][0]
    assert device.get("type") == "sensor"
    declared = {s.get("id") for s in device.iter("State")}
    written = {"status", "leakCount", "leakingSensors", "leakingSince", "sensorsWatched",
               "sensorsNotAnswering", "notAnsweringSensors", "lastLeakSensor",
               "lastLeakTime", "lastClearedTime"}
    assert written <= declared
    assert "onOffState" not in declared and "sensorValue" not in declared   # native, never declared
    hidden = {f.get("id"): f.get("defaultValue") for f in device.iter("Field") if f.get("hidden")}
    assert hidden == {"SupportsOnState": "true", "SupportsSensorValue": "false",
                      "SupportsStatusRequest": "false"}


# ── dialog lists ────────────────────────────────────────────────────────────

def test_sensor_list_offers_leak_sensors_but_never_our_own_devices(house):
    p = make_plugin()
    indigo_stub.devices[4440001] = SensorDevice(name="Hall Z-Wave Water", states={"onOffState": False})
    indigo_stub.devices[4440001].id = 4440001
    indigo_stub.devices[4440001].pluginId = "zwave"
    own = FakeStatusDevice(9006)
    own.states = {"waterLeak": False}
    indigo_stub.devices[9006] = own
    ids = [v for v, _ in p.leakSensorChoices()]
    assert str(4440001) in ids and str(B) in ids and str(C) in ids
    assert str(9006) not in ids and str(VALVE) not in ids
    assert p.sensorFilterChoices(filter="all")[0] == ("0", "Every watched sensor")
    assert p.sensorFilterChoices(filter="any")[0] == ("0", "Any watched sensor")


def test_shutoff_and_group_lists_start_with_nothing(house):
    p = make_plugin()
    assert p.shutoffDeviceChoices()[0] == ("0", "Nothing")
    assert (str(VALVE), "Mains Valve") in p.shutoffDeviceChoices()
    assert p.actionGroupChoices() == [("0", "None"), (str(GROUP), "Leak Lights")]


# ── plain English ───────────────────────────────────────────────────────────

def test_alert_text_is_plain(house):
    p = make_plugin(realert_minutes=1, prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    _wet(house["s"][A])
    p._check_leak_sensor()
    p.watches[A].realert_at = 0.0
    p._check_leak_sensor()
    p.sendTestAlert()
    texts = [c.kwargs["props"]["msgBody"] for c in house["pushover"].executeAction.call_args_list]
    texts += [c.kwargs["body"] for c in indigo_stub.server.sendEmailTo.call_args_list]
    assert len(texts) == 6
    for text in texts:
        text.encode("ascii")
        assert "|" not in text and "=" not in text
        assert text.endswith(".")
        assert "Status:" not in text and "LEAK DETECTED" not in text


@pytest.mark.parametrize("hour,minute,said", [
    (0, 5, "12:05am"), (9, 0, "9am"), (12, 0, "12pm"), (15, 42, "3:42pm"), (23, 59, "11:59pm"),
])
def test_say_clock(hour, minute, said):
    from datetime import datetime
    assert wlm._say_clock(datetime(2026, 12, 10, hour, minute)) == said


def test_join_names():
    assert wlm._join_names([]) == ""
    assert wlm._join_names(["a"]) == "a"
    assert wlm._join_names(["a", "b"]) == "a and b"
    assert wlm._join_names(["a", "b", "c"]) == "a, b and c"


# ── audit fixes: a leak that survives the sensor dropping out ───────────────

def _offline_then_back_wet(house, p):
    _wet(house["s"][A])
    p._check_leak_sensor()
    house["s"][A].errorState = "no ack"
    p._check_leak_sensor()
    return house["s"][A]


def test_offline_then_back_still_wet_is_not_a_new_response(house):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE),
                           "responseActionGroupId": str(GROUP)})
    p.triggerStartProcessing(FakeTrigger(6, "leakConfirmed"))
    sensor = _offline_then_back_wet(house, p)
    sensor.errorState = None
    for _ in range(3):
        p._check_leak_sensor()
    assert house["device"].turnOff.call_count == 1
    assert house["group"].execute.call_count == 1
    assert len(_urgent(house["pushover"])) == 2   # the original plus one on return
    assert _fired(house).count("leakConfirmed") == 1


def test_a_leak_is_cleared_only_by_a_dry_reading(house):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(7, "leakCleared"))
    dev = _status(p, FakeStatusDevice(9010))
    sensor = _offline_then_back_wet(house, p)
    assert dev.states["onOffState"] is True and dev.states["status"] == "leak"
    assert "leakCleared" not in _fired(house)
    sensor.errorState = None
    _wet(sensor, False)
    p._check_leak_sensor()
    assert dev.states["onOffState"] is False
    assert _fired(house).count("leakCleared") == 1


def test_a_new_leak_after_dry_is_responded_to_again(house):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    sensor = _offline_then_back_wet(house, p)
    sensor.errorState = None
    _wet(sensor, False)
    p._check_leak_sensor()
    _wet(sensor)
    p._check_leak_sensor()
    assert house["device"].turnOff.call_count == 2


def test_device_settings_compare_tolerant_of_text_bools():
    same = wlm._same_setting
    assert same("true", True) and same("False", False) and same(True, True)
    assert not same("false", True) and not same(None, True) and not same("", False)
    assert same("x", "x") and not same("x", "y")


def test_a_host_returning_text_bools_does_not_rewrite_the_props(house):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9011)
    dev.pluginProps = {"sensorId": "0", "SupportsOnState": "true",
                       "SupportsSensorValue": "false", "SupportsStatusRequest": "false"}
    dev.replacePluginPropsOnServer = MagicMock()
    p.deviceStartComm(dev)
    dev.replacePluginPropsOnServer.assert_not_called()

#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    test_batch_w.py
# Description: Regression tests for the 17-12-2026 deep review of Water Leak
#              Monitor 1.11.0 (batch W). Each test names the finding it guards
#              (W0 to W33, the order of batch-W.json). No hardware: sensors,
#              valves, groups and triggers are stand-ins; the saved-leak file
#              goes in a scratch folder under TMPDIR.
# Author:      CliveS & Claude Opus 5.5
# Date:        17-12-2026
# Version:     1.0

import json
import os
import tempfile
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from _harness import FakeSensor, indigo_stub, reset_server, wlm
from test_plugin import PLUGIN_ID, make_plugin
from test_rebuild_1_11 import FakeGroup, FakeStatusDevice, FakeTrigger, RelayDevice

A, B = 1170001, 1170002
VALVE, GROUP = 2270001, 3370001


class Valve(RelayDevice):
    def __init__(self, dev_id, name, on=True):
        super().__init__(dev_id, name)
        self.onState = on
        self.enabled = True
        self.errorState = None


@pytest.fixture
def h(monkeypatch):
    """Two dry sensors, a valve (open, so on), a group, Pushover on, a clock."""
    yield from house_setup(monkeypatch)


def house_setup(monkeypatch):
    """The body of the h fixture, shared with test_audit_1_12_1.py."""
    reset_server()
    clock = {"t": 1000.0}
    monkeypatch.setattr(wlm._time, "monotonic", lambda: clock["t"])
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 0)
    monkeypatch.setattr(wlm, "ALERT_RETRY_BACKOFF", 0)
    sensors = {
        A: FakeSensor(name="Kitchen Under Sink", states={"waterLeak": False, "onOffState": False}),
        B: FakeSensor(name="Bathroom Boiler", states={"waterLeak": False, "onOffState": False}),
    }
    for dev_id, sensor in sensors.items():
        sensor.id = dev_id
        sensor.pluginId = "other"
    saved = dict(indigo_stub.devices)
    indigo_stub.devices.clear()
    indigo_stub.devices.update(sensors)
    valve = Valve(VALVE, "Mains Valve")
    indigo_stub.devices[VALVE] = valve
    device_ns, group_ns, trigger_ns = MagicMock(), MagicMock(), MagicMock()
    monkeypatch.setattr(indigo_stub, "device", device_ns, raising=False)
    monkeypatch.setattr(indigo_stub, "actionGroup", group_ns, raising=False)
    monkeypatch.setattr(indigo_stub, "actionGroups", {GROUP: FakeGroup(GROUP, "Leak Lights")},
                        raising=False)
    monkeypatch.setattr(indigo_stub, "trigger", trigger_ns, raising=False)
    pushover = MagicMock()
    pushover.isEnabled.return_value = True
    indigo_stub.server.getPlugin.return_value = pushover
    yield {"s": sensors, "valve": valve, "device": device_ns, "group": group_ns,
           "trigger": trigger_ns, "pushover": pushover, "clock": clock}
    indigo_stub.devices.clear()
    indigo_stub.devices.update(saved)


def _props(h):
    return [c.kwargs["props"] for c in h["pushover"].executeAction.call_args_list]


def _urgent(h):
    return [p for p in _props(h) if p["msgPriority"] in ("1", "2")]


def _titles(h):
    return [p["msgTitle"] for p in _props(h)]


def _fired(h):
    return [c.args[0].pluginTypeId for c in h["trigger"].execute.call_args_list]


def _wet(sensor, wet=True):
    sensor.states["waterLeak"] = wet
    sensor.states["onOffState"] = wet
    sensor._on = wet


def _tick(p, h, seconds=2.0, times=1):
    for _ in range(times):
        h["clock"]["t"] += seconds
        p._check_leak_sensor()


def _channels(h, ok):
    """Both channels refuse, or both work again (forgetting the refused calls)."""
    if ok:
        indigo_stub.server.sendEmailTo.reset_mock()
        h["pushover"].executeAction.reset_mock()
    indigo_stub.server.sendEmailTo.side_effect = None if ok else RuntimeError("SMTP down")
    h["pushover"].executeAction.side_effect = None if ok else RuntimeError("Pushover down")


def _plain(text):
    text.encode("ascii")
    assert "|" not in text and "=" not in text, text
    assert text.rstrip().endswith("."), text
    assert len(text) <= 1024


# -- W0 (high): an undelivered confirmed leak keeps trying while its sensor is lost

@pytest.mark.parametrize("lose", ["error", "disabled"])
def test_w0_undelivered_leak_is_sent_while_the_sensor_is_lost(h, lose):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _channels(h, False)
    _wet(h["s"][A])
    _tick(p, h)
    assert p.watches[A].confirmed and not p.watches[A].alert_sent
    if lose == "error":
        h["s"][A].errorState = "timeout"
    else:
        h["s"][A].enabled = False
    _tick(p, h)
    _channels(h, True)
    _tick(p, h, times=3)
    leak = [x for x in _urgent(h) if x["msgTitle"] == "Water leak at Kitchen Under Sink"]
    assert len(leak) == 1
    assert "was confirmed at" in leak[0]["msgBody"]
    assert "has since stopped answering" in leak[0]["msgBody"]
    assert p.watches[A].alert_sent


def test_w0_re_alerts_carry_on_while_the_sensor_is_lost(h):
    p = make_plugin(realert_minutes=5, prefs={"leakSensorId": str(A)})
    _wet(h["s"][A])
    _tick(p, h)
    h["s"][A].errorState = "no ack"
    _tick(p, h)
    before = len(_urgent(h))
    _tick(p, h, seconds=wlm.URGENT_FLOOR)
    assert len(_urgent(h)) == before + 1
    assert "stopped answering" in _urgent(h)[-1]["msgBody"]


# -- W1 / W28: the once-per-leak latch survives a plugin restart

def test_w1_a_restart_does_not_respond_or_alert_again(h):
    folder = tempfile.mkdtemp(prefix="wlm-restart-")
    prefs = {"leakSensorId": str(A), "shutoffDeviceId": str(VALVE),
             "responseActionGroupId": str(GROUP)}
    p = make_plugin(prefs=prefs, install_dir=folder)
    p.triggerStartProcessing(FakeTrigger(1, "leakConfirmed"))
    _wet(h["s"][A])
    _tick(p, h)
    assert len(_urgent(h)) == 1
    path = os.path.join(folder, "Preferences", "Plugins", PLUGIN_ID, wlm.LEAK_FILE_NAME)
    saved = json.load(open(path, encoding="utf-8"))
    assert saved["leaks"][str(A)]["alert_sent"] is True
    q = make_plugin(prefs=prefs, install_dir=folder)       # the restart
    q.triggerStartProcessing(FakeTrigger(1, "leakConfirmed"))
    _tick(q, h, times=5)
    assert q.watches[A].confirmed and q.watches[A].responded
    assert h["device"].turnOff.call_count == 1
    assert h["group"].execute.call_count == 1
    assert len(_urgent(h)) == 1
    assert _fired(h).count("leakConfirmed") == 1


def test_w1_an_undelivered_alert_is_still_sent_after_a_restart(h):
    folder = tempfile.mkdtemp(prefix="wlm-restart-")
    _channels(h, False)
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    _channels(h, True)
    q = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _tick(q, h)
    assert [x["msgTitle"] for x in _urgent(h)] == ["Water leak at Kitchen Under Sink"]


def test_w1_a_dry_sensor_after_a_restart_clears_the_record(h, monkeypatch):
    monkeypatch.setattr(wlm, "DRY_HOLD_SECONDS", 0)
    folder = tempfile.mkdtemp(prefix="wlm-restart-")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    _wet(h["s"][A], False)
    q = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _tick(q, h)
    assert not q.watches[A].confirmed
    r = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert not r.watches[A].confirmed


@pytest.mark.parametrize("content", ["{not json", '{"version": 99, "leaks": {}}', '[1, 2]'])
def test_w1_a_damaged_or_old_file_starts_empty_with_one_warning(h, content):
    folder = tempfile.mkdtemp(prefix="wlm-bad-")
    path = os.path.join(folder, "Preferences", "Plugins", PLUGIN_ID, wlm.LEAK_FILE_NAME)
    os.makedirs(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert not p.watches[A].confirmed
    said = [c for c in p.logger.warning.call_args_list if "could not be read" in str(c.args[0])]
    assert len(said) == 1


def test_w1_the_file_is_utf8(h):
    folder = tempfile.mkdtemp(prefix="wlm-utf8-")
    h["s"][A].name = "Cuisine évier"
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    q = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    assert q.watches[A].confirmed and q.watches[A].name == "Cuisine évier"


def test_w1_the_live_1_10_prefs_load_unchanged(h):
    """This house: leakSensorId "5913615" alone, nothing else set."""
    p = make_plugin(prefs={"leakSensorId": "5913615", "alertSubject": wlm.DEFAULT_EMAIL_SUBJECT,
                           "reAlertMinutes": "0"})
    assert list(p.watches) == [5913615]
    assert p.shutoff_device_id == 0 and p.response_action_group_id == 0
    assert p.leak_priority == "1" and p.pushover_user2 == "" and p.tell_when_dry is False
    assert p.quiet_days == 0 and p.low_battery == 0
    p.logger.warning.assert_not_called()


# -- W5: a status device restart mid-leak does not respond again

def test_w5_status_device_stop_and_start_mid_leak(h):
    p = make_plugin(prefs={"leakSensorId": "", "shutoffDeviceId": str(VALVE),
                           "responseActionGroupId": str(GROUP)})
    p.triggerStartProcessing(FakeTrigger(1, "leakConfirmed"))
    dev = FakeStatusDevice(9101, sensor_id=A)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _wet(h["s"][A])
    _tick(p, h)
    p.deviceStopComm(dev)
    p.deviceStartComm(dev)
    _tick(p, h, times=3)
    assert h["device"].turnOff.call_count == 1
    assert h["group"].execute.call_count == 1
    assert _fired(h).count("leakConfirmed") == 1
    assert len(_urgent(h)) == 1


# -- W6: a status device stopping says the sensor is no longer watched

def test_w6_stopping_the_only_source_warns(h):
    p = make_plugin(prefs={"leakSensorId": ""})
    dev = FakeStatusDevice(9102, sensor_id=B)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    p.deviceStopComm(dev)
    said = [str(c.args[0]) for c in p.logger.warning.call_args_list]
    assert any("no longer watched" in s and "Bathroom Boiler" in s for s in said)


def test_w6_no_warning_while_the_plugin_stops(h):
    p = make_plugin(prefs={"leakSensorId": ""})
    dev = FakeStatusDevice(9103, sensor_id=B)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    p.shutdown()
    p.deviceStopComm(dev)
    assert not any("no longer watched" in str(c.args[0]) for c in p.logger.warning.call_args_list)


# -- W2 / W9: the shut-off is "told", read back once, never resent

def test_w2_told_not_turned_and_a_mismatch_sends_one_follow_up(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    _wet(h["s"][A])
    _tick(p, h)
    body = _urgent(h)[0]["msgBody"]
    assert "Mains Valve has been told to turn off." in body
    assert "has been turned off" not in body
    _tick(p, h, seconds=2, times=3)                    # not yet ten seconds
    assert len(_urgent(h)) == 1
    _tick(p, h, seconds=10, times=3)                   # valve still reads on
    follow = [x for x in _urgent(h) if x["msgTitle"] == "Check Mains Valve now"]
    assert len(follow) == 1
    assert "still shows it on" in follow[0]["msgBody"]
    assert h["device"].turnOff.call_count == 1
    h["device"].turnOn.assert_not_called()


def test_w2_a_valve_that_closed_sends_no_follow_up(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    h["device"].turnOff.side_effect = lambda _id: setattr(h["valve"], "onState", False)
    _wet(h["s"][A])
    _tick(p, h)
    _tick(p, h, seconds=11, times=2)
    assert "Check Mains Valve now" not in _titles(h)
    h["device"].turnOn.assert_not_called()


def test_w9_a_disabled_valve_is_not_sent_the_command(h):
    h["valve"].enabled = False
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    _wet(h["s"][A])
    _tick(p, h)
    h["device"].turnOff.assert_not_called()
    assert "is disabled in Indigo, so it could not be told to turn off" in _urgent(h)[0]["msgBody"]


def test_w9_a_valve_in_error_is_sent_once_and_the_alert_says_so(h):
    h["valve"].errorState = "no ack"
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    _wet(h["s"][A])
    _tick(p, h)
    assert h["device"].turnOff.call_count == 1
    assert "not answering, so it may not have heard" in _urgent(h)[0]["msgBody"]


# -- W3: wet then lost before the retest is a possible leak, outside the notice gap

def test_w3_wet_then_lost_sends_a_possible_leak_alert(h, monkeypatch):
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.watches[A].offline_notice_next = h["clock"]["t"] + 1800   # inside the notice gap
    _wet(h["s"][A])
    _tick(p, h)
    h["s"][A].errorState = "no ack"
    _tick(p, h, times=4)
    possible = [x for x in _urgent(h) if x["msgTitle"] == "Possible water leak at Kitchen Under Sink"]
    assert len(possible) == 1
    assert "read wet at" in possible[0]["msgBody"]
    assert not p.watches[A].confirmed


# -- W4: no flood of urgent alerts from a flapping sensor

def test_w4_wet_dry_flapping_is_one_leak(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    p.triggerStartProcessing(FakeTrigger(1, "leakConfirmed"))
    for _ in range(10):
        _wet(h["s"][A])
        _tick(p, h)
        _wet(h["s"][A], False)
        _tick(p, h)
    assert h["device"].turnOff.call_count == 1
    assert len([x for x in _urgent(h) if x["msgTitle"].startswith("Water leak")]) == 1
    assert _fired(h).count("leakConfirmed") == 1


def test_w4_a_new_leak_after_a_dry_spell_still_alerts(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    _wet(h["s"][A])
    _tick(p, h)
    _wet(h["s"][A], False)
    _tick(p, h)
    _tick(p, h, seconds=wlm.DRY_HOLD_SECONDS)
    assert not p.watches[A].confirmed
    _wet(h["s"][A])
    _tick(p, h)
    assert h["device"].turnOff.call_count == 2
    assert len([x for x in _urgent(h) if x["msgTitle"].startswith("Water leak")]) == 2


def test_w4_error_flapping_on_a_latched_leak_is_floored(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _wet(h["s"][A])
    _tick(p, h)
    for _ in range(10):
        h["s"][A].errorState = "no ack"
        _tick(p, h)
        h["s"][A].errorState = None
        _tick(p, h)
    assert len(_urgent(h)) == 1
    _tick(p, h, seconds=wlm.URGENT_FLOOR)
    h["s"][A].errorState = "no ack"
    _tick(p, h)
    h["s"][A].errorState = None
    _tick(p, h)
    assert len(_urgent(h)) == 2


# -- W7 / W13: a trigger on a sensor not watched

def test_w7_event_lists_offer_watched_sensors_only(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    assert [v for v, _ in p.sensorFilterChoices(filter="any")] == ["0", str(A)]
    assert str(B) in [v for v, _ in p.sensorFilterChoices(filter="all")]


def test_w13_a_trigger_on_an_unwatched_sensor_warns_once(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(5, "leakConfirmed", sensor_id=B))
    p.triggerStartProcessing(FakeTrigger(6, "leakConfirmed", sensor_id=A))
    _tick(p, h, seconds=wlm.TRIGGER_CHECK_DELAY, times=3)
    said = [str(c.args[0]) for c in p.logger.warning.call_args_list if "never run" in str(c.args[0])]
    assert len(said) == 1 and "Bathroom Boiler" in said[0]


# -- W8 / W10: a device with no reading is not 'dry'

class NoReading:
    def __init__(self, dev_id):
        self.id, self.name, self.pluginId = dev_id, "Hall Thermometer", "other"
        self.states = {"temperature": 19.5}
        self.errorState = None
        self.enabled = True
        self.onState = None


def test_w8_no_reading_is_not_answering_not_dry(h):
    indigo_stub.devices[4401] = NoReading(4401)
    p = make_plugin(prefs={"leakSensorId": "4401"})
    dev = FakeStatusDevice(9104, sensor_id=4401)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _tick(p, h, times=3)
    assert p.watches[4401].not_answering
    assert dev.states["status"] == "not answering"
    said = [str(c.args[0]) for c in p.logger.warning.call_args_list if "not answering" in str(c.args[0])]
    assert len(said) == 1
    assert "gives no wet or dry reading" in indigo_stub.server.sendEmailTo.call_args.kwargs["body"]


def test_w10_no_reading_devices_are_not_offered(h):
    class SensorDevice(NoReading):
        pass
    indigo_stub.devices[4402] = SensorDevice(4402)
    p = make_plugin()
    assert "4402" not in [v for v, _ in p.leakSensorChoices()]


def test_w8_plugin_info_says_no_leak_state(h, monkeypatch):
    indigo_stub.devices[4403] = NoReading(4403)
    banner = MagicMock()
    monkeypatch.setattr(wlm, "log_startup_banner", banner)
    p = make_plugin(prefs={"leakSensorId": "4403"})
    p.showPluginInfo()
    extras = dict(banner.call_args.kwargs["extras"])
    assert "no leak state found" in extras["Leak sensor 1:"]


# -- W11: a not-answering notice that reached nobody is tried again

def test_w11_undelivered_notice_is_retried_and_the_event_runs_once(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(4, "sensorNotAnswering"))
    _channels(h, False)
    h["s"][A].errorState = "no ack"
    _tick(p, h, times=2)
    assert not p.watches[A].offline_notified
    _channels(h, True)
    _tick(p, h)
    assert p.watches[A].offline_notified
    assert _titles(h).count("Leak sensor not answering") >= 1
    assert _fired(h) == ["sensorNotAnswering"]


# -- W12 / W15: a sensor deleted from Indigo

def test_w12_deleted_sensor_is_said_once_and_its_leak_is_kept(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(4, "sensorNotAnswering"))
    _wet(h["s"][A])
    _tick(p, h)
    del indigo_stub.devices[A]
    _tick(p, h, times=4)
    assert p.watches[A].confirmed
    assert _titles(h).count("Leak sensor not answering") == 1
    assert _fired(h) == ["sensorNotAnswering"]
    body = indigo_stub.server.sendEmailTo.call_args.kwargs["body"]
    assert "can no longer be found in Indigo" in body


# -- W14 / W19: email subject and duration wording

def test_w14_the_email_subject_names_the_sensor(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "alertSubject": "Leak!"})
    _wet(h["s"][A])
    _tick(p, h)
    assert indigo_stub.server.sendEmailTo.call_args.kwargs["subject"] == \
        "Leak!: Water leak at Kitchen Under Sink"
    p.sendTestAlert()
    assert indigo_stub.server.sendEmailTo.call_args.kwargs["subject"] == "Water leak test"


@pytest.mark.parametrize("minutes,said", [(90, "about an hour and a half"),
                                          (104, "about an hour and a half"),
                                          (150, "about 3 hours"), (105, "about 2 hours")])
def test_w14_hours_said_sensibly(minutes, said):
    assert wlm._describe_duration(minutes * 60) == said


def test_w14_long_titles_and_bodies_are_cut(h):
    p = make_plugin()
    title, body = p._compose_alert("x" * 2000, response="y " * 600)
    assert len(title) <= wlm.TITLE_MAX and len(body) <= wlm.BODY_MAX


# -- W16: Request Status on the status device

def test_w16_request_status_rewrites_every_state(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9105)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _tick(p, h)
    writes = len(dev.writes)
    action = MagicMock(sensorAction=indigo_stub.kSensorAction.RequestStatus)
    p.actionControlSensor(action, dev)
    _tick(p, h)
    assert len(dev.writes) == writes + 1
    p.actionControlSensor(MagicMock(sensorAction=indigo_stub.kSensorAction.TurnOn), dev)
    assert any("cannot be turned on or off" in str(c.args[0]) for c in p.logger.info.call_args_list)


# -- W17: a failing status write is rate-limited and one bad state holds back nothing

def test_w17_failing_write_is_rate_limited_and_split(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9106)

    def update(items):
        if len(items) > 1 or items[0]["key"] == "leakCount":
            raise RuntimeError("invalid key")
        dev.states[items[0]["key"]] = items[0]["value"]
    dev.updateStatesOnServer = update
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _tick(p, h, times=5)
    assert dev.states["status"] == "dry"
    errors = [c for c in p.logger.error.call_args_list if "Could not update" in str(c.args[0])]
    assert len(errors) == 1


# -- W18: the guide no longer says a leak starts afresh after an outage

def test_w18_guide_describes_the_kept_leak():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "docs", "how-it-works.md")
    text = open(path, encoding="utf-8").read()
    assert "starts afresh" not in text
    assert "stays on record" in text


# -- W20: settings checked when saved

@pytest.mark.parametrize("values,field", [
    ({"leakSensorId": "boiler"}, "leakSensorId"),
    ({"leakSensorId": "999999999"}, "leakSensorId"),
    ({"reAlertMinutes": "-5"}, "reAlertMinutes"),
    ({"reAlertMinutes": "often"}, "reAlertMinutes"),
    ({"alertEmail": "me.example.com"}, "alertEmail"),
    ({"lowBatteryPercent": "120"}, "lowBatteryPercent"),
])
def test_w20_bad_settings_are_refused(h, values, field):
    p = make_plugin()
    result = p.validatePrefsConfigUi(dict(values))
    assert result[0] is False and field in result[2]


def test_w20_good_settings_pass(h):
    p = make_plugin()
    result = p.validatePrefsConfigUi({"leakSensorId": str(A), "reAlertMinutes": "0",
                                      "alertEmail": "a@example.com", "quietDays": ""})
    assert result[0] is True


def test_w20_bad_box_is_warned_even_with_other_sensors(h):
    p = make_plugin(prefs={"leakSensorIds": [str(A)], "leakSensorId": "boiler"})
    assert any("is not a number" in str(c.args[0]) for c in p.logger.warning.call_args_list)


# -- W22: an optional all-clear

def test_w22_all_clear_when_asked(h, monkeypatch):
    monkeypatch.setattr(wlm, "DRY_HOLD_SECONDS", 0)
    p = make_plugin(prefs={"leakSensorId": str(A), "tellWhenDry": True,
                           "shutoffDeviceId": str(VALVE)})
    _wet(h["s"][A])
    _tick(p, h)
    _wet(h["s"][A], False)
    _tick(p, h)
    dry = [x for x in _props(h) if x["msgTitle"] == "Kitchen Under Sink is dry again"]
    assert len(dry) == 1 and dry[0]["msgPriority"] == "0"
    assert "Nothing has been turned back on" in dry[0]["msgBody"]
    h["device"].turnOn.assert_not_called()


def test_w22_no_all_clear_by_default(h, monkeypatch):
    monkeypatch.setattr(wlm, "DRY_HOLD_SECONDS", 0)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _wet(h["s"][A])
    _tick(p, h)
    _wet(h["s"][A], False)
    _tick(p, h)
    assert not [t for t in _titles(h) if "dry again" in t]


# -- W23: a sensor gone quiet, or a low battery

def test_w23_quiet_and_low_battery_are_said_once(h):
    sensor = h["s"][A]
    sensor.lastSuccessfulComm = datetime.now() - timedelta(days=4)
    sensor.states["battery"] = 8
    p = make_plugin(prefs={"leakSensorId": str(A), "quietDays": "3", "lowBatteryPercent": "15"})
    _tick(p, h, times=4)
    assert _titles(h).count("Kitchen Under Sink has gone quiet") == 1
    assert _titles(h).count("Kitchen Under Sink battery low") == 1


# -- W24 / W29: the status device reads as leak / dry, with an icon

def test_w24_status_ui_text_and_icon(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9107)
    dev.updateStateImageOnServer = MagicMock()
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _tick(p, h)
    first = [i for batch in dev.writes for i in batch if i["key"] == "onOffState"][-1]
    assert first["uiValue"] == "dry"
    _wet(h["s"][A])
    _tick(p, h)
    last = [i for batch in dev.writes for i in batch if i["key"] == "onOffState"][-1]
    assert last["uiValue"] == "leak"
    images = [c.args[0] for c in dev.updateStateImageOnServer.call_args_list]
    assert images == ["SensorOff", "SensorTripped"]
    h["s"][A].errorState = "no ack"
    _wet(h["s"][A], False)
    p.watches[A].reset_leak()
    _tick(p, h)
    assert dev.updateStateImageOnServer.call_args.args[0] == "Error"


# -- W25: emergency priority and a second person

def test_w25_emergency_and_second_user(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "leakPriority": "2",
                           "pushoverUser2": "uSecondKey"})
    _wet(h["s"][A])
    _tick(p, h)
    leak = [x for x in _props(h) if x["msgTitle"] == "Water leak at Kitchen Under Sink"]
    assert [x["msgPriority"] for x in leak] == ["2", "2"]
    assert [x.get("msgUser") for x in leak] == [None, "uSecondKey"]


# -- W26: Simulate a Leak

def test_w26_simulate_sends_test_and_latches_nothing(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    p.triggerStartProcessing(FakeTrigger(1, "leakConfirmed"))
    p.simulateLeak({"sensorId": str(A), "runResponse": False})
    assert _titles(h) == ["TEST: Water leak at Kitchen Under Sink"]
    assert indigo_stub.server.sendEmailTo.call_args.kwargs["subject"].startswith("TEST:")
    h["device"].turnOff.assert_not_called()
    assert not p.watches[A].confirmed and _fired(h) == []


def test_w26_simulate_with_response_switches_and_reads_back(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    p.simulateLeak({"sensorId": str(A), "runResponse": True})
    assert h["device"].turnOff.call_count == 1
    _tick(p, h, seconds=wlm.SHUTOFF_CHECK_DELAY + 1)
    assert "TEST: Check Mains Valve now" in _titles(h)
    h["device"].turnOn.assert_not_called()


# -- W27: Clear a Leak Record, menu and action

def test_w27_clear_record_menu_and_action(h):
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": ""})
    p.triggerStartProcessing(FakeTrigger(3, "leakCleared"))
    _wet(h["s"][A])
    _wet(h["s"][B])
    _tick(p, h)
    h["s"][A].enabled = False
    p.clearLeakRecord({"sensorId": str(A)})
    assert not p.watches[A].confirmed and p.watches[B].confirmed
    _wet(h["s"][B], False)                             # dried, not yet ticked
    p.clearLeakRecordAction(MagicMock(props={"sensorId": "0"}))
    assert not p.watches[B].confirmed
    assert _fired(h) == ["leakCleared", "leakCleared"]
    h["device"].turnOn.assert_not_called()


# -- W30: Send Test Alert dumps the banner and says what happened in words

def test_w30_test_alert_banner_first(h, monkeypatch):
    banner = MagicMock()
    monkeypatch.setattr(wlm, "log_startup_banner", banner)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.sendTestAlert()
    banner.assert_called_once()
    said = [str(c.args[0]) for c in p.logger.info.call_args_list]
    assert any("handed to both Email+ and Pushover" in s for s in said)
    assert not any("=" in s for s in said if "test alert" in s.lower())


# -- W31: a stopped status device says it is not watching, on/off untouched

def test_w31_stop_marks_not_watching(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    dev = FakeStatusDevice(9108)
    dev.updateStateOnServer = MagicMock()
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    p.deviceStopComm(dev)
    dev.updateStateOnServer.assert_called_once_with("status", value="not watching")


# -- W32: Plugin Info says where each sensor comes from

def test_w32_plugin_info_sources(h, monkeypatch):
    banner = MagicMock()
    monkeypatch.setattr(wlm, "log_startup_banner", banner)
    p = make_plugin(prefs={"leakSensorIds": [str(A)], "leakSensorId": ""})
    dev = FakeStatusDevice(9109, sensor_id=B)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    p.showPluginInfo()
    extras = dict(banner.call_args.kwargs["extras"])
    assert "picked in Configure" in extras["Leak sensor 1:"]
    assert "named by status device Leak Status 9109" in extras["Leak sensor 2:"]


# -- W33: "handed to", and a missing Email+ account is said

def test_w33_wording_and_email_account_check(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.sendTestAlert()
    said = [str(c.args[0]) for c in p.logger.info.call_args_list]
    assert any("handed to Email+" in s for s in said)
    assert any("No enabled Email+ mail account" in str(c.args[0])
               for c in p.logger.warning.call_args_list)


# -- every new message is plain

def test_new_messages_are_plain(h, monkeypatch):
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(realert_minutes=1, prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": "",
                                              "shutoffDeviceId": str(VALVE), "tellWhenDry": True})
    _wet(h["s"][B])
    _tick(p, h)
    h["s"][B].errorState = "no ack"                    # possible leak
    _tick(p, h)
    _wet(h["s"][A])
    _tick(p, h, seconds=6, times=2)                    # confirmed, told the valve
    h["s"][A].errorState = "timeout"                   # lost mid-leak
    _tick(p, h, seconds=wlm.URGENT_FLOOR)              # re-alert while lost
    _tick(p, h, seconds=wlm.SHUTOFF_CHECK_DELAY + 1)   # valve read back
    del indigo_stub.devices[B]
    _tick(p, h)
    texts = [x["msgBody"] for x in _props(h)]
    texts += [c.kwargs["body"] for c in indigo_stub.server.sendEmailTo.call_args_list]
    assert len(texts) >= 8
    for text in texts:
        _plain(text)

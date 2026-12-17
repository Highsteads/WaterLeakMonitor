#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    test_audit_1_12_1.py
# Description: Regression tests for the fold-ins from the independent audit of
#              Water Leak Monitor 1.12.0 (shipped as 1.12.1). Each test names the
#              audit item it guards (A1 to A11). Item A1 kills the mutants that
#              survived the 1.12.0 suite. No hardware: sensors, valves, groups
#              and triggers are stand-ins; the saved-leak file goes in a scratch
#              folder under TMPDIR.
# Author:      CliveS & Claude Opus 5.5
# Date:        17-12-2026
# Version:     1.0

import os
import tempfile
import threading
import time
from datetime import datetime, timedelta

import pytest

from _harness import indigo_stub, wlm
from test_batch_w import (A, B, GROUP, VALVE, _channels, _fired, _props, _tick,
                          _titles, _urgent, _wet)
from test_batch_w import house_setup
from test_plugin import PLUGIN_ID, make_plugin
from test_rebuild_1_11 import FakeStatusDevice, FakeTrigger

SERVER_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "WaterLeakMonitor.indigoPlugin", "Contents", "Server Plugin")


@pytest.fixture
def h(monkeypatch):
    """The same house as test_batch_w.py: two dry sensors, a valve, a group,
    Pushover on, a clock."""
    yield from house_setup(monkeypatch)


def _emails():
    return indigo_stub.server.sendEmailTo.call_count


def _leak_path(folder):
    return os.path.join(folder, "Preferences", "Plugins", PLUGIN_ID, wlm.LEAK_FILE_NAME)


# -- A1 (mutants): delivery retry is held to ALERT_RETRY_BACKOFF

def test_a1_delivery_retry_waits_for_the_backoff(h, monkeypatch):
    monkeypatch.setattr(wlm, "ALERT_RETRY_BACKOFF", 60)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _channels(h, False)
    _wet(h["s"][A])
    _tick(p, h)
    tried = _emails()
    assert tried == 1
    _tick(p, h, times=5)                               # ten seconds: no retry yet
    assert _emails() == tried
    _tick(p, h, seconds=60)
    assert _emails() == tried + 1


# -- A1 (mutants): a re-alert reschedules the next one

def test_a1_re_alert_is_rescheduled(h):
    p = make_plugin(realert_minutes=20, prefs={"leakSensorId": str(A)})
    _wet(h["s"][A])
    _tick(p, h)
    assert len(_urgent(h)) == 1
    _tick(p, h, seconds=1200)
    assert len(_urgent(h)) == 2
    _tick(p, h, seconds=600)                           # past the floor, not the setting
    _tick(p, h, times=5)
    assert len(_urgent(h)) == 2
    _tick(p, h, seconds=600)
    assert len(_urgent(h)) == 3


# -- A1 (mutants): wet and dry flapping across the minute stays one leak

def test_a1_wet_dry_flapping_across_the_minute_is_one_leak(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    p.triggerStartProcessing(FakeTrigger(1, "leakConfirmed"))
    _wet(h["s"][A])
    _tick(p, h)
    for _ in range(4):
        _wet(h["s"][A], False)
        _tick(p, h, seconds=40)
        _wet(h["s"][A])
        _tick(p, h, seconds=40)
    assert p.watches[A].confirmed
    assert h["device"].turnOff.call_count == 1
    assert _fired(h).count("leakConfirmed") == 1


# -- A1 (mutants): an undelivered leak is saved, so a restart does not respond again

def test_a1_undelivered_leak_and_restart_does_not_shut_off_twice(h):
    folder = tempfile.mkdtemp(prefix="wlm-a1-")
    prefs = {"leakSensorId": str(A), "shutoffDeviceId": str(VALVE),
             "responseActionGroupId": str(GROUP)}
    _channels(h, False)
    p = make_plugin(prefs=prefs, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    assert p.watches[A].confirmed and not p.watches[A].alert_sent
    q = make_plugin(prefs=prefs, install_dir=folder)   # the restart
    _tick(q, h, times=3)
    assert h["device"].turnOff.call_count == 1
    assert h["group"].execute.call_count == 1


# -- A1 (mutants): delivery carries on during the dry hold

def test_a1_undelivered_alert_is_sent_during_the_dry_hold(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _channels(h, False)
    _wet(h["s"][A])
    _tick(p, h)
    _wet(h["s"][A], False)
    _channels(h, True)
    _tick(p, h)                                        # dry, inside the hold
    assert p.watches[A].confirmed and p.watches[A].alert_sent
    assert "Water leak at Kitchen Under Sink" in [x["msgTitle"] for x in _urgent(h)]


# -- A1 (mutants) + A4: the possible-leak floor, and the held alert still says wet

def _confirm_then_dry(p, h):
    _wet(h["s"][A])
    _tick(p, h)
    _tick(p, h, seconds=6)                             # retest: confirmed, alerted
    assert p.watches[A].confirmed and p.watches[A].alert_sent
    _wet(h["s"][A], False)
    _tick(p, h)
    _tick(p, h, seconds=wlm.DRY_HOLD_SECONDS)          # cleared
    assert not p.watches[A].confirmed


def test_a1_a4_possible_leak_inside_the_floor_is_held_but_says_wet(h, monkeypatch):
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _confirm_then_dry(p, h)
    p.watches[A].offline_notice_next = h["clock"]["t"] + 1800   # inside the notice gap
    _wet(h["s"][A])
    _tick(p, h)                                        # checking
    h["s"][A].errorState = "no ack"
    _tick(p, h, times=3)
    assert not [x for x in _urgent(h) if x["msgTitle"].startswith("Possible water leak")]
    notices = [x for x in _props(h) if x["msgTitle"] == "Leak sensor not answering"]
    assert len(notices) == 1
    assert notices[0]["msgPriority"] == "0"
    assert "It read wet at" in notices[0]["msgBody"]
    assert "just before it stopped answering" in notices[0]["msgBody"]


def test_a4_a_held_possible_leak_notice_that_reached_nobody_is_tried_again(h, monkeypatch):
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _confirm_then_dry(p, h)
    _wet(h["s"][A])
    _tick(p, h)
    _channels(h, False)
    h["s"][A].errorState = "no ack"
    _tick(p, h)
    _channels(h, True)
    _tick(p, h)
    notices = [x for x in _props(h) if x["msgTitle"] == "Leak sensor not answering"]
    assert len(notices) == 1 and "It read wet at" in notices[0]["msgBody"]


# -- A1 (mutants): a restored leak keeps the urgent floor

def test_a1_restored_leak_keeps_the_urgent_floor(h):
    folder = tempfile.mkdtemp(prefix="wlm-a1-")
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    assert len(_urgent(h)) == 1
    q = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    h["s"][A].errorState = "no ack"
    _tick(q, h)
    h["s"][A].errorState = None
    _tick(q, h)                                        # back, still wet, inside the floor
    assert len(_urgent(h)) == 1


# -- A2: the leak file is synced, uses a unique temp name, and saves one at a time

def test_a2_save_syncs_before_the_rename(h, monkeypatch):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    order = []
    real_fsync, real_replace = wlm._os.fsync, wlm._os.replace
    monkeypatch.setattr(wlm._os, "fsync", lambda fd: (order.append("fsync"), real_fsync(fd)))
    monkeypatch.setattr(wlm._os, "replace",
                        lambda a, b: (order.append("replace"), real_replace(a, b)))
    p._save_leak_file()
    assert order == ["fsync", "replace"]


def test_a2_a_stale_temp_name_does_not_block_the_save(h):
    folder = tempfile.mkdtemp(prefix="wlm-a2-")
    path = _leak_path(folder)
    os.makedirs(path + ".tmp")                          # the old fixed temp name, taken
    p = make_plugin(prefs={"leakSensorId": str(A)}, install_dir=folder)
    _wet(h["s"][A])
    _tick(p, h)
    assert os.path.isfile(path)
    assert not [c for c in p.logger.error.call_args_list if "Could not save" in str(c.args[0])]
    left = [n for n in os.listdir(os.path.dirname(path)) if n.endswith(".tmp")]
    assert left == [wlm.LEAK_FILE_NAME + ".tmp"]        # only the stale folder, no leftovers


def test_a2_a_record_changing_during_the_save_is_logged_not_raised(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})

    class Changing(dict):
        def values(self):
            raise RuntimeError("dictionary changed size during iteration")
    p.watches = Changing(p.watches)
    p._save_leak_file()                                 # must not raise
    assert any("Could not save" in str(c.args[0]) for c in p.logger.error.call_args_list)


def test_a2_two_saves_never_overlap(h, monkeypatch):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    inside = {"n": 0, "clash": False}
    real_dump = wlm._json.dump

    def slow_dump(obj, handle, **kw):
        inside["n"] += 1
        if inside["n"] > 1:
            inside["clash"] = True
        time.sleep(0.05)
        real_dump(obj, handle, **kw)
        inside["n"] -= 1
    monkeypatch.setattr(wlm._json, "dump", slow_dump)
    threads = [threading.Thread(target=p._save_leak_file) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not inside["clash"]
    assert not [c for c in p.logger.error.call_args_list if "Could not save" in str(c.args[0])]


# -- A3: the re-alert respects the ten-minute urgent floor

def test_a3_re_alert_under_ten_minutes_repeats_every_ten(h):
    p = make_plugin(realert_minutes=1, prefs={"leakSensorId": str(A)})
    _wet(h["s"][A])
    _tick(p, h)
    _tick(p, h, seconds=60, times=9)                   # nine minutes: no repeat
    assert len(_urgent(h)) == 1
    _tick(p, h, seconds=60)
    assert len(_urgent(h)) == 2


def test_a3_no_back_wet_alert_seconds_after_a_re_alert(h):
    p = make_plugin(realert_minutes=10, prefs={"leakSensorId": str(A)})
    _wet(h["s"][A])
    _tick(p, h)
    _tick(p, h, seconds=600)                           # the re-alert
    assert len(_urgent(h)) == 2
    h["s"][A].errorState = "no ack"
    _tick(p, h)
    h["s"][A].errorState = None
    _tick(p, h)                                        # back and wet seconds later
    assert len(_urgent(h)) == 2


# -- A5: Simulate a Leak reads as a test, at normal priority; slow valves

def test_a5_simulated_body_never_says_real_and_goes_at_normal_priority(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "leakPriority": "2",
                           "shutoffDeviceId": str(VALVE)})
    p.simulateLeak({"sensorId": str(A), "runResponse": True})
    sent = [x for x in _props(h) if x["msgTitle"] == "TEST: Water leak at Kitchen Under Sink"]
    assert len(sent) == 1
    body = sent[0]["msgBody"]
    assert "This is a test" in body
    assert "real leak, not a splash" not in body and "this is a real leak" not in body
    assert sent[0]["msgPriority"] == "0"
    _tick(p, h, seconds=wlm.SHUTOFF_CHECK_DELAY + 1)
    follow = [x for x in _props(h) if x["msgTitle"] == "TEST: Check Mains Valve now"]
    assert len(follow) == 1 and follow[0]["msgPriority"] == "0"


def test_a5_a_real_read_back_still_goes_at_leak_priority(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "leakPriority": "2",
                           "shutoffDeviceId": str(VALVE)})
    _wet(h["s"][A])
    _tick(p, h)
    _tick(p, h, seconds=wlm.SHUTOFF_CHECK_DELAY + 1)
    follow = [x for x in _props(h) if x["msgTitle"] == "Check Mains Valve now"]
    assert follow and {x["msgPriority"] for x in follow} == {"2"}
    assert "has not reported turning off yet" in follow[0]["msgBody"]


def test_a5_a_slow_valve_that_closes_within_twenty_seconds_is_fine(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    _wet(h["s"][A])
    _tick(p, h)
    _tick(p, h, seconds=12)                            # still closing
    assert "Check Mains Valve now" not in _titles(h)
    h["valve"].onState = False
    _tick(p, h, seconds=10)
    assert "Check Mains Valve now" not in _titles(h)


# -- A6: Clear a Leak Record

def test_a6_clear_is_refused_while_the_sensor_reads_wet(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(3, "leakCleared"))
    _wet(h["s"][A])
    _tick(p, h)
    p.clearLeakRecord({"sensorId": str(A)})
    assert p.watches[A].confirmed
    assert "leakCleared" not in _fired(h)
    said = [str(c.args[0]) for c in p.logger.warning.call_args_list]
    assert any("was not cleared" in s and "still reads wet" in s for s in said)


def test_a6_clearing_an_orphan_record_runs_leak_cleared(h):
    p = make_plugin(prefs={"leakSensorIds": [str(A)], "leakSensorId": ""})
    _wet(h["s"][A])
    _tick(p, h)
    p.closedPrefsConfigUi({"leakSensorIds": [str(B)], "leakSensorId": ""}, False)
    assert A not in p.watches and A in p._orphan_leaks
    p.triggerStartProcessing(FakeTrigger(3, "leakCleared"))
    _wet(h["s"][A], False)
    p.clearLeakRecord({"sensorId": "0"})
    assert A not in p._orphan_leaks
    assert _fired(h) == ["leakCleared"]


# -- A7: possible-leak and read-back bodies are cut to 1024

def test_a7_possible_leak_and_read_back_are_cut(h, monkeypatch):
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    h["s"][A].name = "Kitchen " * 200
    h["valve"].name = "Mains Valve " * 120
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": "",
                           "shutoffDeviceId": str(VALVE)})
    _wet(h["s"][A])
    _tick(p, h)
    h["s"][A].errorState = "no ack"
    _tick(p, h)                                        # possible leak
    _wet(h["s"][B])
    _tick(p, h, seconds=6, times=2)                    # B confirmed, valve told
    _tick(p, h, seconds=wlm.SHUTOFF_CHECK_DELAY + 1)   # read back
    titles = _titles(h)
    assert any(t.startswith("Possible water leak") for t in titles)
    assert any(t.startswith("Check Mains Valve") for t in titles)
    for x in _props(h):
        assert len(x["msgBody"]) <= wlm.BODY_MAX and len(x["msgTitle"]) <= wlm.TITLE_MAX
    for c in indigo_stub.server.sendEmailTo.call_args_list:
        assert len(c.kwargs["body"]) <= wlm.BODY_MAX


# -- A8: an old leak is said with its date

def test_a8_a_leak_before_today_is_said_with_its_date(h):
    p = make_plugin()
    when = (datetime.now() - timedelta(days=3)).replace(hour=15, minute=42)
    date = f"3:42pm on {when.day} {wlm._MONTHS[when.month - 1]}"
    _, body = p._compose_alert("Kitchen", found_at=when, still=True)
    assert date in body
    _, body = p._compose_alert("Kitchen", found_at=when, lost_reason="no ack")
    assert date in body
    _, body = p._compose_alert("Kitchen", found_at=datetime.now(), still=True)
    assert " on " not in body.split("ago")[0]


def test_a8_say_when():
    today = datetime(2026, 12, 17).date()
    assert wlm._say_when(datetime(2026, 12, 14, 15, 42), today) == "3:42pm on 14 December"
    assert wlm._say_when(datetime(2026, 12, 17, 9, 0), today) == "9am"


# -- A9: the menu dialogs get True back

def test_a9_menu_dialog_callbacks_return_true(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    assert p.simulateLeak({"sensorId": str(A), "runResponse": False}) is True
    assert p.clearLeakRecord({"sensorId": "0"}) is True


# -- A10: no em-dash (or any non-ASCII) in the plugin source or its settings dialog

@pytest.mark.parametrize("name", ["plugin.py", "PluginConfig.xml"])
def test_a10_ascii_only(name):
    with open(os.path.join(SERVER_DIR, name), "rb") as handle:
        data = handle.read()
    assert all(b < 128 for b in data), name


# -- A11: a trigger starting before its status device is not warned about

def test_a11_trigger_before_status_device_gives_no_false_warning(h):
    p = make_plugin(prefs={"leakSensorId": ""})
    p.triggerStartProcessing(FakeTrigger(7, "leakConfirmed", sensor_id=B))
    _tick(p, h)                                        # the loop runs before the device starts
    dev = FakeStatusDevice(9201, sensor_id=B)
    indigo_stub.devices[dev.id] = dev
    p.deviceStartComm(dev)
    _tick(p, h, seconds=wlm.TRIGGER_CHECK_DELAY, times=2)
    assert not [c for c in p.logger.warning.call_args_list if "never run" in str(c.args[0])]


def test_a11_a_real_mismatch_is_still_warned_after_the_delay(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p.triggerStartProcessing(FakeTrigger(8, "leakConfirmed", sensor_id=B))
    _tick(p, h)
    assert not [c for c in p.logger.warning.call_args_list if "never run" in str(c.args[0])]
    _tick(p, h, seconds=wlm.TRIGGER_CHECK_DELAY)
    assert len([c for c in p.logger.warning.call_args_list if "never run" in str(c.args[0])]) == 1

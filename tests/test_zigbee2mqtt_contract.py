#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    test_zigbee2mqtt_contract.py
# Description: How Water Leak Monitor reads the states Zigbee2MQTT Bridge writes
#              on a z2mWaterLeakSensor (bridge 2.20.1):
#                * waterLeak            Boolean, the leak reading
#                * onOffState           mirrors waterLeak
#                * Indigo error state   "offline" (zigbee2mqtt's verdict) or
#                                       "bridge down" (bridge unreachable > 3 min)
#              The error state is the ONLY signal this plugin uses for a dead
#              sensor, so any error text must count — not just "offline".
# Author:      CliveS & Claude
# Date:        01-11-2026
# Version:     1.0

from unittest.mock import MagicMock

import pytest

from _harness import FakeSensor, SENSOR_ID, indigo_stub, make_plugin, reset_server, wlm


@pytest.fixture
def setup():
    reset_server()
    wlm.QUICK_RETEST_DELAY  = 0
    wlm.ALERT_RETRY_BACKOFF = 0
    sensor = FakeSensor(name="Utility Leak", states={"waterLeak": False,
                                                    "onOffState": False})
    indigo_stub.devices[SENSOR_ID] = sensor
    pushover = MagicMock()
    pushover.isEnabled.return_value = True
    indigo_stub.server.getPlugin.return_value = pushover
    yield make_plugin(), sensor, pushover
    indigo_stub.devices.pop(SENSOR_ID, None)


def _urgent_alerts(pushover):
    return [c for c in pushover.executeAction.call_args_list
            if c.kwargs["props"]["msgPriority"] == "1"]


@pytest.mark.parametrize("error", ["offline", "bridge down"])
def test_any_bridge_error_counts_as_not_answering(setup, error):
    plugin, sensor, pushover = setup
    sensor.errorState = error
    plugin._check_leak_sensor()
    assert pushover.executeAction.call_count == 1
    assert error in indigo_stub.server.sendEmailTo.call_args.kwargs["body"]


@pytest.mark.parametrize("error", ["offline", "bridge down"])
def test_a_sensor_in_error_is_not_read_for_a_leak(setup, error):
    """Its states are the last ones heard, not live: no leak alert from them."""
    plugin, sensor, pushover = setup
    sensor.errorState = error
    sensor.states["waterLeak"] = True
    plugin._check_leak_sensor()
    assert _urgent_alerts(pushover) == []


def test_waterleak_wins_over_onoffstate(setup):
    plugin, sensor, pushover = setup
    sensor.states["waterLeak"] = True
    sensor._on = False
    plugin._check_leak_sensor()
    assert len(_urgent_alerts(pushover)) == 1


def test_availability_state_alone_is_not_the_signal(setup):
    """Documents the contract: an `availability` state of "offline" WITHOUT
    the Indigo error is still read as live. The bridge always sets both."""
    plugin, sensor, pushover = setup
    sensor.states["availability"] = "offline"
    sensor.states["waterLeak"] = True
    plugin._check_leak_sensor()
    assert len(_urgent_alerts(pushover)) == 1


def test_an_outage_during_a_leak_is_not_a_new_leak_when_it_ends(setup, monkeypatch):
    """Wet and alerted -> bridge down -> back and still wet: the same leak, but
    the return sends one more urgent alert (as 1.10.3 did); the back notice says
    it still reads wet. No second shut-off. (Urgent floor off here; batch W.)"""
    monkeypatch.setattr(wlm, "URGENT_FLOOR", 0)
    plugin, sensor, pushover = setup
    sensor.states["waterLeak"] = True
    plugin._check_leak_sensor()
    assert len(_urgent_alerts(pushover)) == 1
    sensor.errorState = "bridge down"
    plugin._check_leak_sensor()
    sensor.errorState = None
    plugin._check_leak_sensor()
    assert len(_urgent_alerts(pushover)) == 2
    bodies = [c.kwargs["props"]["msgBody"] for c in pushover.executeAction.call_args_list]
    assert any("still reads wet" in b for b in bodies)


def test_return_wet_alerts_even_when_the_offline_notice_is_suppressed(setup, monkeypatch):
    """Offline notice suppressed (inside the notice gap), yet a latched leak
    returning wet still sends the urgent alert, once, with no second response."""
    monkeypatch.setattr(wlm, "URGENT_FLOOR", 0)
    plugin, sensor, pushover = setup
    sensor.states["waterLeak"] = True
    plugin._check_leak_sensor()
    assert len(_urgent_alerts(pushover)) == 1
    watch = plugin.watches[SENSOR_ID]
    watch.offline_notice_next = wlm._time.monotonic() + 1800
    plugin._run_response = MagicMock(return_value="")
    sensor.errorState = "bridge down"
    plugin._check_leak_sensor()
    titles = [c.kwargs["props"]["msgTitle"] for c in pushover.executeAction.call_args_list]
    assert "Leak sensor not answering" not in titles
    sensor.errorState = None
    plugin._check_leak_sensor()
    assert len(_urgent_alerts(pushover)) == 2
    plugin._check_leak_sensor()
    assert len(_urgent_alerts(pushover)) == 2
    plugin._run_response.assert_not_called()


def test_the_back_notice_follows_the_bridge_returning(setup):
    plugin, sensor, pushover = setup
    sensor.errorState = "bridge down"
    plugin._check_leak_sensor()
    sensor.errorState = None
    plugin._check_leak_sensor()
    titles = [c.kwargs["props"]["msgTitle"] for c in pushover.executeAction.call_args_list]
    assert titles == ["Leak sensor not answering", "Leak sensor back"]


# ── preferences read back from Indigo ───────────────────────────────────────

def _plugin_with(monkeypatch, prefs):
    monkeypatch.setattr(wlm, "install_timestamp_filter", None)
    monkeypatch.setattr(wlm.Plugin, "logger", MagicMock(), raising=False)
    return wlm.Plugin("id", "Water Leak Monitor", "1.10.1",
                      {"alertEmail": "x@example.com", **prefs})


def test_timestamp_pref_stored_as_the_string_false_is_off(monkeypatch):
    """Fixed in 1.10.1: was bool(), so "false" read as on."""
    monkeypatch.setattr(wlm, "install_timestamp_filter", None)
    monkeypatch.setattr(wlm.Plugin, "logger", MagicMock(), raising=False)
    plugin = wlm.Plugin("id", "Water Leak Monitor", "1.10.0",
                        {"timestampEnabled": "false", "alertEmail": "x@example.com"})
    assert plugin.timestamp_enabled is False


@pytest.mark.parametrize("stored,expected", [
    (True, True), (False, False), ("true", True), ("false", False),
    ("", True), (None, True), ("junk", True),
])
def test_timestamp_pref_reads(monkeypatch, stored, expected):
    """Unset or unreadable keeps the default (on)."""
    prefs = {} if stored is None else {"timestampEnabled": stored}
    assert _plugin_with(monkeypatch, prefs).timestamp_enabled is expected


@pytest.mark.parametrize("stored,expected", [
    (True, True), (False, False), ("true", True), ("false", False), ("", False),
])
def test_debug_pref_reads(monkeypatch, stored, expected):
    assert _plugin_with(monkeypatch, {"showDebugInfo": stored}).debug is expected


def test_debug_pref_from_the_configure_dialog(monkeypatch):
    plugin = _plugin_with(monkeypatch, {})
    plugin.closedPrefsConfigUi({"showDebugInfo": "false", "leakSensorId": ""}, False)
    assert plugin.debug is False


# ── the confirmation retest (v1.10.2; non-blocking since 1.11.0) ───────────

def _clocked(monkeypatch):
    clock = {"t": 1000.0}
    monkeypatch.setattr(wlm._time, "monotonic", lambda: clock["t"])
    monkeypatch.setattr(wlm, "QUICK_RETEST_DELAY", 5)
    return clock


def _lose(sensor, change):
    if change == "disabled":
        sensor.enabled = False
    else:
        sensor.errorState = change


@pytest.mark.parametrize("change", ["disabled", "bridge down", "offline"])
def test_a_sensor_lost_during_the_retest_cancels_the_alert(setup, monkeypatch, change):
    """Lost in the 5 s window: no confirmed leak. Before 1.10.2 a sensor disabled
    in the window still confirmed a leak. Since batch W the user gets one urgent
    'possible leak' alert instead, never a 'Water leak at' one."""
    plugin, sensor, pushover = setup
    clock = _clocked(monkeypatch)
    sensor.states["waterLeak"] = True
    plugin._check_leak_sensor()                     # wet: the retest is due in 5 s
    _lose(sensor, change)
    clock["t"] += 6
    plugin._check_leak_sensor()
    titles = [c.kwargs["props"]["msgTitle"] for c in _urgent_alerts(pushover)]
    assert titles == ["Possible water leak at Utility Leak"]
    assert plugin.watches[SENSOR_ID].alert_sent is False
    assert plugin.watches[SENSOR_ID].confirmed is False


@pytest.mark.parametrize("change", ["disabled", "bridge down", "offline"])
def test_the_retest_itself_refuses_an_unavailable_sensor(setup, change):
    """The retest reads with the same test as the main loop: error OR disabled."""
    plugin, sensor, pushover = setup
    sensor.states["waterLeak"] = True
    _lose(sensor, change)
    assert plugin._quick_confirm_leak(plugin.watches[SENSOR_ID]) is False


def test_after_a_cancelled_retest_the_user_is_told_it_is_not_answering(setup, monkeypatch):
    plugin, sensor, pushover = setup
    clock = _clocked(monkeypatch)
    sensor.states["waterLeak"] = True
    plugin._check_leak_sensor()
    sensor.enabled = False
    clock["t"] += 6
    plugin._check_leak_sensor()
    plugin._check_leak_sensor()
    titles = [c.kwargs["props"]["msgTitle"] for c in pushover.executeAction.call_args_list]
    assert titles == ["Possible water leak at Utility Leak"]   # batch W: not just "not answering"


def test_a_sensor_still_fine_after_the_retest_confirms(setup):
    plugin, sensor, pushover = setup
    sensor.states["waterLeak"] = True
    plugin._check_leak_sensor()
    assert len(_urgent_alerts(pushover)) == 1

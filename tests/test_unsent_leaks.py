#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    test_unsent_leaks.py
# Description: v1.13.1 -- a confirmed leak that dried before any alert got
#              through is told once, late; it never repeats the shut-off. And a
#              shut-off device in error is not taken as having obeyed.
# Author:      CliveS & Claude Opus 5.6
# Date:        28-12-2026
# Version:     1.0
# ruff: noqa: F811  (pytest fixtures imported by name)

import json
import os

import pytest

from _harness import make_plugin, wlm
from test_batch_w import (A, B, VALVE, _channels, _fired, _plain, _props, _tick, _titles, _urgent,
                          _wet)
from test_batch_w import h  # noqa: F401  (fixture)

TITLE = "Earlier water leak at Kitchen Under Sink"


@pytest.fixture(autouse=True)
def _real_gap(h, monkeypatch):
    monkeypatch.setattr(wlm, "ALERT_RETRY_BACKOFF", 60)      # the shared fixture makes it 0


def _short_leak(p, h, dry_ticks=40):
    _channels(h, False)
    _wet(h["s"][A])
    _tick(p, h, times=5)
    assert p.watches[A].confirmed and not p.watches[A].alert_sent
    _wet(h["s"][A], False)
    _tick(p, h, times=dry_ticks)
    assert not p.watches[A].confirmed


@pytest.mark.parametrize("tell", [False, True])
def test_a_short_leak_in_an_outage_is_told_once_afterwards(h, tell):
    p = make_plugin(prefs={"leakSensorId": str(A), "tellWhenDry": tell,
                           "shutoffDeviceId": str(VALVE)})
    _short_leak(p, h)
    commands = h["device"].turnOff.call_count
    _channels(h, True)
    _tick(p, h, times=200)
    assert _titles(h) == [TITLE]
    (msg,) = _props(h)
    _plain(msg["msgBody"])
    assert "found water at" in msg["msgBody"] and "dry again by" in msg["msgBody"]
    assert "has not turned anything back on" in msg["msgBody"]
    assert msg["msgPriority"] == "1"                       # never an Emergency siren for the past
    assert h["device"].turnOff.call_count == commands == 1
    assert _fired(h).count("leakConfirmed") <= 1


def test_it_outlives_a_restart(h, tmp_path, monkeypatch):
    path = str(tmp_path / "confirmed_leaks.json")
    monkeypatch.setattr(wlm.Plugin, "_leak_file_path", staticmethod(lambda _pid: path))
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _short_leak(p, h)
    saved = json.loads((tmp_path / "unsent_leaks.json").read_text(encoding="utf-8"))
    assert len(saved["leaks"]) == 1
    _channels(h, True)
    p2 = make_plugin(prefs={"leakSensorId": str(A)})
    _tick(p2, h, times=3)
    assert _titles(h) == [TITLE]
    assert json.loads((tmp_path / "unsent_leaks.json").read_text(encoding="utf-8"))["leaks"] == []
    p3 = make_plugin(prefs={"leakSensorId": str(A)})
    _tick(p3, h, times=3)
    assert _titles(h) == [TITLE]
    assert not [f for f in os.listdir(tmp_path) if f.endswith(".tmp")]


def test_an_alert_that_got_through_is_not_told_again(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _channels(h, True)
    _wet(h["s"][A])
    _tick(p, h, times=5)
    assert len(_urgent(h)) == 1
    _wet(h["s"][A], False)
    _tick(p, h, times=60)
    assert TITLE not in _titles(h) and p._unsent == []


def test_a_leak_acknowledged_or_cleared_by_hand_is_not_told_late(h):
    for how in ("ack", "hand"):
        p = make_plugin(prefs={"leakSensorId": str(A)})
        _channels(h, False)
        _wet(h["s"][A])
        _tick(p, h, times=5)
        if how == "ack":
            p._acknowledge(A)
        _wet(h["s"][A], False)
        if how == "hand":
            p._clear_leak_record(A)
        _tick(p, h, times=60)
        assert p._unsent == [], how


def test_it_is_given_up_after_a_week_and_tried_ever_less_often(h, monkeypatch):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _short_leak(p, h)
    h["pushover"].executeAction.reset_mock()
    _tick(p, h, seconds=30, times=240)                      # two hours
    assert 10 <= h["pushover"].executeAction.call_count <= 25
    p._unsent[0]["ended"] -= wlm.UNSENT_MAX_AGE + 60
    _tick(p, h, seconds=1000)
    assert p._unsent == []


def test_an_old_message_is_tried_before_it_is_given_up(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _short_leak(p, h)
    p._unsent[0]["ended"] -= wlm.UNSENT_MAX_AGE + 60
    _channels(h, True)
    _tick(p, h, times=200)
    assert _titles(h) == [TITLE] and p._unsent == []


def test_nothing_about_the_past_is_sent_while_a_sensor_is_wet(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _short_leak(p, h)
    _wet(h["s"][A])                                         # wet again, and the channels are back
    _channels(h, True)
    _tick(p, h, times=120)
    assert _titles(h) == ["Water leak at Kitchen Under Sink"]
    _wet(h["s"][A], False)
    _tick(p, h, times=60)
    assert _titles(h)[-1] == TITLE and _titles(h).count(TITLE) == 1


def test_leaks_that_follow_each_other_make_one_message(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    for _ in range(4):
        _short_leak(p, h)
    assert len(p._unsent) == 1
    _channels(h, True)
    _tick(p, h, times=60)
    assert _titles(h) == [TITLE] and "4 times in all" in _props(h)[0]["msgBody"]


def test_one_message_a_tick_and_the_wait_runs_from_the_end_of_the_send(h, monkeypatch):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    p._unsent = [{"dev_id": i, "name": f"S{i}", "since": 1.7e9, "ended": wlm._now().timestamp(),
                  "times": 1, "emailed": False, "push_owed": False,
                  "response_text": ""} for i in (1, 2)]
    calls = []

    def slow(title, body, priority=None):
        calls.append(title)
        h["clock"]["t"] += 75
        p._push_failed = True
        return False
    monkeypatch.setattr(p, "_send_email", lambda *_a: False)
    monkeypatch.setattr(p, "_send_pushover", slow)
    _tick(p, h)
    assert len(calls) == 1
    assert p._unsent[0]["next"] == h["clock"]["t"] + 300
    _tick(p, h, times=10)
    assert calls == ["Earlier water leak at S1", "Earlier water leak at S2"]


def _email_yes_push_no(h, prefs=None):
    """The internet down: Email+ takes the message at once, Pushover fails."""
    p = make_plugin(prefs={"leakSensorId": str(A), **(prefs or {})})
    _channels(h, True)
    h["pushover"].executeAction.side_effect = RuntimeError("no network")
    _wet(h["s"][A])
    _tick(p, h, times=5)
    assert p.watches[A].alert_sent and p.watches[A].push_owed
    return p


def _emails():
    from _harness import indigo_stub
    return indigo_stub.server.sendEmailTo.call_count


def test_a_pushover_that_failed_is_still_owed_while_the_leak_lasts(h):
    p = _email_yes_push_no(h)
    h["pushover"].executeAction.reset_mock(side_effect=True)
    _tick(p, h, times=200)
    assert _titles(h) == ["Water leak at Kitchen Under Sink"] and _emails() == 1
    assert not p.watches[A].push_owed


def test_a_pushover_still_owed_when_it_dries_is_told_late(h):
    p = _email_yes_push_no(h)
    _wet(h["s"][A], False)
    _tick(p, h, times=60)
    assert len(p._unsent) == 1
    h["pushover"].executeAction.reset_mock(side_effect=True)
    _tick(p, h, times=200)
    assert _titles(h) == [TITLE] and p._unsent == []
    assert _emails() == 1                                       # the email had it already


def test_a_failing_pushover_does_not_silence_the_repeat_emails(h):
    p = _email_yes_push_no(h, {"reAlertMinutes": "30", "tellWhenDry": True})
    _tick(p, h, seconds=60, times=180)                          # three hours
    assert 5 <= _emails() <= 7
    before = _emails()
    _wet(h["s"][A], False)
    _tick(p, h, times=60)
    assert _emails() == before + 1                              # "dry again" still goes


def test_an_owed_pushover_gives_way_to_a_sensor_being_checked(h, monkeypatch):
    p = _email_yes_push_no(h)
    tried = []
    monkeypatch.setattr(p, "_send_pushover", lambda *a, **k: tried.append(1) or False)
    p.watches[A].push_retry_at = 0.0
    p.watches[A].confirm_at = h["clock"]["t"] + 5
    p._send_owed_push()
    assert tried == []


def test_what_is_owed_outlives_a_restart_without_a_second_email(h, tmp_path, monkeypatch):
    path = str(tmp_path / "confirmed_leaks.json")
    monkeypatch.setattr(wlm.Plugin, "_leak_file_path", staticmethod(lambda _pid: path))
    _email_yes_push_no(h)
    for _ in range(3):
        p = make_plugin(prefs={"leakSensorId": str(A)})
        _tick(p, h, times=3)
        assert p.watches[A].push_owed
    assert _emails() == 1


def test_a_dead_acknowledged_sensor_does_not_hold_the_message_for_ever(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _short_leak(p, h)
    w = p.watches[A]
    w.confirmed, w.alert_sent, w.acknowledged = True, True, True
    _channels(h, True)
    p._unsent[0]["next"] = 0.0
    h["clock"]["t"] += 20
    p._send_unsent()
    assert _titles(h) == [TITLE]


def test_an_owner_with_email_alone_is_as_before(h):
    p = make_plugin(prefs={"leakSensorId": str(A)})
    _channels(h, True)
    h["pushover"].isEnabled.return_value = False
    _wet(h["s"][A])
    _tick(p, h, times=5)
    assert p.watches[A].alert_sent


@pytest.mark.parametrize("bad", [None, 5, {}, {"name": "x"}, {"dev_id": 1, "name": "x", "since": "a", "ended": 1},
                                 {"dev_id": 1, "name": "x", "since": float("nan"), "ended": 1},
                                 {"dev_id": 1, "name": "x", "since": 1, "ended": 1e20}])
def test_a_damaged_entry_is_skipped(h, monkeypatch, bad):
    monkeypatch.setattr(wlm.Plugin, "_read_extra",
                        lambda self, name, *a: [bad] if name == wlm.UNSENT_FILE_NAME else None)
    assert make_plugin(prefs={"leakSensorId": str(A)})._unsent == []


def test_a_shut_off_device_in_error_is_not_believed(h):
    p = make_plugin(prefs={"leakSensorId": str(A), "shutoffDeviceId": str(VALVE)})
    _channels(h, True)
    _wet(h["s"][A])
    _tick(p, h, times=5)
    h["valve"].onState = False                               # its last reading agrees ...
    h["valve"].errorState = "no response"                    # ... but it is not answering
    _tick(p, h, times=15)
    said = [x for x in _props(h) if x["msgTitle"] == "Check Mains Valve now"]
    assert len(said) == 1 and "not answering" in said[0]["msgBody"]
    assert h["device"].turnOff.call_count == 1


def test_a_pushover_that_hangs_does_not_hold_up_a_second_sensor(h):
    """Kitchen leaks, the email is taken, each Pushover takes 75 s to fail. The
    bathroom then gets wet: its shut-off comes after the five-second retest."""
    p = make_plugin(prefs={"leakSensorIds": [str(A), str(B)], "leakSensorId": "",
                           "shutoffDeviceId": str(VALVE)})
    _channels(h, True)

    def hang(*_a, **_k):
        h["clock"]["t"] += 75
        raise RuntimeError("timed out")
    h["pushover"].executeAction.side_effect = hang
    _wet(h["s"][A])
    _tick(p, h, times=5)
    shut = []
    h["device"].turnOff.side_effect = lambda *_a, **_k: shut.append(h["clock"]["t"])
    _wet(h["s"][B])
    start = h["clock"]["t"]
    _tick(p, h, times=10)
    assert len(shut) == 1 and shut[0] - start <= 10


@pytest.mark.parametrize("prefs", [{}, {"reAlertMinutes": "10"}, {"tellWhenDry": True}])
def test_two_hung_sends_never_run_back_to_back(h, prefs):
    """Whenever the second sensor gets wet, its shut-off waits for one hung send
    at most. Tried at moments all through the first hour of the first leak."""
    worst = 0
    for moment in range(20, 3600, 97):
        for w in (A, B):
            _wet(h["s"][w], False)
        h["pushover"].executeAction.side_effect = None
        p = make_plugin(prefs={"leakSensorIds": [str(B), str(A)], "leakSensorId": "",
                               "shutoffDeviceId": str(VALVE), **prefs})
        _channels(h, True)
        start = h["clock"]["t"]
        wet_at, shut = [], []

        def hang(*_a, **_k):
            before = h["clock"]["t"]
            h["clock"]["t"] += 75
            if not wet_at and h["clock"]["t"] - start >= moment:
                wet_at.append(max(before, start + moment))       # it gets wet during the hang
                _wet(h["s"][B])
            raise RuntimeError("timed out")
        h["pushover"].executeAction.side_effect = hang
        h["valve"].onState = False                 # it obeys, so no "Check Mains Valve"
        h["device"].turnOff.side_effect = lambda *_a, **_k: shut.append(h["clock"]["t"])
        _wet(h["s"][A])
        while len(shut) < 2 and h["clock"]["t"] - start < moment + 400:
            _tick(p, h)
            if h["clock"]["t"] - start > moment * 0.8 and "tellWhenDry" in prefs:
                _wet(h["s"][A], False)
            if not wet_at and h["clock"]["t"] - start >= moment:
                wet_at.append(h["clock"]["t"])
                _wet(h["s"][B])
        assert len(shut) == 2, moment
        worst = max(worst, shut[1] - wet_at[0])
    assert worst <= 90


def test_an_owed_pushover_waits_for_a_pushover_plugin_that_is_restarting(h):
    p = _email_yes_push_no(h)
    h["pushover"].isEnabled.return_value = False
    _tick(p, h, times=200)
    assert p.watches[A].push_owed
    h["pushover"].isEnabled.return_value = True
    h["pushover"].executeAction.reset_mock(side_effect=True)
    _tick(p, h, times=200)
    assert _titles(h) == ["Water leak at Kitchen Under Sink"]

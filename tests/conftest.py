#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    conftest.py
# Description: Gives each test a temporary area of its own and deletes it when
#              the test ends, so that no run leaves folders on the machine.
# Author:      CliveS & Claude Opus 5.6
# Date:        01-01-2027
# Version:     1.0
#
# make_plugin() and many tests call tempfile.mkdtemp() and nothing took the
# folders away: one run left 354, and 20,494 had gathered by 31-12-2026.

import tempfile

import pytest


@pytest.fixture(autouse=True)
def temporary_area(tmp_path_factory):
    # pytest's own folder is settled first, or it would be made inside the first
    # test's area and go with it while later tests still want it.
    tmp_path_factory.getbasetemp()
    before = tempfile.tempdir
    with tempfile.TemporaryDirectory(prefix="wlm-", ignore_cleanup_errors=True) as area:
        tempfile.tempdir = area
        try:
            yield area
        finally:
            tempfile.tempdir = before

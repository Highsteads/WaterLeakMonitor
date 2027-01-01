#! /usr/bin/env python
# -*- coding: utf-8 -*-
# Filename:    test_leaves_nothing_behind.py
# Description: Runs the rest of the suite in an empty temporary folder and
#              fails if anything but pytest's own folder is left in it.
# Author:      CliveS & Claude Opus 5.6
# Date:        01-01-2027
# Version:     1.0

import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_the_suite_leaves_no_folders(tmp_path):
    files = [f for f in sorted(glob.glob(os.path.join(HERE, "test_*.py")))
             if f != os.path.abspath(__file__)]
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *files],
                         env={**os.environ, "TMPDIR": str(tmp_path)}, cwd=os.path.dirname(HERE),
                         capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stdout[-1500:] + run.stderr[-500:]
    left = [n for n in os.listdir(tmp_path) if not n.startswith("pytest-of-")]
    assert left == [], f"{len(left)} left, such as {left[:3]}"

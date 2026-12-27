"""pytest plugin of test_cut.py: measure the child processes a test starts, and note which it started.

Loaded with `-p child_processes`. A child that runs the same Python starts coverage by itself (coverage's own .pth
file) because of COVERAGE_PROCESS_START; the settings file named there takes the running test from pytest's
PYTEST_CURRENT_TEST. The variable is set here and not before pytest starts, or pytest itself would be measured twice.
"""

import json
import os
import sys

SETTINGS, STARTED = os.environ["TEST_CUT_CHILD_SETTINGS"], os.environ["TEST_CUT_CHILD_LOG"]
PROGRAM = ("python", ".py", ".sh")  # a child that may run the project's code; git, ls and the like do not


def note(event: str, args: tuple[object, ...]) -> None:
    if event != "subprocess.Popen" or not (test := os.environ.get("PYTEST_CURRENT_TEST")):
        return
    command = args[1] if isinstance(args[1], (list, tuple)) else [args[1]]
    words = [os.fsdecode(w) if isinstance(w, (str, bytes, os.PathLike)) else str(w) for w in (args[0], *command)]
    if any(mark in word for word in words for mark in PROGRAM):
        with open(STARTED, "a") as out:
            out.write(json.dumps([test, " ".join(words)[:300]]) + "\n")


os.environ["COVERAGE_PROCESS_START"] = SETTINGS
sys.addaudithook(note)

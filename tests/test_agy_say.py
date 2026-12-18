"""agy-say delivers to a session on the shared server, and only there.

A stand-in plays agy: it takes the message after a delay, as a busy agent does, and loses it when the
hidden window leaves before that, as agy 1.6.0 does.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / "plugins/review-suite/scripts/agy-say"
ONE, TWO = "11111111-aaaa-4bbb-8ccc-000000000001", "22222222-aaaa-4bbb-8ccc-000000000002"
SERVER, WINDOW = "4242", "4343"

AGY = """#!{python}
import json, os, pathlib, select, sys, time, tty
home = pathlib.Path({home!r})
if sys.argv[1:] == ["server", "status"]:
    print("Status: running\\nPID: {server}"); sys.exit()
(home / "opened").write_text(json.dumps(sys.argv[1:]))
tty.setraw(0)
conversation, text = sys.argv[sys.argv.index("--conversation") + 1], sys.argv[sys.argv.index("-i") + 1]
log = home / "brain" / conversation / ".system_generated/logs/transcript_full.jsonl"
takes_at, typed = time.time() + float(os.environ.get("TAKES_AFTER", "0.6")), b""
def add(**record):
    with log.open("a") as fh: fh.write(json.dumps(record) + "\\n")
while True:
    if select.select([0], [], [], 0.05)[0]: typed += os.read(0, 100)
    if typed.endswith(b"/detach\\r"): (home / "detached").touch(); sys.exit()
    if takes_at and time.time() > takes_at:
        takes_at = 0
        add(type="USER_INPUT", content="<USER_REQUEST>" + text)
        add(type="PLANNER_RESPONSE", status="DONE", content="Looking.", tool_calls=[{{"name": "x"}}])
        add(type="PLANNER_RESPONSE", status="DONE", content="All done.")
"""


class Box:
    def __init__(self, tmp: Path) -> None:
        self.home, self.proc, self.state = tmp / "agy", tmp / "proc", tmp / "state"
        self.home.mkdir()
        self.agy = tmp / "agy-stand-in"
        self.agy.write_text(AGY.format(python=sys.executable, home=str(self.home), server=SERVER))
        self.agy.chmod(0o755)
        (self.home / "history.jsonl").touch()
        for pid in (SERVER, WINDOW):
            (self.proc / pid / "fd").mkdir(parents=True)
        self.tmp = tmp

    def session(self, conversation: str, project: str, pid: str = SERVER) -> None:
        workspace = self.tmp / project
        workspace.mkdir(exist_ok=True)
        with (self.home / "history.jsonl").open("a") as fh:
            fh.write(json.dumps({"conversationId": conversation, "workspace": str(workspace)}) + "\n")
        fds = self.proc / pid / "fd"
        (fds / str(len(list(fds.iterdir())))).symlink_to(f"{self.home}/presence/{conversation}.lock")
        self.transcript(conversation).parent.mkdir(parents=True, exist_ok=True)

    def transcript(self, conversation: str) -> Path:
        return self.home / "brain" / conversation / ".system_generated/logs/transcript_full.jsonl"

    def say(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        paths = {"AGY_SAY_AGY": self.agy, "AGY_HOME_DIR": self.home, "AGY_SAY_PROC": self.proc, "AGY_SAY_STATE": self.state}
        full = {**os.environ, **{k: str(v) for k, v in paths.items()}, "AGY_SAY_POLL_S": "0.1", "AGY_SAY_LEAVE_S": "3", **env}
        return subprocess.run([str(TOOL), *args], env=full, capture_output=True, text=True, timeout=30, check=False)

    def log(self) -> str:
        return (self.state / "log.jsonl").read_text()


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box(tmp_path)


def test_message_is_handed_over_once_taken_and_its_answer_comes_back(box: Box) -> None:
    box.session(ONE, "proj")
    sent = box.say("proj", "- tidy the docs", "--owner", "ask it to tidy", "--from", "ccage", "--wait", "10")
    assert (sent.returncode, sent.stdout) == (0, "All done.\n"), sent.stderr
    content = json.loads(box.transcript(ONE).read_text().splitlines()[0])["content"]
    assert "session working in ccage" in content and '"ask it to tidy"' in content and content.endswith("- tidy the docs")
    assert (box.home / "detached").exists()  # the agent's turn runs on
    assert "--dangerously-skip-permissions" not in (box.home / "opened").read_text()
    assert "tidy" not in box.log()
    message_id = json.loads(box.log().splitlines()[0])["id"]
    assert box.say("--reply", message_id).stdout == "All done.\n"


def test_without_the_owners_words_the_message_says_so(box: Box) -> None:
    box.session(ONE, "proj")
    assert box.say("proj", "hello").returncode == 0
    assert "The owner has not seen this message" in box.transcript(ONE).read_text()


def test_session_in_an_ordinary_window_is_refused_before_anything_opens(box: Box) -> None:
    """The message would land in a second copy of the conversation that nobody sees."""
    box.session(ONE, "proj", pid=WINDOW)
    refused = box.say("proj", "hello")
    assert refused.returncode == 2
    assert f"agy --server --conversation {ONE}" in refused.stderr
    assert not (box.home / "opened").exists()
    assert '"refused"' in box.log()


def test_two_sessions_of_one_project_need_the_conversation_id(box: Box) -> None:
    box.session(ONE, "proj")
    box.session(TWO, "proj")
    refused = box.say("proj", "hello")
    assert refused.returncode == 2 and ONE in refused.stderr and TWO in refused.stderr
    assert box.say(TWO[:8], "hello").returncode == 0
    assert box.transcript(TWO).exists() and not box.transcript(ONE).exists()


def test_message_the_agent_never_takes_is_reported_as_not_delivered(box: Box) -> None:
    box.session(ONE, "proj")
    late = box.say("proj", "hello", "--deliver-within", "0.5", TAKES_AFTER="20")
    assert late.returncode == 3 and "NOT delivered" in late.stderr
    assert '"delivered"' not in box.log()


def test_answer_is_the_last_word_on_this_message_only(box: Box) -> None:
    box.session(ONE, "proj")
    assert box.say("proj", "hello").returncode == 0
    message_id = json.loads(box.log().splitlines()[0])["id"]
    path = box.transcript(ONE)
    request, working, _ = path.read_text().splitlines()
    path.write_text(f"{request}\n{working}\n")
    assert box.say("--reply", message_id).returncode == 4  # still working
    later = [{"type": "PLANNER_RESPONSE", "status": "DONE", "content": "Mine."}, {"type": "USER_INPUT", "content": "other"},
             {"type": "PLANNER_RESPONSE", "status": "DONE", "content": "Not mine."}]
    path.write_text("\n".join([request, working, *map(json.dumps, later)]) + "\n")
    assert box.say("--reply", message_id).stdout == "Mine.\n"

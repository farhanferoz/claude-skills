"""The application checker refuses each fault it was built for, and passes a clean application."""

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent / "plugins/compute-application/skills/compute-application"
_spec = importlib.util.spec_from_file_location("check_application", SKILL / "scripts/check_application.py")
checker = importlib.util.module_from_spec(_spec)
sys.modules["check_application"] = checker
_spec.loader.exec_module(checker)

NOW = dt.datetime(2030, 1, 1, tzinfo=dt.UTC)
SCOPE = """One run takes 2 hours on one node. We draft forecasts at 3 [m/s], see [Hopper 2020] and [Smith 2019].
| 1 | Speed tests | 20 |
Step 2 takes 1,000. The reserve is 5."""
FORM = f"""# Notes above the first field are not sent
## Scope
{SCOPE}
## Hours & nodes
1,025
## Credit / USD
76
## Estimate
https://example.org/estimate made with DataSim, our simulator (https://example.org/datasim). DataSim is fast.
## E-mail
{{the applicant's}}
"""
FACTS = """## People
| Name | Title |
|---|---|
| Ada Lovelace | Fellow |
| Grace Hopper | Admiral |

## Speed
| Fact | Value | Basis | Source | Find | Date |
|---|---|---|---|---|---|
| One run | 7.2 s | measured | `{log}` | `run 7: wall 7,200 ms` | 1 Jan |
| Memory | 96 GB | published | https://example.org/node | | 1 Jan |
"""
SHEET = """
[programme]
name = "A call"
rules_saved = "{folder}/form.html"
form_saved = "{folder}/form.html"
form_read_on = 2029-12-01
deadline = 2030-02-01T16:00:00Z
judged_by = "the centre's engineers"
criteria = ["feasible"]
lead_rule = "one a year"
[text]
file = "form.md"
read_first = ["Scope"]
our_words = ["Zebra", "deep prior"]
must_say = ["one run"]
allow = ["[Hopper 2020]"]
[[field]]
heading = "Scope"
limit = 300
[[field]]
heading = "Hours & nodes"
[[field]]
heading = "Credit / USD"
[[field]]
heading = "Estimate"
address = true
[[field]]
heading = "E-mail"
applicant = true
[[term]]
name = "DataSim"
says = "our simulator"
link = "https://example.org/datasim"
ours = true
[people]
facts = "facts.md"
on_application = ["Ada Lovelace"]
working_days_a_month = 20
[[people.time]]
name = "Ada Lovelace"
months = 2
share = 0.5
[[request]]
unit = "node hours"
total = 1025
stated_in = "Hours & nodes"
steps_in = "Scope"
[[request.line]]
step = "1"
runs = 10
each = 2.0
basis = "measured"
source = "{folder}/log.txt"
find = "2.0 hours on one node"
why_this_many = "five seeds of two models"
person_days = 20
[[request.line]]
step = "Step 2"
amount = 1000
basis = "planning"
source = "no unit yet"
[[request.line]]
step = "reserve"
amount = 5
basis = "reserve"
source = "a failed node"
[[request]]
unit = "USD"
total = 76
stated_in = "Credit / USD"
[[request.line]]
step = "GPU"
runs = 40
each = 1.9
basis = "published"
source = "https://example.org/prices"
why_this_many = "hours of the plan"
[[figure]]
text = "2 hours on one node"
basis = "measured"
source = "{folder}/log.txt"
find = "2.0 hours on one node"
"""


def run(folder: Path, sheet: str = SHEET, form: str = FORM, facts: str = FACTS, *,
        final: bool = False) -> "checker.Report":
    (folder / "log.txt").write_text("run 7: wall 7,200 ms\nrun 8: 2.0 hours on one node, 3 failed\n")
    (folder / "facts.md").write_text(facts.replace("{log}", str(folder / "log.txt")))
    (folder / "form.html").write_text("<b>Scope</b> Hours &amp; nodes\n Credit \\/  USD, estimate, e-mail")
    (folder / "form.md").write_text(form)
    config = folder / "application.toml"
    config.write_text(sheet.replace("{folder}", str(folder)))
    return checker.check(config, NOW, final=final)


def changed(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def test_a_clean_application_passes_and_lists_what_an_assessor_would_cut(tmp_path: Path) -> None:
    report = run(tmp_path)
    assert report.failures == []
    assert any("0% is reserve, and 98% is a lump" in line for line in report.lines)
    assert any("'E-mail' is left for the applicant" in line for line in report.lines)
    one_run = SHEET.replace('runs = 10\neach = 2.0\nbasis = "measured"', 'runs = 1\neach = 20\nbasis = "calculated"')
    assert any("100% is a lump" in line for line in run(tmp_path, one_run).lines)
    assert run(tmp_path, final=True).failures[0] == "'E-mail' is the applicant's and still open"


@pytest.mark.parametrize(("old", "new", "said"), [
    ('form_saved = "{folder}/form.html"', 'form_saved = ""', "the real form was opened and its pages saved"),
    ('heading = "Hours & nodes"', 'heading = "Budget"', "not ['Budget']"),
    ('heading = "Hours & nodes"', 'heading = "Budget"', "'Hours & nodes' is a section of the text and not a field"),
    ("form_read_on = 2029-12-01", "form_read_on = 2031-12-01", "the form was read on 2031-12-01, not later"),
    ("2030-02-01T16", "2029-02-01T16", "the deadline is ahead"),
    ("deadline = 2030-02-01T16:00:00Z\n", "", "has a deadline, or is marked as rolling"),
    ("limit = 300", f"limit = {len(SCOPE)}", f"'Scope': {len(SCOPE) + 2} characters"),  # each line break sends two
    ("runs = 10", "runs = 11", "the lines add up to 1,027"),
    ("runs = 10", "runs = 11", "'Scope' gives 1 as 22"),
    ("total = 76", "total = 7600", "'Credit / USD' gives 7,600"),
    ('source = "no unit yet"', 'source = ""', "its calculation is not given"),
    ('source = "a failed node"', 'source = ""', "the size of the reserve is explained"),
    ('why_this_many = "five seeds of two models"', "", "why 10 and not fewer"),
    ("person_days = 20", "person_days = 21", "the plan takes 21 working days, the people have 20"),
    ("share = 0.5", "share = 50", "a share of 50"),
    ('must_say = ["one run"]', "must_say = []", "what title and summary must keep"),
    ('[[people.time]]\nname = "Ada Lovelace"', '[[people.time]]\nname = "Grace Hopper"', "whose time is counted, is on"),
    ('on_application = ["Ada Lovelace"]', "on_application = []", "somebody is on the application"),
    ("each = 2.0", "each = 4.0", "do not hold 4"),
])
def test_a_wrong_sheet_is_refused(tmp_path: Path, old: str, new: str, said: str) -> None:
    failures = run(tmp_path, changed(SHEET, old, new)).failures
    assert any(said in f for f in failures), failures


@pytest.mark.parametrize(("old", "new", "said"), [
    ('unit = "USD"', "", "the sheet, request, number 2 lacks unit"),
    ("limit = 300", 'limit = "300"', "limit is '300' and has to be of type int"),
    ('basis = "planning"', 'basis = "plan"', "has to be one of: measured, published, calculated, planning, reserve"),
    ("form_read_on = 2029-12-01", 'form_read_on = "1 Dec"', "a date without quotes"),
    ("months = 2", "month = 2", "unknown keys: month"),
    ("16:00:00Z", "16:00:00", "has no zone"),
])
def test_a_sheet_that_cannot_be_read_says_what_is_wanted(tmp_path: Path, old: str, new: str, said: str) -> None:
    with pytest.raises(checker.SheetError, match=checker.re.escape(said)):
        run(tmp_path, changed(SHEET, old, new))


@pytest.mark.parametrize(("added", "said"), [
    ("Team: [to be\nfilled in].", "a bracketed note"),
    ("We ask for {hours}.", "a bracketed note"),
    ("<!-- 1,177 of 1,200 -->", "a hidden comment"),
    ("Two people (suggested).", "a note to ourselves"),
    ("Steps 1 to 6 of the draft.", "a text the assessor does not have"),
    ("The code is at github.com/x/y.", "a web address"),
    ("We tried it on our own shared node.", "a machine called ours"),
    ("It ran on our A100.", "a machine called ours"),
    ("Hopper helps.", "Grace Hopper is named (Hopper) and is not on this application"),
    ("GRACE HOPPER helps.", "is not on this application"),
])
def test_a_text_not_ready_to_send_is_refused(tmp_path: Path, added: str, said: str) -> None:
    failures = run(tmp_path, form=changed(FORM, "The reserve is 5.", f"The reserve is 5.\n{added}")).failures
    assert any(said in f for f in failures), failures


@pytest.mark.parametrize(("old", "new", "said"), [
    ("One run takes", "Our zebra takes", "'zebra', which a stranger"),
    ("One run takes", "A job takes", "has lost 'one run'"),
    ("We draft forecasts", "We draft DPRF forecasts", "'DPRF', which a stranger"),
    ("| Speed tests |", "| Speed tests. They need two nodes |", "more than one sentence"),
])
def test_a_text_that_a_stranger_cannot_follow_is_refused(tmp_path: Path, old: str, new: str, said: str) -> None:
    failures = run(tmp_path, form=changed(FORM, old, new)).failures
    assert any(said.lower() in f.lower() for f in failures), failures


@pytest.mark.parametrize(("old", "new", "said"), [
    ("DataSim, our simulator", "DataSim", "'DataSim' is explained where it first comes"),
    ("DataSim, our simulator (https://example.org/datasim).", "DataSim, our simulator.", "gives the link of 'DataSim'"),
    ("DataSim is fast.", "DataSim and OtherSim are fast.", "the name 'OtherSim'"),
    ("DataSim is fast.", "Zebra is fast.", "the name 'Zebra'"),
])
def test_a_name_that_nothing_explains_is_refused_in_every_field(tmp_path: Path, old: str, new: str, said: str) -> None:
    failures = run(tmp_path, form=changed(FORM, old, new)).failures
    assert any(said in f for f in failures), failures


def test_our_software_needs_a_link_in_the_sheet(tmp_path: Path) -> None:
    failures = run(tmp_path, changed(SHEET, 'link = "https://example.org/datasim"\n', "")).failures
    assert any("'DataSim' is ours" in f for f in failures), failures


@pytest.mark.parametrize(("verdict", "passes"), [
    ("Unexplained: none\nDoubtful: none\nVerdict: CLEAR", True), ("Unexplained: none\nDoubtful: none\nVerdict: NOT CLEAR", False),
    ("Unexplained: DataSim\nDoubtful: none\nVerdict: CLEAR", False), ("Unexplained: none\nDoubtful: 'our node'\nVerdict: CLEAR", False),
    (None, False)])
def test_the_final_check_needs_a_stranger_who_found_the_text_clear(
        tmp_path: Path, verdict: str | None, passes: bool) -> None:
    if verdict:
        (tmp_path / "read.md").write_text(f"1. A speed test.\n\n{verdict}\n")
    sheet = changed(SHEET, 'read_first = ["Scope"]', 'read_first = ["Scope"]\nfirst_glance = "read.md"')
    failures = run(tmp_path, sheet=sheet, final=True).failures
    assert any("stranger" in f for f in failures) is not passes


def test_a_person_may_be_named_with_a_reason(tmp_path: Path) -> None:
    entry = '[[people.named]]\nname = "Grace Hopper"\nwhy = "leads the project the form asks about"\n'
    form = changed(FORM, "The reserve is 5.", "The reserve is 5. Hopper leads the other project.")
    assert run(tmp_path, SHEET.replace("[[people.time]]", entry + "[[people.time]]"), form).failures == []


@pytest.mark.parametrize(("find", "claim", "proven"), [
    ("wall 191.9 ms", "0.2 s for one example", True),  # rounded, and in another unit
    ("wall 191.9 ms", "0.3 s for one example", False),
    ("191.9", "191.9 ms", False),  # a number alone says nothing about what it measures
    ("wall 200 ms", "0.2 s", False),  # not the words of the file
])
def test_a_source_has_to_hold_the_words_and_the_number(tmp_path: Path, find: str, claim: str, proven: bool) -> None:
    (tmp_path / "log.txt").write_text("run 7:   wall\n191.9 ms")
    why = checker.unproven(checker.Basis.MEASURED, str(tmp_path / "log.txt"), find, claim)
    assert (why is None) is proven


def test_facts_are_checked_with_the_application_and_evidence_holds_no_people(tmp_path: Path) -> None:
    assert any("do not hold 7.3" in f for f in run(tmp_path, facts=changed(FACTS, "7.2 s", "7.3 s")).failures)
    run(tmp_path)
    facts = (tmp_path / "facts.md").read_text()
    report = checker.Report()
    checker.check_facts(facts.replace("| 7.2 s |", "| 7.3 s |").replace("| 1 Jan |\n| Memory", "| |\n| Memory"), report)
    assert any("lacks Date" in f for f in report.failures)
    assert any("not looked up here: Memory (1 Jan)" in line for line in report.lines)
    assert "7.2 s" in checker.evidence(facts)
    assert "Lovelace" not in checker.evidence(facts)
    with pytest.raises(checker.SheetError, match="inside a cell"):
        checker.check_facts(facts.replace("7.2 s", "7.2 | s"), report)


def test_the_template_has_the_keys_the_checker_reads() -> None:
    template = checker.tomllib.loads((SKILL / "templates/application.toml").read_text())
    assert checker.record(checker.Sheet, template, "the template")

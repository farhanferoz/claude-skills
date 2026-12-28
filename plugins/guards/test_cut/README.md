# test_cut

Cuts back a project's test suite from what the tests reach, not from their names. It lists who still uses each module, measures which branches each test reaches, proposes what can go, shows that as one table, and only then cuts, in a worktree.

## The command

```bash
python3 test_cut.py PROJECT STEP [ARGS]
```

| Step | What it does |
|---|---|
| `measure [WORKTREE]` | One coverage pass with a context per test, in pieces; into `<out>/before`, or `<out>/after` for a worktree. Unrun tests are run again in smaller pieces. |
| `table` | Verdict for every test function (public, finished work, repeat, near repeat, needed, no line seen), `<out>/table.md`, `verdict.csv`, `dead_modules.txt`. |
| `parts` | Splits the tests to be judged into parts for readers, who write `<out>/decisions/<part>.csv` following `reader_brief.md`. |
| `cut WORKTREE [PART...]` | Deletes the tests decided `delete`, tidies, stages, prints the new limit. Works only in a linked worktree with no unstaged test change; commits nothing. |
| `compare` | Branches of live code that the kept tests no longer reach (needs `measure WORKTREE` first). |

Where a long command has to go through a scheduler (a shared GPU machine under slurm, say), submit `measure` as a job: processors only.

## Settings

One `[projects.<name>]` block in `~/.claude/config/test_cut.toml` (start from `projects.example.toml`); `TEST_CUT_SETTINGS=<file>` uses another file. `repo`, `out`, `source` and `entries` are required.

- What is judged: `source` (folders, and programs in the top folder such as `main.py`), `tests`, `import_roots`.
- Who counts as a user of a module: `entries` (live programs), `also_search` (notes, other projects), `skip`, `search_suffixes`, `program_bytes`.
- How tests run: `python` (pytest-cov and coverage must be built for its version; `measure` says so before it starts), `pytest_args`, `env`, `jobs`, `piece_seconds`, `piece_timeout`, `piece_tests`, `rounds`, `ruff`, `format` (the project's own formatter, if it is not plain `ruff format`).
- What the table says: `areas`, `near`, `keep_share`, `readers`, `public` (a git ref holding another repository's tests, never touched), `finished` (finished work named by hand, each with `why` and `tests` patterns).

## What a person has to judge

- **The owner says yes to the table before any test goes.** `parts` and `cut` come after that yes.
- **Repeats are candidates, not verdicts.** Coverage says a test reaches nothing new, not that it checks nothing new. In the first project cut this way about a quarter of the repeats stayed, because they check an answer that would go wrong silently.
- **Child processes are measured when they run the project's own Python** (`child_processes.py`, a pytest plugin: each child reads a settings file that names the test that started it). A child started with another Python, with an emptied environment, or killed before it ends leaves no lines. `verdict.csv` names the program of every such test, and the table counts those among the repeats: open the program before cutting them. A test with one measured and one lost child is not named.
- **Unused modules are only listed** (`dead_modules.txt`); `cut` removes tests, not modules. A user that the settings do not name hides there.
- **A program run by hand** is never called finished automatically; name it under `finished` if it is.
- **Red tests** in the pass are counted in the table; settle them before reading their coverage. Run them first with the project's own command: a test that reads the machine it runs on (its slurm job, say) can be red in the pass alone.

## Self-test

```bash
bash test_cut.selftest.sh
```

It builds a small repository in a temporary folder with an unused module and its test, a repeated test, and a test that alone reaches a branch, and runs the steps on it.

## Built on

`count` and `held` of `../hooks/test_growth_check.py` (the commit guard that holds the limit this tool lowers), pytest-cov with branch contexts, and ruff for tidying. The coverage core is set to `ctrace`: the default on Python 3.14 lost the per-test contexts.

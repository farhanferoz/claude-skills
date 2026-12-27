---
name: merge-and-tag
description: How a finished branch reaches main, when a commit gets a tag, and what is tidied afterwards; the same in every project. Use before `gh pr merge`, before `git tag`, when a close or the session start names a branch that waits too long, and when old branches or worktrees are to be cleared.
---

# Merge, tag, tidy

1. **One topic, one short branch**, merged when it works. Unfinished work that must land is merged switched off. A worker starts from its session's branch, not from main.
2. **Before the merge:** the project's own checks pass. Code that can change results is run old against new on the same small set-up, read by somebody who did not write it.
3. **Merge with a merge commit** (`gh pr merge <n> --merge`), so that results keep the commits that made them; a repository that others own keeps its own custom. Then delete the branch, here and on GitHub, and remove its folder.
4. **Before a folder goes:** `git worktree remove` deletes git-ignored files without a word. Look with `git status --short --ignored`. A folder that a queued job reads stays until the job has ended; so does the commit the main folder stands on.
5. **Tag a commit** when a result measured on it is quoted, or when somebody else starts from it: `<line>-<date or number>` (`rbc-1.0`, `arfc-2026-12-27`, a second one that day `arfc-2026-12-27-2`). Annotated; the message says what changed in the results. The note names the tag. A tag is never moved or reused: a mistake gets a new name. Release tags (`v1.2.0`) stay as the project has them. CHANGELOG.md gets a line only where there is one.
6. **Closed work that is not merged:** `git tag -a archive/<branch> <branch> -m '<what it holds>'`, then delete the branch.
7. **Push tags and branches only to a private repository that we administer.** In a public one, one that others administer, or without a remote, the local tag is enough; what goes out there is the owner's word. Never touch a colleague's branch.

## A branch that waits
A close (`/checkpoint --final`) refuses each unmerged branch whose first commit was written over 7 days ago, by itself: merge it, archive it (6), or keep it with a reason and an end date of at most 31 days: `python3 ~/.claude/scripts/end_of_work_audit.py --keep <branch> --until <YYYY-MM-DD> --why '<what it waits for>'`. The main session answers for the branch its folder stands on, for every branch its RESUME names, and for all that no side session's `RESUME.<slot>.md` names.

Finished branches older than 7 days go by themselves, weekly (`~/.claude/scripts/branch_tidy.py`; without `--apply` it only says what it would do). Restore one: its line in `~/.local/state/branch-tidy/removed.tsv`, then `git branch <branch> <commit>`.

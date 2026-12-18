---
name: research-plan
description: >-
  Write a research or paper plan that collaborators can act on, check it mechanically and with one cold read before
  the reviewer sees it, build a professional PDF, and post it to a shared Notion workspace. Use when asked to write,
  rewrite or review a project plan, a paper map or a study plan shared with a collaborator; when a plan keeps going
  round review ("too verbose", "not self-explanatory", "what does this number mean"); or when posting a plan or
  note to a shared workspace. NOT for a long multi-strand programme plan (programme-plan), an execution plan for
  code (writing-plans), or a results report (research-report).

---

# Research plan

A plan for collaborators fails in one way: the writer knows what every cell means and the reader does not. One plan
took ten review rounds in two hours, and nearly every round repeated an earlier comment: a number with no "of
what", a label nobody outside the conversation could decode, a verdict its caveat undid, a structure with no order.
The fix is the research-report pattern: rules a script can decide stop the build; the rest go to one fresh reader;
the reviewer sees the plan only after both. Every rule and its reason: `references/plan-rules.md`.

## The loop

Copy this checklist and track it:

- [ ] 0. **Set up.** Copy `assets/plan.config.example.yaml` beside the plan as `plan.config.yaml`: the people who
  may own work, the phrases to avoid, the verdict labels. Read `references/plan-rules.md`. If the plan will be
  posted, read `references/posting.md` and the workspace's agreed practice before drafting.
- [ ] 1. **Gather before writing.** Every result the plan states, read from its source table by a script, never
  from memory or an earlier draft (rule 7). The report sections and existing diagrams to link. Each cost measured,
  or marked as an estimate. Gaps the reviewer has named.
- [ ] 2. **Draft into `assets/plan_template.md`'s order** (rule 11). Crisp is not shorthand: define each term once
  in Words used, give each item an id and a row, write verdicts as plain judgements, keep numbers out of table
  cells. Follow the project's writing standard for prose, and apply your prose-style skill, if you have one, to every sentence and
  table cell before the first build.
- [ ] 3. **Build:** `bash scripts/build_plan.sh <plan.md> <out.pdf> [attached file names]`. The build stops on any
  rule a script can decide, naming each problem and its remedy. Fix the text; never relax the config to pass.
- [ ] 4. **Read every rendered page** (rule 22): headings, tables whole on their page, maths, figure text.
- [ ] 5. **Cold read, before the reviewer sees it** (rule 24): a fresh subagent with `references/cold-reader-prompt.md`,
  given the PDF and `.plan_review/<plan>.numbers.md`, writing to `.plan_review/coldread_<n>.md`. Fix every blocker
  and rebuild. One read per version; a second only after the first read's blockers are fixed.
- [ ] 6. **Hand over:** full paths, PDF first, and what changed. For each review comment, fix the
  instance and, in the same turn, add its class to `references/plan-rules.md`, and to `assets/plan_check.lua` with
  a fixture in `scripts/selftest.sh` when a script can decide it.
- [ ] 7. **Post only on the reviewer's go,** following `references/posting.md`.

## What the build checks

`assets/plan_check.lua` runs inside the PDF build after the sharing filter (`../research-report/assets/share_note.lua`,
which drops Internal sources and refuses private links). It changes nothing in the document; it refuses:

| Rule | Refuses |
|---|---|
| `multiple-in-cell` | a multiple (59×, 2.2x, 3 times) in a table cell |
| `glyph`, `symbol-cell` | ticks, crosses and other symbols standing in for words; a cell with no word |
| `blank-first-cell` | a table row whose first cell is empty |
| `verdict` | "works", "helps" or "fixes" with a caveat that undoes it; a label outside the config's list |
| `who` | a name outside the config's list in a Who column |
| `undefined-id` | an item id (A1, N2) used but never defined by a table row, bold run-in or heading |
| `unlinked-reference` | Figure N, Table N or Appendix X named without a link |
| `banned-phrase` | a phrase from the config, with what to say instead |
| `sections` | the required sections missing or out of order |
| `lessons` | more lessons than the config's `max-lessons`, or the reference plan's count; with neither, not checked (logged) |
| `density` | a paragraph, list item or table cell longer than the longest of its kind in the reference plan the reviewer approved (config `reference`); the lesson count above the reference's (or `max-lessons`). Length itself is never judged: a plan with more items may be longer |

It also writes every number with its sentence to `.plan_review/<plan>.numbers.md`, for the cold read. Proof that
each rule can fail: `bash scripts/selftest.sh` (every rule has a fixture from a real review comment).

## Placement

The skill sits beside research-report and reuses its LaTeX template, table filters and sharing filter, so a plan
looks like the team's reports. The plan, its config and `.plan_review/` live with the plan; keep a config that
names people out of public repositories. Before/after pairs: `references/examples.md`.

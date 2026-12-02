---
name: explainer-page
description: >-
  Procedure for building or revising an explainer page (a "demo"): an interactive HTML page that teaches how a model
  or method works, section by section, with equations, toy examples, sliders and measured results, for the owner's
  own understanding. Use when asked to make a walkthrough, demo, explainer or visual explanation of a model, a loss,
  a covariance form or an algorithm; when the owner asks questions while reading one; and before any rewrite of one.
  Built from the covariance-forms explainer (26-30 Nov 2026): owner corrections in four classes, text volume,
  missing mechanism, unexplained links between panels, and figures unfaithful to what they name. Use figure-workflow
  for each figure's own rules.
---

# Explainer page

An explainer page fails in five ways, all seen in use: it is drawn before the owner's objectives are listed and agreed
(the page looks like an approved one and answers none of them), sections grow into paragraphs, a section shows a
result without the mechanism behind it, a panel built from another panel is drawn with no visible link, and a figure
or sentence misstates what it names (a special case shown as the general model, a claim the numbers do not bear). Each
rule below exists because the owner had to ask; the evidence, with quotes and times, is in `references/rules.md`.
Each figure also follows the figure-workflow skill (legend per panel, every mark in it, message first).

## The loop

Copy this checklist and track it:

- [ ] 0. **Record the request** in the project's work list, and open a fix list file beside the page
  (`<page>_fix_list.md`). Every owner question about the page goes there the moment it is asked, with the section,
  the time from the clock (`date -u`) and the answer.
- [ ] 0b. **Objectives table, agreed before any drawing.** List everything the owner asked the page to do, from
  their own messages (read the transcript, not memory), one row each, in the agreement file beside the page: number,
  objective, their quoted words, the section that meets it (or `not shown: <reason>`), and the picture planned for it.
  Send the table, then record their acceptance, quoted with its time. Before planning a picture, check in the stored
  files that its data exist for the toy and setting named: a joined table can hide an older run that has them.
  The style of an approved page is not its content: what it explained was agreed first, term by term.
- [ ] 1. **Agree each section's message in writing**, the one claim the section makes, before drawing, and again for every section
  added later. "Shall I add a section?" answered "y" is not an agreed message: write the sentence and ask. Where a
  section compares arms (two forms, two settings), write down too what each arm is in general and what the page sets
  it to (a parameter at 0 is a special case, said on the page), where each arm is at its best, and what the opening
  view of every slider shows (`references/rules.md`, rule 17).
- [ ] 2. **Sketch, then one section, enforced by the build.** Send a rough picture of the section (text is enough) and
  record the owner's acceptance of it. The builder calls `check_agreement` before drawing (below): it refuses a page
  whose objectives are not accepted, a section without an accepted sketch, and a second section until the one before
  it was accepted in the owner's own words. A complaint is an answer to the section's message, not an acceptance, and never makes an earlier
  agreed step obsolete. If the owner is away, build the one section and stop.
- [ ] 3. **Write each section in the template** (below). The mechanism comes before any measured result.
- [ ] 4. **Build with the checks on**, into a draft folder: `check_defined` (every symbol, curve, mark and axis letter is
  defined, and used), numbers read from result files, the parts adding back where a sum is shown,
  code citations found at build time, and `assets/explainer_budget.py`'s density check against the reference, printing the whole page's
  word table at every build. Every claim the prose makes about the page's numbers (a comparison, a best-at, a sum
  and its parts, a law) is computed and asserted by the build, so the build refuses when it stops holding. Break it
  once on a new page and see the build refuse it.
- [ ] 5. **Render and look at the whole page** after every change, at both slider ends, every section, not only the
  one changed (headless Chromium; `references/rules.md`, rule 14).
- [ ] 6. **Independent cold read of every version the owner will see**: a fresh agent with
  `references/cold-reader-prompt.md`, the rendered crops and the fix list. Fix every point it raises, "minor" ones too,
  at its cause (a result without its cause on the page is explained or cut, never relabelled). After a blocker the
  fixed version is read again; a small fix only is listed in the report (owner, 2 Dec 2026: "if the changes are minor or
  simple enough then why do we need a fresh read?"). `assets/explainer_publish.py DRAFT SERVED REPORT` is the only way into the folder the owner views.
- [ ] 7. **Hand over**: the objectives table with the section that meets each, the page's full path, the word table, what changed, and what the cold read found.
- [ ] 8. **Owner's questions while reading**: answer in chat, the answer first, log the question to the fix list, and
  put the answer into the page (two plain sentences beside the figure, a worked number, a visual link). Batch the
  fixes if the owner asks for one pass after all questions. An answer given only in chat is not done.
- [ ] 9. **Dependencies**: the page's README lists the decisions and result files it depends on; when one changes,
  re-check the sections that use it the same day.

## The section template

| Slot | What it holds | Density held to the reference |
|---|---|---|
| Heading | the question the section answers | |
| Lead | what the section shows and where to look, nothing else | its longest paragraph |
| Equation | the formula as the code builds it, with the code's location found at build time | maths not counted |
| Symbols | folded (`<details>`), each entry the symbol's meaning only, every symbol and every toy quantity (input, slider, bump) defined at first use | its longest table cell, each entry |
| Mechanism panel | the smallest toy case in the order the code computes, one worked number a reader can check by hand from formulas on the page, and a check that adds back | |
| Measured panels | only after the mechanism, each quantity drawn once on the page; each with a caption saying what is drawn and what the slider moves, over what range, nothing else | its longest paragraph, each caption |
| Links between panels | where a panel is built from another, the link is drawn: shared colours per component, a decomposition that adds up, hover arithmetic | |
| Takeaway | the one thing to keep | its longest paragraph |

Notation: a symbol names one object. A function name is never a vector (write c_k with entries
(c_k)_i = √(2/n) cos(2πki/n), never cos_k), and a reviewer's renaming is checked against the mathematics before it is
applied.

## Using the agreement check

`assets/explainer_agreement.py` holds `Agreement.load(path)`, `check_agreement(sections, agreement)` and
`agreement_table(sections, agreement)`. The file's two tables ("Objectives", "Accepted by the owner") are described in
the module. The builder prints `agreement_table` at every build, so every sentence recorded as the owner's is shown
back to them; the check cannot tell whether a quoted sentence was really said. A refusal is answered by asking the
owner, never by editing the file to pass. Tests: `python3 -m pytest scripts/test_explainer_agreement.py -q`.

## Using the definition check and publishing

`assets/explainer_defined.py` holds `check_defined(title, blocks, words, names, axes, marks)`: the section's equations
as TeX lines, its figures' trace names and axis titles, and `marks`, the printed list of what each drawn thing is. It
cannot judge whether a definition is clear; the reader does. The builder calls `check_draft(out)` of
`assets/explainer_publish.py` first, so it cannot write into the owner's folder. Tests: `scripts/test_explainer_defined.py`,
`scripts/test_explainer_publish.py`.

## Using the density check

There are no typed word limits: a page may have more sections, symbols and figures. What it may not be is denser
than a document the owner approved (the reference): no lead, caption, takeaway or block of extra text longer than
the reference's longest paragraph, and no symbol entry longer than its longest table cell. The reference is a
setting of the builder (a CLI flag or a named setting, never typed into the check); until the owner approves an
explainer page, the project's approved plan serves, and an approved page then becomes the reference for the next.

`assets/explainer_budget.py` holds `Budget.from_reference(path)`, `Section`, `check_page(sections, budget)` and
`word_table(sections, budget)`. The reference is measured by `density.lua` (research-report plugin,
research-plan/assets), the measure the plan checker uses, run through pandoc. With no reference the table says so
and nothing is refused. Tests: `python3 -m pytest scripts/test_explainer_budget.py -q` (seconds, needs pandoc).

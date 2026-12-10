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
rule below exists because the owner had to ask, or (rules 22 to 29) because published practice and the owner's own
words agree; the evidence, with quotes and times, is in `references/rules.md`.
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
  agreed step obsolete. If the owner is away, build the one section and stop, unless their own words hand the review
  of this page's parts to an independent adjudicator: then each section waits for that review's `ship` instead, until
  the time the owner set, and none of it is their acceptance (rule 30).
- [ ] 3. **Write each section in the template** (below). The mechanism comes before any measured result.
- [ ] 4. **Build with the checks on**, into a draft folder: `check_defined` (every symbol, curve, mark and axis letter is
  defined, and used), numbers read from result files, the parts adding back where a sum is shown,
  code citations found at build time, and `assets/explainer_budget.py`'s written-page check against the standard the owner named
  (slots, density, runs, writing style), printing the whole page's word table at every build. Every claim the prose makes about the page's numbers (a comparison, a best-at, a sum
  and its parts, a law) is computed and asserted by the build, so the build refuses when it stops holding. The
  assertions run at every slider stop, not only the opening one: no stop shows a missing or non-finite value, and a
  panel the caption does not say the slider moves is identical at every stop (rule 23). A worked number or curve
  comes from the model's own code or its result files; where the page draws a formula, the build evaluates the code
  at the drawn points and asserts they agree to the digits printed, or the page labels the formula an approximation
  beside it (rule 24). Break it once on a new page and see the build refuse it.
- [ ] 5. **Render and look at the whole page** after every change, at the opening view and both slider ends, every
  section, not only the one changed, and once at the narrowest width it will be shown at (a builder setting): nothing
  runs past its box or the page's edge (headless Chromium; `references/rules.md`, rule 14).
- [ ] 6. **Independent cold read of every version the owner will see**: a fresh agent with
  `references/cold-reader-prompt.md`, the rendered crops, the fix list and each section's questions: for each slider,
  what moving it to its other end does, and for each objective the section meets, that objective asked as a question.
  Their answers are written first in `<page>_questions.md` and never given to the reader. A wrong answer, or a
  one-sentence message from the reader that claims something other than the section's agreed message, is a blocker:
  add it to the report as an `[open]` point (rule 22). Fix every point it raises, "minor" ones too,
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
| Equation | the formula as the code builds it, the whole first (y = …) and then each part, with the code's location found at build time | maths not counted |
| Symbols | folded (`<details>`), each entry the symbol's meaning only, every symbol and every toy quantity (input, slider, bump) defined at first use | its longest table cell, each entry |
| Mechanism panel | the smallest case of the page's toy in the order the code computes, one part added per step, each step beside the equation line it evaluates, the steps laid out together (small panels in a row, or a table per stage); a part the readers already know is named in one line, not stepped; one worked number a reader can check by hand from formulas on the page, and a check that adds back as the last step | |
| Measured panels | only after the mechanism, each quantity drawn once on the page; each with a caption saying what is drawn, what each value is averaged over and what is held fixed, and what the slider moves, over what range, nothing else | its longest paragraph, each caption |
| Links between panels | where a panel is built from another, the link is drawn in the opening view: one colour per quantity in its equation term, curve, slider and the word naming it, a decomposition that adds up; hover may add the worked numbers for the case pointed at (a measured mark steps down to the mechanism for that case), never the link itself | |
| Takeaway | the one thing to keep | its longest paragraph |

Notation: a symbol names one object. A function name is never a vector (write c_k with entries
(c_k)_i = √(2/n) cos(2πki/n), never cos_k), and a reviewer's renaming is checked against the mathematics before it is
applied.

Order: the page opens on its toy, drawn and in its complete equations, and later sections work on that toy, so no
equation arrives before a concrete case; inside a section the equation comes before the worked case that demonstrates
it (rule 25). Each section carries its message with nothing moved, hovered or unfolded: hover, folds and animation
add detail, never the message; an animation is a step control the reader drags, every frame computed from stored or
seeded values so dragging back shows the same frame (rule 26).

A sentence about another method, paper or library is checked against the paper's method section or the library's
source before it goes on the page, and cut when it cannot be; papers named on the page are cited at its foot (rule 29).

## Using the agreement check

`assets/explainer_agreement.py` holds `Agreement.load(path)`, `check_agreement(sections, agreement)` and
`agreement_table(sections, agreement)`. The file's tables ("Objectives", "Accepted by the owner", and, only on the
owner's words handing the review over, "Reviewed in the owner's absence") are described in the module. The builder
prints `agreement_table` at every build, so every sentence recorded as the owner's is shown back to them; the check
cannot tell whether a quoted sentence was really said. A refusal is answered by asking the owner, never by editing
the file to pass. A review in the owner's absence is never written into "Accepted by the owner": it clears a section
or sketch only while its report's last `Recommendation:` line names `ship` alone and only until its end, never clears
the objectives, and puts nothing on the page; the handover lists each such section first and asks for the owner's
acceptance. Tests: `python3 -m pytest scripts/test_explainer_agreement.py -q`.

## Using the definition check and publishing

`assets/explainer_defined.py` holds `check_defined(title, blocks, words, names, axes, marks)`: the section's equations
as TeX lines, its figures' trace names and axis titles, and `marks`, the printed list of what each drawn thing is. It
cannot judge whether a definition is clear; the reader does. The builder calls `check_draft(out)` of
`assets/explainer_publish.py` first, so it cannot write into the owner's folder. Tests: `scripts/test_explainer_defined.py`,
`scripts/test_explainer_publish.py`.

## Using the density check

The written page is checked, not only the slot objects the builder fills: the slot objects never see body tables, mechanism
text or plot text, and a check that reads only them passed sections of 478 to 968 words (10 Dec 2026). There are no typed
word limits, and no section-total bar either (the owner: "don't replace those with hard-coded values. They don't work as
well. Every demo is different."). Every threshold is measured from the standard: the page the owner named as the
standard of density, recorded in the agreement file under `## Standard` with their quoted words (10 Dec 2026, verbatim:
"We do not have text wall. But we use text when explanation is required. The demo we did for ARFC, that autocast private
did for ARFC, is a pretty good one. The demo that we did for classification by regression or regression by classification
is a pretty good one. But I think we can do much better.": the check limits density, runs and slots, never the amount of
explanation a section carries)
(`explainer_agreement.standard_page`; the build and the publish refuse when it is absent). A page may have more
sections, symbols and figures; what it may not be is denser than the standard.

`assets/explainer_budget.py` holds `measure_page(html)`, `Standard.from_page(path)`, `check_written(html, standard)` and
`written_table(sections, standard)`. The check reads the rendered HTML, what a reader sees with nothing moved, hovered or
unfolded: it leaves out folds (`<details>`), hidden elements, scripts and maths (MathML, KaTeX's `katex` spans and
anything `aria-hidden`; a `katex-display` is a display equation), and counts prose, table cells and plot
text (titles, annotations, legend names from the Plotly JSON, svg text). It refuses, naming the section and the
block's first words:

1. **Slots.** Every visible prose block sits in a declared slot: the builder sets `data-slot` to one of `lead`, `caption`,
   `step`, `legend`, `takeaway` on the element holding it (h3 to h5 are headings, a slot of their own). At most one lead
   and one takeaway a section, and no more captions than figures, tables and equations.
2. **Density.** No prose block or plot text longer than the standard's longest paragraph, no table cell longer than its
   longest cell, maths excluded.
3. **Runs.** No unbroken run of prose, the words between two shown things, longer than the standard's longest run. Only a
   drawn figure, a non-empty table, a non-empty display equation or a step control (`<input type="range">`) breaks a run;
   inline maths, folds, headings and an empty `<svg>` do not, so a decoy cannot split a wall.
4. **Writing style.** No semicolon in any visible prose block, table cell or plot text (the owner's style rule: "Zero
   semicolons"); maths is not prose.

Section totals are printed by `written_table` at every build (prose, table, plot text and folded words, longest run, blocks
over the paragraph) and never refused. The remedy is the same each time: cut the block to its claim; move numbers to hover
or the section's Numbers and provenance fold; split a wall only where a figure, table or equation shows the next step. The
`explainer_publish.publish(draft, served, report, agreement)` reads the standard from the agreement file (never from a
file the builder writes) and re-runs the check on the draft's `index.html` against it, so a draft whose agreement names
no standard, or that fails the check, is not published.

The older slot objects (`Budget.from_reference`, `Section`, `check_page`, `word_table`) stay for builders that fill
slots from strings; `Budget` measures a Markdown or pandoc-readable reference with `density.lua` (research-report plugin,
research-plan/assets), the measure the plan checker uses, and `Standard.from_page` does the same, with maths removed,
for a non-HTML standard. Tests: `python3 -m pytest scripts/ -q` (seconds; the density.lua tests need pandoc).

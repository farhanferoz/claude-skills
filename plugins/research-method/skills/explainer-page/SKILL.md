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
rule below exists because the owner had to ask, or (rules 22 to 29 and 31) because published practice and the owner's own
words agree; the evidence, with quotes and times, is in `references/rules.md`.
Each figure also follows the figure-workflow skill (legend per panel, every mark in it, message first).

## What a demo is for

The owner, 10 Dec 2026 22:02:45: "Make it attractive, make it easy to understand. First glance look, easy to understand.
Mathematical equations, easy to understand. ... so that we can get our head around". A page that passes every check below
and reads as flat or dense has missed that. These instructions are generic: the setup, the scale and the standard of a demo
are its own ("obviously scale is generic", 22:03:31), and the owner's own part-3 story was an example, never a template.

- One story across the page. Each section answers the question raised by the section before it, joined by therefore or but
  (Case 2017: "this happens, THEREFORE that happens, BUT that happens"). Its heading is that question. The owner's own
  example of such a story, for one page, is quoted in `references/rules.md` row 31. It is an example, never a template or a
  required order.
- First glance. A reader who sees only each section's glance crop (all that stands from its heading down to its first figure, and
  the takeaway, nothing unfolded or moved) can tell the story. Words are added only where explanation is required (owner,
  18:56: "we use text when explanation is required"), and detail is on demand: hover, a step control, a fold of side facts
  (Hohman et al. 2020, "details-on-demand").
- Attractive means clear, not decorated. Nothing goes in that carries no information for the section's message (Mayer 2023,
  coherence: lessons without "seductive details—sentences that gave interesting but irrelevant facts" did better;
  Sanderson: "Avoid pointless animations").
- Organised to be opened, not scrolled. Every section starts closed as its heading, the question and its short answer, and a click opens it;
  sections stand under a few part titles (the problem, the idea, how it works, the result). The closed page is the index, so no table of
  contents stands above it. Build it with `foldable` of `assets/explainer_fold.py`; the publish step refuses a page that does not fold
  (owner, 20 Dec 2026: "it has too much stuff. And an index right at the top. Can we just have collapsed sections?").
- One visual vocabulary for the page: one colour per quantity in figures, equation terms and words, the same mark for the
  same object, figures large enough to read at the narrowest width, equations as short aligned lines with their terms
  coloured as in the figures, a worked case with numbers a reader can check by hand, and no dense table in the opening view.

Sources, each quoted: `references/rules.md`, row 31.

## The loop

Copy this checklist and track it:

- [ ] 0. **Record the request** in the project's work list, and open a fix list file beside the page
  (`<page>_fix_list.md`). Every owner question about the page goes there the moment it is asked, with the section,
  the time from the clock (`date -u`) and the answer.
- [ ] 0b. **Objectives table, agreed before any drawing.** List everything the owner asked the page to do, from
  their own messages (read the transcript, not memory), one row each, in the agreement file beside the page: number,
  objective, their quoted words, the section that meets it (or `not shown: <reason>`), and the picture planned for it.
  Send the table, then record their acceptance, quoted with its time, keyed by the objective numbers their words cover
  (`objectives 12-13`): a section is drawn only when every objective it serves is in an accepted range. Drawing under
  objectives the owner has not accepted needs the owner's own words asking for the page while they are away, recorded as a
  row `objectives <n>-<m>` of "Reviewed in the owner's absence"; those objectives stay NOT ACCEPTED, are printed so at every
  build and in the draft's banner, and are listed first at handover. Before planning a picture, check in the stored
  files that its data exist for the toy and setting named: a joined table can hide an older run that has them.
  The style of an approved page is not its content: what it explained was agreed first, term by term.
- [ ] 1. **Agree each section's message in writing**, the one claim the section makes, before drawing, and again for every section
  added later. The messages go into the agreement file (`## Messages`), and so do the owner's own words on who reads the page (`## Reader`). "Shall I add a section?" answered "y" is not an agreed message: write the sentence and ask.
  Beside them goes one row for each quantity of the page (`## Quantities`): its one name, which is the owner's own word or the field's
  term, its symbol, how it is computed, and the everyday words that must not stand in for it. A reader new to the field is told what the
  term means, never given another word for it. Where a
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
  beside it (rule 24). The draft carries one banner (`draft_banner`: "Draft, not cleared by a reader", then each
  NOT ACCEPTED line of the agreement). Break it once on a new page and see the build refuse it.
- [ ] 5. **Render and look at the whole page** after every change, at the opening view and both slider ends, every
  section, not only the one changed, and once at the narrowest width it will be shown at (a builder setting): nothing
  runs past its box or the page's edge (headless Chromium; `references/rules.md`, rule 14).
- [ ] 5b. **First glance, by the build itself.** The builder's last line is `check_glance` (below). It refuses a figure that stands above its section's
  first equation, or without one, and a word the Quantities table rules out. Then it takes each section's glance crop and refuses while a
  section has no passing read of that very picture. One fresh reader takes all that are left: send the prompt that `figure_read.py dispatch <page>` prints, as it is,
  and add nothing about the reader. For each thing found, cut what the message does not need and name only what is left, or
  put on record why it stays (`keep`). A picture that
  is only the set-up, with the answer in the second one, fails: put the answer first, or make the opening claim no more than it shows.
  After two reads the page goes to the owner with its open questions stated, not to a third reader. A sketch, or another page with a slider
  or a chart, needs the same before the owner sees it: `explainer_glance.py PAGE --message ... --reader ...`.
- [ ] 6. **Independent cold read of what is new, never of the whole page again** (owner, 20 Dec 2026: "A whole page, then this is
  very ridiculous wastage"): `python3 assets/explainer_publish.py --to-read DRAFT SERVED AGREEMENT` prints the sections that
  need one (changed since they were served, or never served and not accepted by the owner). Nothing printed, no reader. For
  those sections only: a fresh agent with
  `references/cold-reader-prompt.md`, the glance crops (given first, alone, where step 5b has not had them read), the rendered crops, the build's word table
  (the written check's measures, printed by `written_table`), the fix list and each section's questions: for each slider,
  what moving it to its other end does, for each quantity it introduces, how that is computed and from what data, and for each
  objective the section meets, that objective asked as a question.
  Their answers are written first in `<page>_questions.md` and never given to the reader. The author, not the script,
  grades the answers. A wrong answer or `cannot tell`, a one-sentence message from the reader, or a `glance` line, that claims something
  other than the section's agreed message, is a blocker: add it to the report as an `[open]` point (rules 22 and 31). Fix every point it raises, "minor" ones too,
  at its cause (a result without its cause on the page is explained or cut, never relabelled). After a blocker the
  fixed version is read again; a small fix only is listed in the report (owner, 2 Dec 2026: "if the changes are minor or
  simple enough then why do we need a fresh read?"). `assets/explainer_publish.py DRAFT SERVED REPORT AGREEMENT` is the only way into the folder the owner views.
- [ ] 7. **Hand over**: the objectives drawn without the owner's acceptance first (their NOT ACCEPTED lines), then the objectives table with the section that meets each, the page's full path, the word table, what changed, and what the cold read found.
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
| Equation | directly under the lead, above every figure: the formula as the code builds it, the whole first (y = …) and then each part, each line with its meaning in words beside it, every symbol and every toy quantity (input, slider, bump) among them, none left to a fold, and the code's location found at build time | maths not counted |
| Mechanism panel | the smallest case of the page's toy in the order the code computes, one part added per step, each step beside the equation line it evaluates, the steps laid out together (small panels in a row, or a table per stage); a part the readers already know is named in one line, not stepped; one worked number a reader can check by hand from formulas on the page, and a check that adds back as the last step | |
| Measured panels | only after the mechanism, each quantity drawn once on the page; each with a caption saying what is drawn, what each value is averaged over and what is held fixed, and what the slider moves, over what range, nothing else | its longest paragraph, each caption |
| Links between panels | where a panel is built from another, the link is drawn in the opening view: one colour per quantity in its equation term, curve, slider and the word naming it, a decomposition that adds up; hover may add the worked numbers for the case pointed at (a measured mark steps down to the mechanism for that case), never the link itself | |
| Takeaway | the one thing to keep | its longest paragraph |

Notation: a symbol names one object, and an object has one symbol. A function name is never a vector (write c_k with entries
(c_k)_i = √(2/n) cos(2πki/n), never cos_k), and a reviewer's renaming is checked against the mathematics before it is
applied.

Order: the page opens on its toy, drawn and in its complete equations, and later sections work on that toy, so no
equation arrives before a concrete case (a section on other data needs a reason the owner agreed); inside a section the
equation comes before the worked case that demonstrates it (rule 25). Each section carries its message with nothing moved, hovered or unfolded: hover, folds and animation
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
the file to pass. An acceptance of objectives is keyed `objectives <n>-<m>` and covers only those numbers; the old key
`objectives` is refused, and a section is refused when an objective it serves is in no accepted range (part 1's sections are
not held by part 3's objectives). A row `objectives <n>-<m>` of the absence table, on the owner's quoted words asking for the
page while they are away, lets the sections that serve those objectives be drawn until its end, accepts nothing, and is
printed first by `agreement_table` (`objectives 15-23: NOT ACCEPTED by the owner`); `Agreement.not_accepted_lines()` hands the
same lines to the draft's banner. A review in the owner's absence is never written into "Accepted by the owner": it clears a section
or sketch only while its report's last `Recommendation:` line names `ship` alone and only until its end, never clears
the objectives, and puts nothing on the page; the handover lists each such section first and asks for the owner's
acceptance. Tests: `python3 -m pytest scripts/test_explainer_agreement.py -q`.

## Using the first-glance check

`assets/explainer_glance.py` holds `check_glance(page, sections, to_read, agreement, width)`: the page as built, its `<h2 id>`s in order, those that
need a reader (id to the agreement file's name for the section: `sections_to_read` of `explainer_publish`, or every section the owner has not
accepted), and the agreement file. It draws the page in a headless Chromium, writes the pictures into `<page>_glance/` beside the page, ties
them to this version of it and raises `GlanceError` with the one command that gets the rest read. A section whose picture did not change keeps
its read. The reads are `figure_read.py`'s (figure-workflow), with the reader described by the owner's words alone: a read made under another
description does not count. Its guard also holds an interactive page that is sent or named to the owner without them. Where `figure_read.py`
is not installed the pictures are taken, and the cold read's `glance` lines stand in. Tests: `scripts/test_explainer_glance.py`.

## Using the definition check and publishing

`assets/explainer_defined.py` holds `check_defined(title, blocks, words, figures, marks)`: the section's equations as TeX
lines, its figure objects (Plotly figures, or their JSON), and `marks`, the printed list of what each drawn thing is. The check
reads the figures' trace names, axis titles and layout shape names itself, so a builder cannot leave one out, and refuses an
unnamed trace or shape. It cannot judge whether a definition is clear; the reader does. `check_page`, called by `check_glance`, reads the
written page for step 5b's order and names, in the sections the owner has not accepted. The builder calls `check_draft(out)` of
`assets/explainer_publish.py` first, so it cannot write into the owner's folder, and writes `draft_banner(agreement.not_accepted_lines())`
at the top of the draft. `publish(draft, served, report, agreement)` refuses a draft without exactly one banner, a section
(`<h2 id>`) with neither the owner's acceptance nor a clearing review in their absence (an adjudication ending
`Recommendation: ship`, before the row's end), a section left at first glance, and a report that lacks, for any section, a `read <id>:` and
an `answer <id>` line (and a `glance <id>:` line where the first-glance check is not installed), or for any item of the fix list beside the agreement (`*fix_list.md`) a `fix <n>: yes|no|outside <section>, <place>`
line, or that answers `no` or `partly`, or `outside` for a section of this draft. It strips the banner from the served copy and only that.
Tests: `scripts/test_explainer_defined.py`, `scripts/test_explainer_publish.py`.

## Using the density check

The written page is checked, not only the slot objects the builder fills: the slot objects never see body tables, mechanism
text or plot text, and a check that reads only them passed sections of 478 to 968 words (10 Dec 2026). There are no typed
word limits, and no section-total bar either (the owner: "don't replace those with hard-coded values. They don't work as
well. Every demo is different."). Every threshold is measured from the standard: the page the owner named as the
standard of density, recorded in the agreement file under `## Standard` with their quoted words (rule 1: the check limits density, runs and slots, never the amount of
explanation a section carries)
(`explainer_agreement.standard_page`; the build and the publish refuse when it is absent). A page may have more
sections, symbols and figures; what it may not be is denser than the standard.

`assets/explainer_budget.py` holds `measure_page(html)`, `Standard.from_page(path)`, `check_written(html, standard)` and
`written_table(sections, standard)`. The check reads the rendered HTML, what a reader sees with nothing moved, hovered or
unfolded: it leaves out folds (`<details>`, measured apart by rule 5), the draft banner (`BANNER_ID`), hidden elements, scripts and maths (MathML, KaTeX's `katex` spans and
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
4. **Writing style.** No semicolon and no sentence that opens with "Because" (the claim first, then its cause)
   in any visible prose block, table cell or plot text (the owner's style rule: "Zero semicolons"); maths is not prose.
5. **Folds.** Each prose block inside a fold, whatever its tag, is held to the standard's longest fold entry (its longest
   paragraph when the standard has no fold), maths excluded. The standard passes its own check.

Section totals are printed by `written_table` at every build (prose, table, plot text and folded words, longest run, blocks
over the paragraph, with the standard's fold entry in its header) and never refused. The remedy is the same each time: cut the block to its claim; move numbers to hover
or the section's Numbers and provenance fold; split a wall only where a figure, table or equation shows the next step. The
`explainer_publish.publish(draft, served, report, agreement)` reads the standard from the agreement file (never from a
file the builder writes) and re-runs the check on the draft's `index.html` against it, so a draft whose agreement names
no standard, or that fails the check, is not published.

The older slot objects (`Budget.from_reference`, `Section`, `check_page`, `word_table`) stay for builders that fill
slots from strings; `Budget` measures a Markdown or pandoc-readable reference with `density.lua` (research-report plugin,
research-plan/assets), the measure the plan checker uses, and `Standard.from_page` does the same, with maths removed,
for a non-HTML standard. Tests: `python3 -m pytest scripts/ -q` (seconds; the density.lua tests need pandoc).

## Left to the reviews

Some standards have no script, on purpose. The author grades the cold read's `answer` lines against `<page>_questions.md`
(the script checks only that each section has them). SVG diagrams and HTML tables are not read by `check_defined`:
cold-read question 4 covers them. A printed number with no build claim passes; the adjudicator recomputes it, because a
mechanical numeral-to-claim check costs more than it buys. Narrow screens: a scripted overflow check (the document's scroll
width at most the window's width at the narrowest width) is deferred because its tool is not verified here; meanwhile the narrow
render of step 5 and cold-read question 14 cover it.

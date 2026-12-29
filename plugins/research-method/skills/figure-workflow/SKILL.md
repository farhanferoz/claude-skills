---
name: figure-workflow
description: >-
  Procedure for making a results figure or interactive figure page that a person
  will review, from agreeing its message to handing over rendered, checked output.
  Use when asked to make, draw, plot, redraw or finalise a figure, a results
  figure, a summary figure, an interactive/HTML figure page, a dashboard of
  results, or an architecture diagram for a study, and when revising one after
  the owner's comments. Built from two days of owner corrections (2026-09-29,
  2026-10-19).
---

# Figure workflow

Every rule below exists because the owner had to ask for it. Sources, with quotes:
the owner's two lessons notes of 2026-09-29 and 2026-10-19, kept in a private research repository (what did not work,
and what did).

## 0. The contract and the cold read (owner 2026-12-09, after two days of figures sent back)

"This has to stop ... We need to fix the process once and for all." Every round of 8-9 Dec had one cause: the
figure was designed at drawing time and judged by its drawer. So a figure reaches the owner only through these
steps, in order, owner present or away:

1. **Look up before designing.** Search the brief, DECISIONS, the plan and earlier notes or GitHub notes for this
   figure's agreed message and design (`grep -rn` the figure's subject). An agreed design is reused, not
   re-invented; an agreed figure list is carried into the deck, so no rebuild drops one silently (9 Dec: the
   latent-versus-ambient figure was redrawn twice in a new design while the brief named the GitHub note's).
2. **Write the contract before drawing:** one-sentence message, taken from the recorded result (the ruling or
   measured number, never the drawing), and its source (ruling, owner's quoted words, brief item). If the owner
   asks for the best case only, the contract says which windows or systems qualify and why, from the data.
3. **Answer the reader's questions on the figure.** Section 0a lists what the owner has had to ask, in two projects,
   again and again. Each one is answered by the figure itself, or the figure is not ready.
4. **One rough figure first.** Draw one, show it, and agree its form before the rest of the set is drawn or
   polished. 18 Dec: four finished figures went out at once, three were rejected, and about a dozen rounds
   followed.
5. **One quick cold read before showing.** A fresh agent, never the drawer, looks at the one image once, says its point,
   and answers yes-or-no questions about what is on it. It reports and does not weigh: of 12 figures that passed on
   18 to 20 December and that the owner then criticised, half had the complaint in the reader's notes as minor. Only then
   is it shown the contract's sentence. PASS: the same point, and nothing found. Each thing found is fixed, or the reason
   it stays is put on record. One read is the rule: the drawer checks the fixes, and the figure goes to the owner with a line on
   what was changed. A second read only where the title, the data or a mark changed, or a number was wrong (29 Dec 2026: of 43 second
   reads 7 found something new). Never a third.
   Where `figure_read.py` is installed (`hooks/lib/`, settings and questions in `config/figure_read.toml`), it writes the
   brief and keeps the record, and the guard refuses to send a figure with anything left open: `message`, then `dispatch`, which prints the
   prompt to send, then the reader, then `keep` with a reason for what should stay: a second reader, where there is one, says whether each thing found is gone or its reason holds, and what is still wrong keeps the figure back. `order FOLDER NAME ...` records the page's order, so that a reader sees first what the page
   shows before the figure. The brief describes the reader, in the owner's words where they gave them: add nothing about what the reader knows. When the owner criticises a figure that passed, sharpen the question that
   should have caught it, in general words, and replace rather than add.
   In autocast the deck builder enforces the same for decks (`contracts:` in the deck spec).
6. **One figure at a time with the owner.** Record their words on it (`figure_read.py comment`), so that its next
   reader checks that the fault is gone, and their acceptance (`accept`, their whole message, looked up in what they
   typed after they were shown it) before the next figure goes out. **No note is posted with a new figure they have not
   accepted**: `publish_issue.py` refuses it, owner present or away (22 Dec: 14 figures that had failed their reads were
   posted unseen, each with a reason by the session that drew it).
   An accepted figure stays accepted through changes of wording: no new read, no new showing, until the owner asks for a
   change or its message changes. They meet it again in the finished page or deck. The main session does not open a
   figure with Read either, since it shows on their screen: a worker looks and reports in words. 20 Dec: relabelled
   figures went back to the owner again and again ("The figures I've seen before").

**A comment is about the rule it breaks, not the mark or the figure it was made on.** Say the rule, mend it in every panel
and every figure of the set, and say so ("the noise level is now on all four"). 18 Dec: the noise level, the problem names and the
baseline were each fixed on one figure and had to be asked for again on the others.

## 0a. The questions the owner keeps asking

Taken from the owner's messages in the transcripts of two projects (November and December 2026). Drawer and cold reader
both go through it.

| The owner asked | So the figure |
|---|---|
| "What is this line / bar / dot?" "Why is it not aligned?" | names every mark on its face; no joining lines, shifted marks or arrows that mean nothing |
| "The dots are confusing" (twice, two projects) | shows the average with its standard error; single data sets stay in the CSV |
| "What is distance from the true distribution?" "x times better ... ridiculous" "share of the signal, is that easy to understand?" | uses a quantity the reader can picture, in its own units or as % of a named baseline; a derived score goes in the text with its formula |
| "Needs some baseline so that we can understand where these models stand" | draws the rival everyone knows as the reference line, with its own error range |
| "What level of noise?" "What problem is this?" | states the conditions in words and numbers ("very noisy data, noise 7.15 x signal"), and shows the two extremes side by side when the answer depends on them |
| "Why 1 only? Can we show a panel?" "missing numbers" | covers every case, or says on its face which are absent and why |
| "What is the verdict?" "One glance, no idea" | has the verdict as its title, true in every panel, else the title says where it holds |
| "Do you actually look at the figure?" | is written only by a save function that refuses overlapping, cut-off or too-small text |

**The forms the owner accepted in the end, so start there:** a row per problem, a mark per model with its
standard error, one baseline line at 100, two panels for the two extreme conditions; or two curves per panel with the two points that
matter named on them. Names, condition words and one colour per model live in one shared settings file, and the
drawing functions in the project's figure library. automl: `automl_package/experiments/figures/layout.py`
(`finish`, `dot_rows`, `problem_grid`, `check_text`) and `house.yaml`.

## 0b. A small network, or several beside each other: the test from the drawing alone

24 Dec 2026, twelve models drawn as blocks of nodes with letters: "impossible for me to understand. It is my idea, but from a diagram, I have no
clue"; two different models had the same drawing. Before such a figure goes on, a fresh reader gets the picture WITHOUT caption, title of the
note or text, and answers:

1. Which nodes does a row of the first kind use, which a row of the second?
2. What is shared, and what does each kind have to itself?
3. Which rows train which part, and in what order?
4. What differs from the model beside it?

One wrong answer, or one "it does not say": redraw. What passed: two nodes; one row of each kind; the weight written on its line, the same number
in the same colour where it is the same weight; everything equal between two models but the one difference; a strip under each network with who
trains what. `study_figures` draws these from a description (`Link.words`, `Link.used`, `Network.training`) and refuses two networks that differ only
in colour or small print. The plainest drawing that passes wins.

## 1. Before drawing

1. **Inventory.** If the figure compares models or arms, first give a table: name, one-sentence
   description, include yes/no with a reason. The owner decides inclusion item by item.
2. **Names.** Short names that describe the thing, one scheme across all families, the
   distinguishing parameter in brackets ("Lead-conditioned (first block, retrained)"). Never
   rename an established term once agreed.
3. **Message first.** State the one thing a reader should see at first glance and get it agreed.
   If you cannot state it, the figure is not ready to design.
4. **Coverage.** Every case the study covers is on the figure, or its absence is stated. Build all
   cases before claiming a headline: a message true on two setups can flip on the third.
5. **One case first.** Build one case (one setup, one panel set), have it reviewed, then generate
   the rest.

## 2. Design rules

**Every panel earns its place (owner 2026-10-19, one figure round; check each item before showing a figure).**
- Each panel adds information no other panel shows (two near-identical panels: drop one) and links to a
  measured result; a measure that explains nothing measured is dropped (figure 3: "Is it good? Is it bad? I
  have no idea"). Expected behaviour is one sentence of text, not a figure.
- Each panel carries the reference that says good or bad: a target line (spread / error = 1), the simulator
  floor, the twin, the true one-step change. The figure the owner called "a very good test" was exactly that.
- One question per figure: panels that are "not related at all" become two figures.
- One quantity per panel, one y scale: never twin axes.
- One quantity, one scale everywhere it appears (not linear in one figure and log in another); a ratio the
  text states must be visible as that ratio on the axis.
- One view per quantity: continuous against wavenumber, not bands of the same curve as well.
- Main figure = the main models only, one colour and one line each, colours fixed across every figure;
  variants (grey runs) get their own diagnostics figure with one question. Even density: not "sometimes too
  sparse, sometimes too busy".
- Cost = time per forecast step, as bars, machine / precision / batch on the panel's face; no operation counts.
- Accuracy across models: shared model rows, dot + 95% interval, never a grid of scatters.
- Every system a model has: draw what exists, mark absent or unpublished cells; never leave one out silently.
- Every colour map has a colour bar with units. No empty panel or slide.
- A figure is explained to the owner in a few short lines, one block at a time, not paragraphs.
- Measures dropped from a figure stay in the comparison table; dropping is proposed to the owner, never silent.

- **Architecture figures are pictures, not words** (owner 2026-10-18, "surely we can do better than that ...
  here it's just words"; the redraw: "much better fig ... follow this in future too"). Draw what happens to a real
  input: a real data snapshot (channels as stacked layers); the grid with its tokens (every point, or the patch grid
  with one patch pulled out and enlarged); each token as a bar of one cell per number, coloured by the data's values
  in the order the code flattens them; totals on one scale across models; codecs as volumes (face = spatial size,
  depth = channels; frozen hatched); a shared network as one shared box. Labels a few words each; every size
  measured from the run's config. autocast: `autocast.utils.architecture_picture.ArchitecturePicture` does this.
- **Realisations before summaries.** Show raw runs from one start against steps before any
  aggregate.
- **Each panel says what it aggregates over** (runs, starts, sites, seeds). A single run is a
  line; a matrix needs an ensemble.
- **Same axis = same quantity.** Before putting two lines on one axis, or plotting against a
  derived axis, check the quantity is a function of that axis alone.
- **Paired measures sit side by side** on a shared axis, never behind a tab or toggle. Which measures
  get a panel follows the message (above); the rest stay in the table. (2026-09-29 said every measure gets
  a panel; 2026-10-19 trimmed figure 1 to three panels on the owner's word.)
- **Every mark type in the legend** (bars, whiskers, circles, stars, dashed lines).
- **Nothing drawn where nothing was measured, by one rule in every panel.** Print the places of the values of every panel before
  choosing the axis. A line never runs over a gap in them; the way out (another start of the curves, an axis, a missing value
  scored) is taken in all panels alike, never dots or an opening in the ones with the gap. A curve with many values is a thin
  line without dots. A stretch squeezed into an upright line at the falling end, or a few first values stretched into straight
  pieces, means the wrong axis: look at both ends. A curve that still rises where it stops is marked as such. (24 Dec 2026: one figure
  took three rounds, each of which mended one panel or one mark.)
- **It can be seen, or it is not drawn.** No faded picture, no almost white map, no box with "almost none" in it: what is left
  out is a plain grey box, what is nearly nothing is a number (24 Dec 2026). Before a picture is chosen for a quantity, look at its smallest case: if that one is empty
  by construction, the form is wrong.
- **Crowding:** a static figure keeps its main models and moves variants to their own figure (above);
  an interactive page may keep all items with context faint and hover/click focus. Never drop silently.
- **Text:** nothing a reader must read to understand the figure. Axis label = a few words that
  define the term ("RMSE of best forecast ÷ field std"); a longer definition goes in the panel
  title; dashed reference lines get one-word labels. No glossary. Numbers go in hover tooltips,
  verdicts in one-word coloured chips.
- **Layout:** row headings instead of a subtitle repeated over every panel; stack paired panels
  vertically when side by side is busy.
- **Colour scale** must make the pattern visible; if it hides it, fix the scale.
- **Uncertainty on every system**, and its method stated (e.g. 95% interval by resampling starts).

## 3. Numbers

- Walk the owner through how each plotted number is computed before calling it final; pick the
  standard estimator (e.g. pooled RMSE over starts, not a mean of per-start roots) and a reference
  whose 0 and 1 mean something (e.g. divided by the long-run-average forecast's error).
- **The figure script writes a companion `.md` (how each quantity is computed, counts of starts,
  members, seeds) and a `.csv` (every plotted value).** That detail stays off the figure.
- Generate any headline sentence from the data, so it cannot drift from what is drawn.
- Readings use precise language: no "quickly", "roughly", "about the same" without a number.

## 4. Files and hand-over

- **A mechanical audit runs before any figure is written**, where the project's figure library has one (e.g. a
  `save()` that refuses overlapping text, two lines of one colour in one panel, text past a slide's edge). A
  refusal is fixed, never bypassed. Then check the rendered figure against section 2 item by item, not by
  impression (owner 2026-12-08, after three such defects reached one deck in an evening: "Do you actually look
  at the figure?").
- `figures/` (with `final/` for approved ones) separate from `artefacts/`; content names, dated.
- Render and look at every view before handing over: open the PNG; for HTML take a headless
  screenshot of each state (headline, full, each setup).
- Hand over full absolute paths. When a figure is dropped, delete it and its README lines the same
  turn; when asked to "update the figure", update every figure the change touches.

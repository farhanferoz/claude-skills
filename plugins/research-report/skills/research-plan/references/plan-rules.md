# Plan rules

Every rule below is a review comment that had to be made more than once on a real plan (ten review rounds over
about two hours for one plan, 30 November 2026). The reason column paraphrases the reviewer. **Check** says who
enforces it: a named rule of `assets/plan_check.lua` (the build refuses), **cold read** (the fresh reader of step 5
checks it), or **you** (no reader can; it is part of drafting).

When a new review comment arrives, fix the instance and add its class here in the same turn; if a script can decide
it, add it to `plan_check.lua` with a fixture in `scripts/selftest.sh` and see the fixture go red once.

## Content

| # | Rule | Why | Check |
|---|---|---|---|
| 1 | Every number says what it measures and what it is compared with, where it stands, or it is cut. A plan's tables carry words (better, worse, level, far from the truth); the numbers stay in the linked report. | "59 times the truth" left the reader asking: 59 times what, on which measure? One such cell made the reviewer doubt every other number. | `multiple-in-cell`; the numbers list (every number with its sentence) for the cold read |
| 2 | No result is written as a symbol: no ticks, crosses or symbol pairs ("✓ / ✗"), no cell without a word in it. | A grid of symbol pairs was unreadable, and the cross rendered like a multiplication sign next to multiples. | `glyph`, `symbol-cell` |
| 3 | Every table row names its idea or item in the first cell, even when rows belong together. | A blank first cell under a bundled idea left the reader guessing which row was which. | `blank-first-cell` |
| 4 | A verdict is a plain judgement from a short list (works everywhere; works on X only; fails because Z; unproven; partial repair; not general; mixed) and survives its own caveat: never "works" next to "one system only". | "It works", followed by "on one system only", is not a result that works. | `verdict` (the caveat always; the list when the config gives one) |
| 5 | Every tried idea names the loss or method it was tried with ("not tried" where not), its baseline under the same loss, and its result on the agreed measures, and only those. | The reviewer could not tell whether an idea was tried with the method under study, and asked for the two measures the study is about, not every metric. | cold read |
| 6 | "What we have learned" holds a few long-term lessons, each linked to its evidence; a result on a single system is not a lesson. | A list of per-system results is not a takeaway. | `lessons` (count); cold read (content) |
| 7 | Every result shown is re-checked against its source table first, and table cells holding results are computed by script from those tables. | Three findings were wrong or mixed from different systems; one read as if a failed remedy worked. | you; cold read |
| 8 | Every literature idea links its paper and says in one plain sentence what it is; jargon is explained where it first appears. | A table of ideas with no references and unexplained names cannot be followed or checked. | cold read |
| 9 | Gaps the reviewer finds go into the plan as items with when, cost and a specification, not into chat. | A gap answered in conversation is lost by the next version. | you |
| 10 | Expensive problems get one seed ("do one run and learn from it"); cheap ones may keep several; extra seeds are an optional part. | Seeds multiply the cost of the expensive problems without changing the plan. | you; cold read |
| 28 | A comparison's bar is the strongest competitor at each horizon or measure, named with its cost; the claim is written against that bar, never against a weaker model that happens to be the same kind. | Cold read 2 of the latent plan (30 Nov): the opening measured ambient against the latent CRPS model while latent flow matching, better and as cheap, was the real bar; with paired intervals the claimed lead over rollouts disappeared. | cold read; you (compute the bar from the source table) |
| 29 | Every comparison states its budget basis (equal GPU-hours, equal updates or equal epochs), and an unequal budget is written beside the claim with its ratio; a result at equal updates is not a result at equal cost. | Cold read 2: lesson 1 credited the autoencoder for wins bought with twelve times the GPU-hours; the bf16 verdict came from equal updates while the plan's own lesson says rankings flip at equal hours. | cold read |
| 30 | Words like level, better or worse follow one stated rule (an interval of the paired ratio, or a stated percentage), defined in Words used and applied to every comparison; where only unpaired errors exist, say so. | Cold read 2: 1.5% was called level in one place and 1.7% better in another; unpaired standard errors would have called most pairs level, paired intervals did not. | cold read |
| 31 | A conditional item is split at its condition, the condition is in the table's Waits-on cell, and every pass rule has a number. | Cold read 2: a 36-GPU-hour item hid a 12-GPU-hour test that decided whether the other 24 ran, and its pass rule said only 'near'. | `undefined-id` keeps the split ids honest; cold read |
| 32 | An item that says its settings come 'from results' lists those results with their numbers and basis; a cost bar has one number with its reason; the start order puts the cheapest decisive item first and states the credits needed. | Cold read 2: B3 named no inputs, left its budget between 90 and 280, and ran after 100 GPU-hours of items although a one-GPU-hour scoring item could settle it. | cold read |
| 33 | No part of the plan is denser than the plan the reviewer approved: no paragraph, lesson or table cell longer than the longest of its kind there. A plan with more items may be longer; fixing a review never makes it denser: each fix replaces or cuts text, and caveats and numbers stay in the linked report. No typed word limits. | 30 Nov: the latent plan doubled from 2,976 to 5,830 words while its cold-read blockers were fixed (lessons of 154-230 words against the approved plan's 34-87); the reviewer: "huge amount of text on first skim", "this is a process flaw", then "no stuff like word limit is x ... we can have much longer plans. But still not text heavy". | `density` (config `reference`); cold read (padding) |

## Structure

| # | Rule | Why | Check |
|---|---|---|---|
| 11 | Order: the question; Words used; What we have learned; Plan at a glance (A: complete what we have, B: new additions, C: optional); Decisions; detail per item; ideas from the literature; Internal sources (dropped when shared). No separate "running", "next", "proposed order" or "to decide" sections. | The plan has to build on what exists, then add; four overlapping sections showed no order and no picture at a glance. | `sections` |
| 12 | One plan table per part: item, work, the question it answers, who, cost, what it waits on. Items are numbered (A1, B1, C1) and every id used anywhere is defined. A plan whose items are actions rather than runs (messages, meetings, a talk) may use four columns, Work, Why, Who and When, with the cost written into the Work cell of each long item. | "The second network" and "step 2a" mean nothing to a reader who was not there. 10 Dec 2026, a networking plan: "Note has tables with a lot of tags. Maybe streamline it a little bit, organize it a little bit, first glance." | `undefined-id`; cold read |
| 13 | Crisp is not shorthand: each term is defined once in Words used, never glossed again per row, and every cell decodes without the conversation. | Both complaints came back in the same round: too much text, and cells nobody outside could decode. | cold read |
| 14 | The who column names only the people the plan belongs to; others are inputs named in the work. | A plan between two people listed a third as an owner. | `who` (config list) |
| 15 | Existing diagrams of the systems and models are linked, never re-described; a caption names what the figure shows and never repeats its legend. | The report already draws every system and network; a caption that re-explained the colour key was noise. | cold read |
| 16 | Every named report reference (Figure N, Table X, Appendix Y) is a link to its section; anchors are re-checked when the report changes. | A bare "Figure 5" makes the reader hunt for the report. | `unlinked-reference` |
| 17 | Headings name the content ("The tasks"), never an instruction or a destination ("2. Ten rows in Tasks"). Internal checks (a block budget, a lint result) never appear in a document the reviewer reads. | Instruction-like headings and an internal budget section were noise to the reader. | cold read |

## Sharing

| # | Rule | Why | Check |
|---|---|---|---|
| 18 | A shared document links only to the web or to documents attached beside it; links to files on our machines live only in Internal sources, which the build drops; no private path in plain text. | Collaborators cannot open our disks. | `share_note.lua` (refuses) |
| 19 | Machines and resources are named ("the cluster", the machine's name), never "our GPU". | "Our GPU" is vague. | `banned-phrase` (config) |
| 20 | Plans between two people stay between them; general notes may go wider. | Material specific to two people does not belong in the team's plan. | you |
| 21 | Before building any tool for the plan or its posting, search the machine and the web for one and install it if it fits; say what was searched. | The same reminder was needed twice in two minutes. | you |
| 22 | The PDF looks professional: the research-report LaTeX route, maths typeset in the body face, tables whole on a page with their heading, long headers broken evenly. Every page is read after every build, and each new kind of document is re-checked even when a format was approved for another. | A format approved on a test page was rejected later for its maths and tables. | the build; you (render review) |

## Handing over and posting

| # | Rule | Why | Check |
|---|---|---|---|
| 23 | The reviewer reads the files before anything is produced for posting; hand over full paths, PDF first. | Producing a posting before the reviewer has read the source wastes a round. | you |
| 24 | Read the rendered output cold against these rules before handing it back: one round, not five. | "How many iterations do we have to do on this?" | step 5 |
| 34 | A fix from the cold read never removes content the reviewer asked for. When the reader calls such content padding or repetition, shorten it in place and keep it. | 10 Dec 2026: on a cold reader's "repeats facts already in Tables 1 and 2", the companies table the reviewer had asked for was cut; the reviewer: "does this note mention the companies ... or are they just mentioned in passing?" | you |
| 25 | Nothing is posted as the reviewer without their go on that exact content; the collaborator is never gated. | Posting is sharing in their name. | you |
| 26 | Before saying where something will land in a shared workspace, read the workspace as it is now: which database each board shows, and whether it is filtered. | A board on every project page turned out to be one shared, unfiltered list, so tasks posted for one project showed on all of them. | you (`references/posting.md`) |
| 27 | Messages to the collaborator carry the ask only: what is wrong, the change proposed, what happens once it is done. | A paragraph-long request was cut back to three lines before it was sent. | you |

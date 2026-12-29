---
name: results-note
description: >-
  Write, revise or post a results note, study write-up or scoping issue as a GitHub
  issue or a repository note, alone or as a set (a project's open questions, a study's
  items): figures carry the results, full numbers go into a data file, prose stays short, maths stays rigorous.
  Covers the note's shape and the scoping issue's, the procedure from a visuals plan to
  a posted issue, the request ledger that checks every ask is answered, and
  publish_issue.py, which uploads the figures, refuses internal codes, broken maths,
  banned terms and indirect references, writes the reader's copy, and creates or edits
  the issue. Not the research-report chapter loop (a self-contained PDF chapter) and
  not plans (research-plan).
---

# Results note

## The standard

Figures carry the results: one result is one figure and one sentence. Prose stays short. Maths stays rigorous. The script refuses what its
readers turned away from (24 Dec 2026, a note with 20 tables):

- **A heading is a name, two to eight words with a noun at the head**: "Derivation of the steepness formula", "Gain of the second model on rainy days", "Expected y against the input". It is no sentence or clause
  ("Where the formula comes from", "What the model gets right", "The expected y changes with the input"), no question, no riddle ("What is known can be given") and no label that fits any note
  ("The models", "What can be improved"). The sections listed below are roles, not headings: only "Question", "Answer" and "References" stand as they are. Sections carry no numbers unless something else
  is numbered nowhere in the note; a reference to one names it.
- **At most three tables of results**, small ones. The steps of a calculation are not counted. The full numbers go into `data/<result>.csv` beside the note, kept for the project;
  the note does not link it, since its reader does not open it (29 Dec 2026). A result the reader needs stands on a figure, in a table or in a sentence.
- **A note for understanding holds no results while there are none** (29 Dec 2026: a note wanted to understand a new model gave ten pages of tests, although the
  model had not been trained). The header line of every note says where its results come from, or `no results yet`. With `no results yet` a note about a model is the model
  alone: its equations, one input worked through, the reason for each step. Calculations on a stand-in for the model are results too, and wait with the others for the
  note on the trained model. A question the owner asked on the way is answered there or in the chat, and gets no section here unless it is about how the model works.
- **Every quantity answers four questions where it first stands** (29 Dec 2026: a page that an exam and two readers had passed left its owner to ask them one after the other):
  1. *What is it?* A curve or a density also says what runs along it, what is held fixed, and how many there are (one for each class at every input). A thing that is fitted says on which
     rows, once for all or anew for each input. Each curve that enters the answer is plotted: a probability and an expected value against the input, a density against y. Two that could be taken for one stand side by side.
  2. *From what is it calculated?* As its equation, and with the numbers put in: **one small table for each step**, a row a class or a case, the cell "0.044 × 8.30 = 0.36", hardly any text
     beside it. A step is never told by its name alone ("rescaled", "corrected").
  3. *Where does the formula come from?* Derived: the lines are shown, with the smallest case in numbers, and one sentence says why it comes out so. Chosen by a person: the reason worked out, why not the nearest
     other choice, and what goes wrong where it is false, with the test or "not tested". "It can take either sign" is an effect and no reason.
  4. *Why is it needed?*

  This holds for each loss, prior, prediction, assumption, output of the model and name on a figure's axis or in its legend (a model there: what it is, what trains it, how many settings
  were tried and how many networks are averaged; where these differ between rivals, whom it favours). The words explain the equation and never take its place. A thing has the name a textbook gives it, no word of one's own;
  a textbook step under that name needs no origin, and a setting of the experiment only says what it is.
- **Every output and step of a model is drawn** in the figure of the model, the arrows with their formula. A reader who finds in the text an output that the figure lacks has found "something new about this model".
- **Every tested problem and condition is on a figure**, in a note that has results: kind of noise, level of noise, number of inputs, data set, model; or the figure says which is
  missing and why. One picture in a section says nothing about the cases it leaves to the text (29 Dec 2026).
- **A reader's point is met by better words, not by more of them** (27 Dec 2026, after a literature note grew from 1,400 to 4,900 words over five reads). A side detail a
  reader asks for goes into the data file. The reader also names the text beyond this standard, and the script refuses the note while such a passage stands
  without a reason; the dry run prints how much each section has grown.
- **A result names the version of its method, never "today's"** (29 Dec 2026, after a note went stale the day a new version was adopted). The script refuses words such as "today's", "currently" and "is running", outside quotations and references.
- **A shorter note loses prose, never maths or statistics** (25 Dec 2026, after a note was cut from 2,400 to 450 words with its formulas).
  The model, the loss, how a prediction and its range are made, each
  step of a derivation, the measure and the ± stay in the open page as display formulas, never folded away under "Details" (GitHub does not
  draw a display formula there either). What goes: sentences that repeat a figure, a table or a formula, side numbers (into the data file),
  and points a reader raised that a few words answer. Where the page has fewer display formulas than the posted one, or than its first dry run, the script names each one gone: it is put back or gets its reason.
- **No "we" and no "our"** in the text or on a figure. A method goes by its name ("the multiplier"), and the method, the test or the data is the subject. Who proposed
  something is said once, with the link. The script refuses it in a new note; a posted one keeps its voice. Papers keep "we".
- **No table of symbols.** Each symbol is said in words where it first stands ("the noise variance $s^2$"), before its formula.
- **One list of names.** The models of a note stand in one file that the calculation, the figures and the tables read, the same word everywhere;
  a name or number that was given up goes into the project's banned terms.

What a posted note already has may stay when its text is corrected. The base rules (source-first, define
before narrating, one snapshot, maths as maths, the whole-note audit, the claims ledger) are in
`references/doc_standard.md`; a project adds its own layer in its own repository.

## The shape of a note

A note with experiments has this order. A reader who knows none of the work must understand section 1 before any result.

1. Title.
2. One header line: labels, data, snapshot date, and `results from ...` or `no results yet`.
3. **Question**: what the note asks, in two or three sentences.
4. **Answer**: three to five numbered findings, one or two sentences each, with their numbers.
5. **The models**: a table of every model, the rivals too: what it predicts, what trains it, its architecture, how many
   settings were tried, how many networks are averaged, and the training time. Below it, one line for each term of the note, the
   error and the ± among them. A term is defined here once.
6. **The test problems**: a figure of the data, the equations with each symbol said in words, and the name of each problem as the
   figures use it.
7. **Result sections**. Every one opens with a figure of its result,
   whose title states the one message, and one or two sentences stand beside it. A section that gives its
   numbers before any picture of them holds the whole note, when
   it is shown and when it is posted. Where a method chooses, one section shows what it chose on each problem.
8. **Conclusion**: a table of where the method helps, where it does not and what it falls back to, then what to use.
9. **Limits**, at most four, then **Further work** where there is any: each entry needed or optional, with the test that settles it (the states of the tasks behind them: `research-plan`, `references/posting.md`, "Tasks").
10. **References**.
11. `## Internal sources`, always LAST: job ids, decision codes, local paths. The heading is matched exactly. It is
    dropped from everything published, and an internal code above it stops the publish.

A note without experiments (a derivation) has **Definitions**, in sentences, in place of 5 and 6, and display maths where there is no
stored result.

## The shape of a note about a method

A note that explains a model or a method is one its reader can work with alone. In this order, in place of 3 to 6 above.
With `no results yet` it ends after 6, with one line on what is not trained, then References; and 2 and 6 say nothing on how good it is:

1. **It starts with what its reader already uses** (the method in use, named with its version): drawn whole, then its equations, then each step before and now. A note that
   opens at the new idea is read from the middle (29 Dec 2026).
2. **The first page**, above the first heading: what it is, how good it is, what is still open.
3. **Architecture and loss.** The architecture as a figure, and the loss as an equation.
4. **Worked example: one input through every stage**, to the answer and its uncertainty: a figure, then a small table for each step with the numbers put in. No number stands there that cannot be
   redone from the page.
5. **How everything we train is used**, in the answer and in its uncertainty.
6. **Assumptions and their limits.** The simpler method beside it: does it fail there too?
7. The result sections, then 8 to 11 above.

One example runs from the first figure to the test of the assumption.

## The shape of a scoping issue

An issue that scopes an open question presents the idea, not results. In this order: title; header line, with `no results yet`; **Question**,
in the reader's words; then per idea a short part: the idea in one sentence, its equation, and an **illustration**
computed exactly from the toy's own law (a diagram, or exact curves with no model fitted), its title the part's one
message; **What is known**, where an earlier study gets one line ("tried under older settings; to be redone"), never
its numbers as results; **What is proposed**; **Assumptions**, each with what would show it wrong; **Links**. An
illustration of a model is drawn as the code builds it: read the class or function first and cite it.

## The shape of a literature note

A search that asks whether an idea is published, or which ideas to borrow, always ends in one note (the owner, 21 Dec 2026: "we should
keep notes ... what we found and what are the next items we are doing ... what does the paper say ... organized, not a text wall"). It is
written from a finished screen (the `literature-screen` skill), never from memory, in this order:

1. Title. Header line: the project, `results from the papers below`, the date of the search, a link to the page where the question was raised (a meeting, a
   task).
2. **Question** and **Answer**: two to four numbered findings. The first says plainly how much is already published, and by whom.
3. **Steps covered by the papers.** A figure, a row a paper and a column a step of our idea (`coverage_figure.py` of the
   `literature-screen` skill), then one line that defines each step.
4. **Methods of the papers.** One table: the paper, linked; its family; what it does, in one line; what it lacks for us.
5. **The closest paper against ours**: a table, a row an aspect, its result and ours included. Where the two disagree, how each side
   measured it.
6. **Next steps**: a table of steps, the status of each, and what would stop us.
7. **Literature search**: the count at each stage; the papers not read, each with the reason and what it could change.
8. `## Internal sources`.

A cell about a paper rests on a quote that `check_quotes.py` has passed. A paper that nobody read in full is named under 7 and judged
nowhere. The page where the question was raised gets a link back to the note, and its action item is ticked.

## A set of notes

More than one note for the same reader: read `references/note_sets.md` first. In short: send the overview and ONE
item, agree the pattern, then the rest one area at a time; keep a request ledger of the reader's asks in their own
words and check it with `scripts/ledger_check.py`; list the decisions of any page the reader already accepted (names,
comparators, key figures, conclusions) as ledger rows; keep the project's banned terms in a file. The ledger comes
before the visuals plan (step 1 below), which draws what the ledger asks for.

**The agreed list** comes first for any note discussed with the owner: a file beside the note (or one folder above), written
from the discussion itself, with `For: <note>` in its first lines and the table `| # | Agreed | The owner's words | On the page |`.
"On the page" names a picture of the note or a section it has; only the owner's words drop a line. With `agreed_list.py`
installed, a note with an open line is not posted, and it is shown only when the first line of the message names what is open; a new issue needs a list (`agreed_list.py`'s own help has the forms).
Once every line is met, someone other than the writer holds the note against the owner's whole messages: `agreed_list.py dispatch <note>` prints that reader's prompt. What they miss is open like a line of the list.

## Procedure

1. **The calculation first.** Before any text, one script calculates every number of the note and prints one table a step, a row for every quantity from what goes in to the answer: its numbers, its result, where its
   formula comes from. The figures and the text are built from these tables by script. What is not in them does not go on the page.
2. **Visuals plan.** For each figure, write its one-sentence message and the marks that prove it, and agree the plan
   with the reader before drawing. Use the `figure-workflow` skill.
3. **Figures and numbers from data.** Figures come from tracked code reading stored records. A claims ledger
   (claim | value | source) is generated from the same data pull, so no number in the prose is typed by hand.
4. **Before every send to the reader**, logged as one line in `send_log.md` beside the notes (`references/note_sets.md`, section 5):
   the whole-note audit (`references/doc_standard.md`, "One whole-doc audit before showing the reader"), your prose-style skill's
   pass (if you have one) over the prose, `scripts/ledger_check.py` for a set, and the dry run below.
5. **Headings**, before any reader: `scripts/check_headings.py check NOTE.md`. Two readers see the title and the headings alone (about 3 cents). A heading that both object to
   is rewritten and checked again, or kept with a reason (`keep NOTE.md "HEADING" --because "..."`). The dry run refuses a note whose headings were not judged.
6. **Dry run.** `scripts/publish_issue.py NOTE.md --repo OWNER/NAME --issue N` (or `--title TITLE` for a new issue)
   `--banned-terms FILE --out DIR`, without `--publish`. It refuses what a script can judge (below), draws the page as GitHub shows
   it (`page.html`, `page.pdf`), and writes `reader_brief.md` for the sections nobody has read.
7. **One independent read.** Send `reader_brief.md` as it is to one fresh agent. It fills a form with the four questions for every quantity and never says whether the page is clear. An empty cell is
   answered on the page with its calculation or its reason; a bare formula put in to close the point is the next gap. The writer checks the fixes. A second
   read, of the changed passages alone, only where a number or a formula was wrong (29 Dec 2026: a note had cost nine readers). Nothing is cut
   to end the reading, and what changed after the read is named in one line where the page is handed over. Only what is new or changed is ever read, of a section posted before the changed paragraphs alone: the script compares
   with the posted issue and with the report. The one who needs to approve the note reads `page.pdf`.
8. **Publish.** Add `--read DIR/reader_report.md --publish`, after the reader's go where one is asked for. Add `--parent N` to attach
   a new issue as a sub-issue of issue N, and `--labels a,b` to label it.

What the script refuses: a heading that is a question or a clause, or that nobody has judged; a fourth table of results, a table of symbols (a posted note keeps those it has); a section with its result in tables or text and no picture before it (a section already posted that way may be
corrected as it is); internal codes above `## Internal sources` (absolute paths, decision codes, job numbers; a project adds its
own with `--internal-pattern REGEX`, repeatable); a project's banned terms; a reference with no link, a link to a front page or a
person's page; a new note whose header line does not say where its results come from; a paragraph with three or more results "a ± b", or a section of results, in a note that says
`no results yet`; a page that lost display formulas, until each has its reason in `formulas_gone.md`; a link to a data file (`.csv`, `.tsv`, `.json`, `.npz`, `.parquet`, `.xlsx`) outside References and Links; a word such as "today's" that is false once the method changes; a paragraph with three or more results written "a ± b" that
names no figure and no table by its number, outside the first page (the Question and the Answer), captions, tables, Limits and References (links and paragraphs that are
posted may stay, corrected ones too); maths that GitHub will not draw or a reader cannot follow (`note_check.py`: a command GitHub refuses, a symbol not
explained before it is used, a long formula in a sentence, two equations in one display); a code block, italics inside maths or a `$$` left in GitHub's
render; a formula the page does not draw; a section no reader has cleared. `--notation OVERVIEW.md` lets the symbols that a set's
overview explains hold for its other notes.

## Correcting notes that are posted

A posted note is corrected by the short way below, never by the whole procedure. Several notes are gone through in one pass, with one go from the owner for all of them
and one table of what changed at the end.

1. **Save every page as it is now** and read it against what was found or decided since. Each note gets one of three outcomes:

   | The note | What happens |
   |---|---|
   | is used and has something wrong, out of date or without its reason | that passage is corrected in place, with no dated remark |
   | is replaced by a newer one | one line at the top, "Superseded.", with the link to the newer note. The text stays |
   | is old and still right | nothing |

2. **Corrections are pairs of old and new text** in one file, applied by a script that refuses an old text it does not find once.
3. **Reading.** One fresh reader reads the new passages of all notes together, once, with a paragraph of context each. A changed number, link or word is checked by whoever
   changed it. A page nobody changed is not read again.
4. **Post, fetch again, compare** with the corrected text by script. A PDF of the note that is not built again says its date.
5. **The owner is asked first** where a correction changes what a note concludes, and about any page that somebody else wrote.

The same holds for pages in a shared workspace such as Notion.
A page there never sums up a note: it links to it. When a note is updated, fetch the project's pages with everything under them and run
`scripts/notion_copies.py FOLDER`; a copy it names is replaced by the link and removed, never given a line on top (27 December 2026: 12 copies of notes had stayed behind
when the notes were updated, two still asking questions that were settled).

## Maths on GitHub

Display maths is `$$` on its own lines with a blank line before and after; inline maths is `$...$`. Never a
` ```math ` fence (a guard refuses it in every `.md`).

GitHub's API calls a formula maths that its page then refuses: the page draws in the browser, with 15 commands forbidden
(`\operatorname` among them; the list is in `note_check.py`) and a limit on the braces of a page. So the proof is the page the dry run
draws, not the API's render. GitHub also applies Markdown's backslash escapes inside maths, so `\,` prints a comma: write a thin space
as a plain space, `\{ \}` as `\lbrace \rbrace`, `\|` as `\Vert` or `\parallel`, and each line of a multi-line display as its own `$$`
block. One equation per display; a condition such as k = 1..K goes in the text.

## Files

Images are uploaded to the issue through the attachments endpoint (`publish_issue.py` does it). Any other file (HTML,
PDF) is committed and linked at a pinned commit; the script refuses a local link to a non-image and says so. A data file is not linked at all.

`page.pdf` is what the owner reads: tables run over the whole width with thin rules between rows, a column of numbers stands to the right,
and a table of up to 10 rows is never cut by the end of a page.

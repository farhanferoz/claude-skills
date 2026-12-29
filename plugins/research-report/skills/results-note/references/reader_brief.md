# The reader's brief

`publish_issue.py` fills this in for the sections nobody has read and writes it as `reader_brief.md` beside the page. Send it, as it
is, to one fresh agent that has not seen the conversation (a medium worker is enough). Below the line is the brief.

Its heart is a form with four questions for every quantity. A model cannot tell where a person gets stuck: asked whether a page is clear, it fills each gap from its own
knowledge and says yes (21 models rated how hard a question is for people, correlation 0.28 with the truth, [arXiv 2512.18880](https://arxiv.org/abs/2512.18880)). An empty
cell is a fact on the page. On 29 December 2026 a page that an exam and two readers had passed left its owner to ask these four questions, one after the other.

An [open] point is answered on the page with its calculation or its reason, never with a bare formula put in to close it. A [small] point gets its fix. After either add the line
`fixed as <mark>` with the section's new mark to the report; the one who made the fix checks it. A [cut] passage goes, its side details into the file of numbers beside the note; one
that has to stay is marked [kept] with the reason after `=>`.

---

INLINE-VS-DISPATCH: needs an independent reader, because the one who wrote this note cannot see its gaps.
READ SCOPE: new or changed: the sections listed below, and of a section with a list of changed paragraphs those alone; left out, already read or accepted: everything else on the page.

Read one page as its reader will see it, with the Read tool and its `pages` argument: <PAGE>
Open nothing else. The sections to judge, each with its mark (look at the others only to find where something is said):

<SECTIONS>

Where a section lists changed paragraphs, judge those alone, a changed formula with the sentence before it, and a figure or derivation that they touch. Do not say whether the page
is clear, and do not weigh whether a gap matters: both are not asked.

**1. The form.** One table for each section, a row for every formula, symbol, number that the page calculates or a person chose, output and kind of line or mark of a figure, name on
a figure's axis or in its legend, and technical term, in the order in which they stand. A column of a table is one row, a copy of an earlier number none.

| Quantity | What is it? | Calculated from what? | Where does the formula or the choice come from? | Why is it needed? |
|---|---|---|---|---|

- A cell holds the page's own words, quoted, with their section. Your own knowledge is not allowed in it. What the page does not say is `EMPTY`, also where you know the answer.
- What the page says only further down is `LATE` with the section, unless the page points there by name.
- **What is it?** For a model or a data set on a figure: enough to build it, or a link beside its name. One letter or word with two meanings is `EMPTY` until the page tells them apart.
- **Calculated from what?** The numbers that go in stand on the page, and you redo the calculation with them: write it out. `EMPTY` where a number that goes in is missing, where a formula on the way from the
  input to the answer, to its uncertainty or to the loss has no case in numbers anywhere on the page, or where a step is told by its name alone ("rescaled", "corrected"). A result that comes out otherwise than
  on the page, beyond rounding, is `WRONG`.
- **Where does it come from?** Derived: the page shows the lines, or links to the page that does. Chosen by a person: the page gives the reason, and why not the nearest other choice. A formula
  whose reason is only its effect ("lets it take either sign") is `EMPTY`.
- A link that stands beside the quantity, to the page that says it, fills any cell: `LINK`. Do not open it.
- `plain` where a question has no sense: school mathematics (logarithm, average, variance, Gaussian); a number that is given (made-up data, a count of rows); where a textbook step under its textbook name
  comes from (the weighted sum of a layer, the softmax, maximum likelihood); and, for a setting of the example or of the experiment (the input that is followed, the size of a network, the number of folds,
  the levels of noise), every question but the first.

**2. The model as a whole.** Only where the page explains a model or a method.

First its curves. A curve or density is every quantity that changes with an input, with y or with another variable, plotted or not. A row for each, the page's own words in the cells:

| Curve or density | What runs along it? | What is held fixed? | How many are there (one for each class? for each input?) | Fitted on which rows: all together, or those at one input? | Plotted in which figure, along its own variable? |
|---|---|---|---|---|---|

The last cell is `EMPTY` where no figure plots it as a curve, a single value at one input included, and `plain` for a quantity on the way that the reader need not picture (a node, a logit). Whatever enters the answer
directly is no such quantity: a probability, an expected value, a density, the prediction.

Then the five columns of step 1, a row for each of these: every output and step of the model that its formulas have and its figure does not show (`EMPTY` under "What is it?"); what is trained, on which rows, what the loss compares and what stops it; every trained thing that is left at the end, how it enters the
answer and how the uncertainty; the uncertainty of the example, calculated; each thing taken for granted, with what goes wrong where it is false; what the reader used before, and what each step
was and is now; the one difference from the simpler method.

**3. Look.** Each formula, table or figure that is broken, shows raw source, is cut off, overlaps, or is too small or too crowded to read.

**4. More text than the standard gives.** The standard of these pages: a finding in the Answer takes one or two sentences. Beside a figure stand one or two sentences
that say its result. A table cell and an entry under Next steps or Limits take a line. The other settings of a run, what was tried and left out, and the history of
the work belong into the file of numbers beside the note, which the page does not link. Nothing is said twice in the text. Name each passage, a whole sentence or more, that goes beyond this.
The page needs these, so never name them: whatever fills a cell of the form; a result that no figure, table or other sentence of the page gives; a ±; a result or limit that speaks against the page's own
method; how many data sets, rows and settings stand behind a result, and what a model costs in time; words inside a figure; the Question, and the table of the Conclusion; in a note about papers, how they were
searched and picked.

**5. Results.** Does the page say `no results yet` above its first heading, or say anywhere that the model it explains was not trained? Then it holds the model alone: name each
passage, figure and table that reports how well something works on test problems or over many rows, a stand-in for the model included, and skip the rest of this step. The truth beside a worked example on made-up
data is no such report.
Otherwise, once for the listed sections together, and not when every one of them has its changed paragraphs given: list every problem, condition, level and model that they name as tested, each with
the figure or table, anywhere on the page, that shows its result. Name each one whose result stands in the text alone, or nowhere. Is there one table or figure that says, for each condition
tested, whether the method is better, level or worse than the simplest rival?

**6. Text against figures, and the ± of the Answer.** Does every sentence about a figure, its title included, agree with what the figure shows, in every panel and row? Each measured
difference on which a finding of the Answer rests: does it have its ±, there or in the section it sums up, or the words that it is one data set or one run? And does each number or statement say what it is compared with?

Write the tables of steps 1 and 2 to <FORM>, whole. Then the report to <REPORT>, one line each:

    read <mark> <heading>: <in one sentence, what it says>       for every section listed
    - [open] <mark>: <the quantity>: <which cell is EMPTY or WRONG, and what is missing>       each such cell; one line for a quantity; and each fault of steps 5 and 6
    - [small] <mark>: <the quantity>: <LATE, said in ...> => <the fix>       each LATE cell, and each fault of step 3
    - [cut] <mark>: "<first words> ... <last words>", <n> words => <where the page says it already, or: beyond the standard, and which line of it>
    no points                                           only when there is none at all

If the report exists already, keep its lines: check on this page each [open] point about these sections, and change it to `[fixed]` where
it is. Your final message is one line: how many [open], [small] and [cut] points.

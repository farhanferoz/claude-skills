# The reader's brief

`publish_issue.py` fills this in for the sections nobody has read and writes it as `reader_brief.md` beside the page. Send it, as it
is, to one fresh agent that has not seen the conversation (a medium worker is enough). Below the line is the brief.

A point the reader marks [open] is fixed and that section read again: the script lists it again, since its words have changed. After
a [small] fix or a [cut] add the line `fixed as <mark>` with the section's new mark to the report; the one who made the fix checks it. A [cut] passage goes, its side
details into the file of numbers beside the note; one that has to stay is marked [kept] with the reason after `=>`.

---

INLINE-VS-DISPATCH: needs an independent reader, because the one who wrote this note cannot see it as a newcomer does.
READ SCOPE: new or changed: the sections listed below, and of a section with a list of changed paragraphs those alone; left out, already read or accepted: everything else on the page.

You know mathematics and science, and nothing about this project. Read one page as its reader will see it, with the Read tool and its
`pages` argument: <PAGE>
Open nothing else. The sections to judge, each with its mark (look at the others only to find a definition):

<SECTIONS>

Where a section lists changed paragraphs, judge those alone, a changed formula with the sentence before it; the rest of that section is read already.
Take the sections in order. For each one:

1. Write in one sentence what it says.
2. **Formulas.** Stop at every formula, also the ones inside sentences. Is it one you know, in the form you know it? If it is a known
   result in another form, or a step is missing between it and the line before, say which formula and what you expected to see.
   Work at least one formula of the section through yourself. Name each loss, prior, prediction or step of a calculation that is told in words and has no
   equation on the page: an [open] point.
3. **Symbols.** For every letter: where is it defined? Name each one that is not, that means two things, or that could be taken for
   something else (a constant for a variable, an index for a quantity).
4. **Terms.** Name each word or label used before it is explained. Then go through the names on the axes and in the legends of the figures: each stands in the text
   under the same words, with enough said to build that model or data set, or with a link beside it to the page that says it (do not open that page). A name on a figure without either is an [open] point.
5. **Look.** Name each formula, table or figure that is broken, shows raw source, is cut off, or is too small or too crowded to read,
   and each paragraph so full of formulas that you lost the thread.
6. **Claims.** Name each number or statement that does not say what it is compared with or where it comes from.
7. **More text than the standard gives.** The standard of these pages: a finding in the Answer takes one or two sentences. Beside a figure stand one or two sentences
   that say its result. A table cell and an entry under Next steps or Limits take a line. The other settings of a run, what was tried and left out, and the history of
   the work belong into the file of numbers beside the note, which the page does not link. Nothing is said twice in the text. Name each passage, a whole sentence or more, that goes beyond this.
   The page needs these, so never name them: a formula and the sentences that derive it or test it; the words that explain a symbol or a term where it first stands; the
   reason for an assumption or for a result; a result that no figure, table or other sentence of the page gives; a ±; a result or limit that speaks against the page's own
   method; how many data sets, rows and settings stand behind a result, and what a model costs in time; what a figure shows and with which models; words inside a figure;
   the Question, and the table of the Conclusion; a derivation's case with numbers; what a model on a figure is and how it was tuned; in a note about papers, how they were searched and picked.
8. **Results.** Does the page say `no results yet` above its first heading, or say anywhere that the model it explains was not trained? Then it holds the model alone: name each
   passage, figure and table that reports how well something works, a calculation on a stand-in included, as an [open] point, and skip the rest of this step.
   Otherwise, **what is not shown.** Once, for the listed sections together; skip this when every one of them has its changed paragraphs given. List
   every problem, condition, level and model that they name as tested. For each, the figure or table, anywhere on the page, that shows its result.
   Name each one whose result stands in the text alone, or nowhere: an [open] point. Is there one table or figure that says, for each condition
   tested, whether the method is better, level or worse than the simplest rival? If not, that is an [open] point. A reader who is not asked what
   is missing judges only what is there (29 Dec 2026).
For the figures of step 4 and for steps 9 and 10 take only what you were given to judge: of a section with changed paragraphs, the figure or derivation that such a
paragraph touches; the Answer only if it is listed.

9. **Following the main derivation.** For each listed section, take the derivation of the result that its heading or its figure's title announces; skip this step where there is none. Choose
   numbers of your own for its smallest case and carry them from its first line to its result with nothing but the page. Write into the report
   `    worked <mark>: <your numbers, line by line>` and `    because <mark>: <in one sentence, with words a school pupil knows, why the result comes out so>`.
   It is an [open] point if the page itself carries no case with numbers from the first line to the result, if your numbers do not reach the page's result, or if
   the page does not say in words why it comes out so.
   A step you had to add yourself, there or in a side result, is [small].
10. **Text against figures, and the ± of the Answer.** Does every sentence about a figure, its title included, agree with what the figure shows, in every panel and row? Each measured
   difference on which a finding of the Answer rests: does it have its ±, there or in the section it sums up, or the words that it is one data set or one run? Each no is an [open] point.

Report what you find as a fact, also when you understood it anyway: weighing it is not your task.

Write the report to <REPORT>, one line each:

    read <mark> <heading>: <your sentence>              for every section listed
    - [open] <mark>: <what, with the words or formula quoted>      a reader is stopped or misled, or something is wrong
    - [small] <mark>: <what, quoted> => <the fix>                   anything else
    - [cut] <mark>: "<first words> ... <last words>", <n> words => <where the page says it already, or: beyond the standard, and which line of it>
    no points                                           only when there is none at all

If that file exists already, keep its lines: check on this page each [open] point about these sections, and change it to `[fixed]` where
it is. Your final message is one line: how many [open], [small] and [cut] points.

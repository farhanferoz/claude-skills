# A set of notes: one item first, a request ledger, accepted pages

Read this before drafting more than one note for the same reader: a project's scoping issues, the items of a study,
any set posted together. Each rule here comes from the regression-by-classification set of 7 December 2026, which
took twelve rounds of changes (record: `rbc_issue_rounds_2026-12-07.md` in the author's build reports). Seventeen
issues sent at once drew corrections spread over many of them, and each correction rebuilt the whole set; once one
item's pattern was agreed, the next two items were accepted at the first reading.

## 1. One item first

1. Draft the overview and ONE item. The overview is a note like any other: the plan table (columns: area, question,
   items), then the shared definitions (data, models, measures, notation) every item points to; it is posted on the
   project's own issue, the areas as parent issues and the items as their sub-issues. The first item is the one with
   the most parts (figures, equations, illustrations), since it fixes most of the pattern. Send only those two.
2. The reader agrees the pattern: shape, length, figure style, names.
3. Draft the rest one area at a time, each area sent when it is done, never the whole set in one send.

A correction the reader makes on the first item is applied to the pattern before any other item is written.

## 2. The request ledger

A table of everything the reader asked for, in the reader's words, each row naming where the notes answer it. Build
it BEFORE drafting, from the transcript of the discussion that set the work (search the session transcripts; never
from memory), and add a row each time the reader asks for something new.

```
| # | ask | answered in |
|---|---|---|
| 1 | "we need a way to pick the number of classes more efficiently" (6 Dec 15:58) | faster_class_sweep.md#Question |
| 2 | "the probability curves ... show why this system works" (7 Dec 10:25) | accuracy_without_regression_loss.md fig 9_class_probabilities_along_the_signal.png |
```

- **ask**: the reader's words, quoted, with the date and time they were said (the transcript's time; without a
  transcript, the date of the message). One ask per row: a message listing six ideas gives six rows.
- **answered in**: `NOTE.md`, `NOTE.md#words of a heading` or `NOTE.md fig FILE.png`, several joined by `;`.

- An ask whose note is not drafted yet reads `pending`.

`scripts/ledger_check.py LEDGER.md NOTES_DIR` lists every row the notes do not answer: an empty cell, a missing
note, heading or figure, a `pending` row. While the set is drafted one item at a time, add `--allow-pending`: the
rows of the notes sent must be answered and the rest are listed as pending. The final send of the set runs without
it. The ledger comes first, before the visuals plan: the plan draws what the ledger asks for.

## 3. Pages the reader has already accepted

When an accepted page covers the same work (a demo, an earlier write-up), the notes inherit its decisions. Before
drafting, read the page itself and its acceptance record (who accepted what, when), or ask the reader for them, and
list its decisions as ledger rows marked `(accepted page)`:

- the names it uses (and the names the reader banned): these go in the project's banned-terms file too;
- the comparators it shows (which models, which baselines);
- its key figures, the ones that explain why the method works;
- its conclusions: no note may contradict one without saying so and why.

## 4. The banned-terms file

A project's names the reader has ruled out, one per line, `REGEX => replacement`, matched without regard to case:

```
two[- ]stage => regression by classification (RBC)
plain network => feed-forward network (FFN)
```

Pass it to every dry run: `publish_issue.py ... --banned-terms FILE`. The file lives in the project's repository, so
every session and every collaborator uses the same list.

## 5. The send log

Every send of a draft to the reader is preceded by the whole-note audit (`doc_standard.md` section 5), the
prose-style skill's pass over the prose (if you have one), `ledger_check.py`, and a dry run with `--reading-copy`, and the send is
logged as one line in `send_log.md` beside the notes:

```
2026-12-07 12:58 | B2 | audit ok; style pass; ledger 0 gaps, 1 pending; dry run ok, reading copy 2 displays | sent B2_draft.html
```

The reader gets the reading copy the dry run wrote, so what the reader reads is what will be posted.

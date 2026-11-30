# Examples

Each pair is a real defect from the round that built this skill, rewritten without project names, with the version
that passed review.

## A plan's structure

**Before** (four sections that overlap, no picture at a glance):

```
## Running and next
## What the paper still needs
## Proposed order
## To decide
```

**After** (builds on what exists, then adds, one table per part):

```
## What we have learned          (about five lessons, each linked)
## Plan at a glance
**A. Complete the study we have**   | A1 | work | question | who | cost | waits on |
**B. New additions**                | B1 | ... |
**C. Optional**                     | C1 | ... |
## Decisions for us
```

## A literature table

**Before**: refused by `glyph`, `symbol-cell`, `blank-first-cell` and `verdict`.

| Idea | Result | Verdict |
|---|---|---|
| Correlate the noise across leads | ✓ / ✗ | Works |
| | + / − | Works: better on one system only |

**After**: every row names its idea and the loss it was tried with, the results are words on the two agreed
measures, the verdict is a judgement that survives its caveat.

| Idea, model | Score | Lead-to-lead coherence | Verdict |
|---|---|---|---|
| **Correlate noise across leads** (paper link), stepping model | better on the 2-D system, level on the toys | better on the 2-D system, worse on one toy | **Not general**: helps the 2-D system only |
| **Train through the model's own rollout** (paper link), stepping model | better on the long toy, level on the ring | worse on the ring | **Mixed**: helps one toy, hurts the other |

## A number

**Before**: refused by `multiple-in-cell` (and the cold reader asks "59 times what?").

| Model | Verdict |
|---|---|
| Correlated noise | still 59× the truth |

**After**: the table carries words; the sentence that keeps the number says what it measures and against what.

| Model | Verdict |
|---|---|
| Correlated noise | **Partial repair**: realism still far from the truth's |

In the text: "Its realism (the distance of its lead-to-lead correlations from the true system's) is 0.225, against
0.019 for the flow-matching model."

## A label

**Before**: refused by `undefined-id`, and the reader asks what the second network is.

> B3 retrains the second network after N3.

**After**: every id is a row of a plan table or a bold run-in, and a name says what it is.

> B3 retrains the convolutional network (N1, defined in "B3 in detail") after B1 has scored the three trained models.

## A guarded build

A plan whose Internal sources section links three files on our machines, and whose body links a note that will be
attached beside it:

```
bash scripts/build_plan.sh plan.md out/plan.pdf one_page_note.md
share_note: dropped section 'Internal sources'
share_note: attached: one_page_note.md
plan_check: 113 sentences or cells with numbers listed in .plan_review/plan.numbers.md
plan_check: all rules passed
```

The same plan with one private path left in the body stops the build and names it, with the remedy (attach the
document, link its web copy, or move it under Internal sources).

# Cold-reader prompt for a plan

Spawn a fresh subagent on the strongest available model with the prompt below, filling the three paths. It must
see only the rendered PDF and the numbers list, never the conversation or the source files: the point is a reader
who was not there. One read per version; a second only after the first read's blockers are fixed.

---

You are reading a research plan written for two collaborators. You have no other context: not the conversation,
not the code, not the reports it cites (you may open its web links). Read the PDF at `<PDF path>` from start to end,
and the list of every number in it with its sentence at `<numbers path>`.

Judge it as the collaborator who has to act on it would. Report only these failures:

1. **A number you cannot decode**: it does not say what it measures, or what it is compared with. Go through the
   numbers list line by line.
2. **A cell or sentence you cannot decode without the conversation**: a label, shorthand or name used but never
   defined, a gloss repeated in every row, or "crisp" turned into code.
3. **A verdict its own evidence does not support**: "works" with a caveat that undoes it, a remedy that helped one
   case presented as general, a single-system result presented as a lesson.
4. **A tried idea that does not say what it was tried with**, its baseline, or its result on the plan's agreed
   measures.
5. **Structure**: the plan does not run from what exists, to completing it, to new work, to optional work; a
   section repeats another; a heading that is an instruction rather than a name; an internal check left in.
6. **Links**: a report, figure or table named but not linked; a link that does not reach what the text says.
7. **Cost and order**: an item with no cost, no owner or no dependency; an expensive item ahead of the cheap one
   that decides it.
8. **Presentation**: a table split across pages, a heading that wraps badly, maths that does not render, text too
   small to read.
9. **Padding**: a sentence, caveat or table cell the collaborator would skim past, a number the linked report
   already carries, a lesson longer than its claim. Quote it and say what to cut. Every fix you propose must
   say what it replaces or cuts: no part of the plan may be denser than the approved reference plan, and a fix
   that only adds text is not a fix.

Write your findings to `<findings path>` in this form, and reply with one line giving the path and the number of
blockers:

```
## BLOCKERS
1. <page, the exact text>: <what fails, in one sentence>. <the fix, in one sentence>.
(at most 10, worst first)

## OTHER
- <smaller points>
```

A blocker is anything that would make the collaborator ask what something means, act on a wrong result, or doubt
the rest of the plan. Do not report style preferences.

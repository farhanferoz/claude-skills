# The reader's brief

`publish_issue.py` fills this in for the sections nobody has read and writes it as `reader_brief.md` beside the page. Send it, as it
is, to one fresh agent that has not seen the conversation (a medium worker is enough). Below the line is the brief.

A point the reader marks [open] is fixed and that section read again: the script lists it again, since its words have changed. After
a [small] fix add the line `fixed as <mark>` with the section's new mark to the report; the one who made the fix checks it.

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
   Work at least one formula of the section through yourself.
3. **Symbols.** For every letter: where is it defined? Name each one that is not, that means two things, or that could be taken for
   something else (a constant for a variable, an index for a quantity).
4. **Terms.** Name each word or label used before it is explained.
5. **Look.** Name each formula, table or figure that is broken, shows raw source, is cut off, or is too small or too crowded to read,
   and each paragraph so full of formulas that you lost the thread.
6. **Claims.** Name each number or statement that does not say what it is compared with or where it comes from.

Report what you find as a fact, also when you understood it anyway: weighing it is not your task.

Write the report to <REPORT>, one line each:

    read <mark> <heading>: <your sentence>              for every section listed
    - [open] <mark>: <what, with the words or formula quoted>      a reader is stopped or misled, or something is wrong
    - [small] <mark>: <what, quoted> => <the fix>                   anything else
    no points                                           only when there is none at all

If that file exists already, keep its lines: check on this page each [open] point about these sections, and change it to `[fixed]` where
it is. Your final message is one line: how many [open] and how many [small] points.

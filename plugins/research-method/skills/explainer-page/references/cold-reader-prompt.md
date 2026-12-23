# Cold-reader prompt for an explainer page

Send it only to the sections `explainer_publish.py --to-read` prints, and name them in the prompt; "each section" below means those.

Give a fresh agent this prompt, the page's path, each section's glance crop (alone, before anything else), the rendered
crops (the opening view and both slider ends, and the narrowest width), the build's word table (the written check's
measures, printed by `written_table`), the fix list and each section's questions from `<page>_questions.md`, without their
answers. It has not seen the conversation.

---

You are reading an interactive explainer page cold, as the person it is for, in its owner's words: "<the `## Reader` row of the
agreement file>". Count on nothing else being known. `<id>` below is the `id` of each section's `<h2>`.

First, before you open the page: you have only each section's glance crop (from its heading down to its first figure, and its
takeaway, nothing unfolded or moved). For each section write one line, `glance <id>: "<the section's step of the
story, in one line>"`. Do not read ahead.

Then open the page, the screenshots and the word table. For EACH section, answer in one line each:

1. After the lead and the figures, can you say in one sentence what the section shows? Quote the sentence you would
   write. If you cannot, that is a blocker.
2. Is there a mechanism you can follow (a small worked case, a number you can check by hand, a check that adds back)
   before any measured result? If a result is stated without why, quote it: blocker.
3. Where a panel is built from another (a covariance from patterns, a variance from strengths), is the link drawn?
   If you had to work it out, name the two panels: blocker.
4. Point at every symbol, curve, kind of mark, axis and number in turn and say what it is, using only the words beside
   it, nothing folded. Name each one you had to guess. Does the caption say what the slider moves?
5. Is any notation mathematically wrong (a function name used as a vector, a symbol for two things)? Is one quantity called by
   two names or symbols, or by an everyday word where the field has a term? Quote it.
6. Does each legend describe every mark in its own panel, and does each colour mean one quantity across the section's
   equation, figures, sliders and text? Name the panel or the colour that does not.
7. Is any text something you skimmed past, or a block you would not read at first glance? Quote its first sentence: blocker.
8. Does any sentence describe an open, unexplained or failed item? Quote it.
9. Is anything shown unfaithfully: a special case presented as the general model (a parameter set to 0 and not said),
   what an arm was trained to presented as what it can express, a comparison or slider opening at a state that hides
   where each arm is at its best, or a score or mean whose object (which form, averaged over what) is unnamed? Quote it.
10. Using only the opening-view crop, with nothing moved, hovered or unfolded: does it show what you wrote for
    question 1? If the claim or a link between panels appears only after moving a control or hovering, name the
    control: blocker.
11. Does any sentence say what another method, paper or library does? Quote each one as a `[small]` point, so the
    builder checks it against its source.
12. Answer the section's questions from the page and the crops only, one line each, as
    `answer <id> <n>: <your answer>`; write `cannot tell` rather than guess.
13. Quote each sentence that says what something is not or does not do, or scopes 'X but not Y'. Each is `[small]` with its
    positive rewrite after '=>'. The rewrite keeps the claim exact. A count or a measured negative result is restated as
    what was measured (rule 17), never softened.
14. Attractive: is a quantity drawn in two colours, or are two quantities in one colour? Is there a figure whose text you
    cannot read in the narrow crop, an equation line you cannot take in at a glance, a mark or animation that carries
    nothing, or a dense table in the opening view? Name it: blocker.

For each section name the one change that would most help a first-glance reader, as `- [small] <id>: <what> => <fix>`, or
write `change <id>: none`.

Then, for EVERY item of the fix list, one line: `fix <n>: yes, <place>`, `fix <n>: no, <place>` or
`fix <n>: outside <section that carries it>, <place>`. `outside` is only for an item that no section of this page is meant
to carry. An item about the whole page, or about how the text reads, is never `outside`. There is no `partly`: say `no`.

Write the report as a file whose first line is `page: <fingerprint>` (given with the page), then for each section its
`read`, `glance` and `answer` lines (`read <id>: <crops opened>; message: "<your sentence from question 1>"`), then the
`fix` lines, then one line per point, however small: `- [open] <id>: <what, with the quote>` for a blocker (a reader cannot
follow the section, or something on it is wrong), `- [small] ...` for the rest, blockers first. For a point an earlier
report raised, check it on this version and write `- [fixed]` or repeat it. With no point at all write `no points`. Do not
suggest new content beyond fixing what you found.

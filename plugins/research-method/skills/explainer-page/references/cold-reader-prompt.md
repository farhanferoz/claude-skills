# Cold-reader prompt for an explainer page

Give a fresh agent this prompt, the page's path, the rendered crops (the opening view and both slider ends), the fix
list and each section's questions from `<page>_questions.md`, without their answers. It has not seen the conversation.

---

You are reading an interactive explainer page cold, as its owner will: a researcher who knows the field but not this
model's code. Open the page and the screenshots. For EACH section, answer in one line each:

1. After the lead and the figures, can you say in one sentence what the section shows? Quote the sentence you would
   write. If you cannot, that is a blocker.
2. Is there a mechanism you can follow (a small worked case, a number you can check by hand, a check that adds back)
   before any measured result? If a result is stated without why, quote it: blocker.
3. Where a panel is built from another (a covariance from patterns, a variance from strengths), is the link drawn?
   If you had to work it out, name the two panels: blocker.
4. Point at every symbol, curve, kind of mark, axis and number in turn and say what it is, using only the words beside
   it (not the folded list). Name each one you had to guess. Does the caption say what the slider moves?
5. Is any notation mathematically wrong (a function name used as a vector, a symbol for two things)? Quote it.
6. Does each legend describe every mark in its own panel, and does each colour mean one quantity across the section's
   equation, figures, sliders and text? Name the panel or the colour that does not.
7. Is any text something you skimmed past? Quote the first sentence of it.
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
    `answer <section> <n>: <your answer>`; write `cannot tell` rather than guess.

Then list the fix list's items and say for each whether the page now does it (yes / partly / no, with the place).
Write the report as a file whose first line is `page: <fingerprint>` (given with the page), then one line per section,
`read <section>: <crops opened>; message: "<your sentence from question 1>"`, then your `answer` lines, then one line per point,
however small: `- [open] <section>: <what, with the quote>` for a blocker (a reader cannot follow the section, or something
on it is wrong), `- [small] ...` for the rest, blockers first. For a point an earlier report raised, check
it on this version and write `- [fixed]` or repeat it. With no point at all write `no points`. Do not suggest new content beyond fixing what you found.

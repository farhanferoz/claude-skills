# The voice (stage 6)

The plain draft is finished and checked first, in the field's own terms. This pass changes the wording and nothing else.

## What a rewrite can reach

Published tests find that example passages carry a style better than a description of it, and that they work well for
structured prose and less well for personal writing. None tests a whole paper. In our own small test with one author, a
rewrite with ALL of the author's passages of the kind beside it was taken for the author's own when read alone; with
four passages it was so less often. Set side by side with the author's own version it was still found out. So the test
that counts is how much the author changes in the first introduction. If it is most of it, stop and ask them what is
wrong before the rest is rewritten.

## The pass

1. **Passages.** From the library's `prose.md` files take every paragraph of the kind at hand (introduction, method,
   results, limits), leaving out paragraphs that are mostly formulas. A sample (heading "Sample") has no sections: its
   paragraphs serve every kind, after those of the papers. With a few snippets alone, tell the author that the rewrite
   will resemble them less. The author confirms once that a passage is their own
   writing: a paper they led may hold a co-author's section. The confirmed ones stand in `voice/passages.md`.
2. **Rewrite**, one kind of paragraph at a time, with all passages of that kind in the brief:

   > Paragraphs that one scientist wrote, from the [kind] of their papers: [passages]. Rewrite the paragraph below as
   > this scientist would have written it: their openings, their way of joining sentences, sentence length, choice of
   > words, how they hedge and how they report. Take over habits, never a phrase of the examples that carries content,
   > and no mistake of grammar or spelling. Keep every technical term as it is. [The guard paragraph of SKILL.md.]
   > [The author's confirmed habits.] Give the paragraph only.

3. **Hold it against the plain text:** `paper.py compare PLAIN VOICED`. Mend every refusal. Look at every added word of
   cause or weight: rewrites add "this is due to" where the plain text gave no cause, in spite of the guard paragraph.
4. **Lapsed claims** go to the claims reader on changed sentences (`readers.md`).
5. **The introduction goes to the author alone.** They edit it. Then the rest.

## Habit against house style

The plain style stands until the author has decided. List each conflict once ("your papers open with ..., our draft
does not"), with a recommendation, and keep the answer in `voice/habits.md`. In matters of taste (word choice, openings,
sentence length, punctuation) recommend their habit. A rule of the venue, a rule the author gave, and the pages agreed at
stage 3 stand above any habit.

## Learning from their edits

Keep the text before and after in `voice/edits/<paper>/`. Only what the author changed counts. A corrected fact is no
habit. A change seen once waits for a second one. Then the author confirms it, in one line, and it moves to the confirmed
part of `voice/habits.md`.

## Whose voice

Only the one named in `paper.toml` (`voice`), and only from that author's folder of the library. Another author's
passages are never read for it. A voice is written only for a paper whose author asked for it and is named on it.

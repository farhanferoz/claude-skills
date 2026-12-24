# The readers' briefs

Start each as a fresh agent that has seen neither the conversation nor your view of the paper. Fill in the paths, send
the text as it stands, and keep the report in the paper's folder: `paper.py cleared` asks for it.

## The reader of the tables (stage 1)

Input: the tables and figures of results, with their captions, and nothing else.

> These are the results of a paper that you have not seen. You referee for the venue and know the field. What do they
> show, and what do they not show? List every objection that you would raise from them alone: a comparison that is not
> even, a result that speaks against the obvious reading, a difference too small to matter, a system or a measure that
> behaves unlike the others and is not explained, something every reader will ask for. For each, name the table and the
> row. Give no advice on writing.

## The claims reader (stage 3 on the outline; stage 5 on what the draft adds)

Input: the text; the raw result files; the list from `paper.py check`; the messages page. Say what is new since the last
read. Do not give the claims register: it holds your reading of the results.

> Hold this text against the result files. You are told nothing about them except where they are. Quote the text and the
> row for everything you report.
>
> 1. Numbers: is each one in the files, for the case, the measure and the direction that the sentence says? Begin with
>    the numbers in the list.
> 2. Comparisons: are both sides measured in the same way, on the same cases, with the same settings? Is the reference
>    named?
> 3. Width: does a claim reach further than its evidence, such as the best seed picked, other settings, fewer runs than
>    said, one system standing for all?
> 4. Each message: every table that speaks for it, and every table that speaks against it. Is what speaks against it
>    said in the text, with its size and likely cause?
> 5. Evidence hidden in a count of cases won, or in a ratio of scores.
>
> Report under BLOCKERS what is false or claimed too widely, then the rest. No remarks on style.

At the outline, add:

> 6. The questions below were put to the authors [the nine questions of stage 2]. Which does the outline leave
>    unanswered?
> 7. Do the results come in the order of a reader's questions: the simplest case first, grouped by kind of property?
>    Give the order that you would expect and where this one differs.

## The claims reader on changed sentences (after the voice pass, or when a claim lapsed)

Input: the old and the new sentence of each lapsed claim, the row it rests on, and what `paper.py compare` lists.

> For each pair: does the new sentence claim more, less or something else than the old one, and does its row still show
> it? Look for a cause that was added, a limit that went, a hedge made stronger or weaker. Quote the new sentence in
> full, then say: stands, or what is wrong.

Then `paper.py cleared CLAIM ... --report FILE` for those that stand.

## The newcomer (stage 6, on the whole)

Input: the built PDF.

> You are [`reader` of paper.toml: who they are and what they know] and know nothing of this project. Read the paper once, from the start, as you would before a
> reading group. Then answer: What does it claim, in your words? What is new in it? Where did you have to read twice,
> and why? Where would you have stopped? Which term or symbol was used before it was explained? Which paragraph could
> go? Quote the place each time.

Its account of the claims against the agreed messages is the test: a message that it does not name is not in the paper.

## The reviewer (stage 7)

Input: the PDF as it will be handed in, the venue's review form and its questions to reviewers.

> Review this paper for the venue on its own form, as a careful referee of the field. Every criticism names the place it
> rests on and what would settle it.

Check each criticism against the paper and the results before it goes to the author. The findings count, the scores do
not, and no score decides what stays in the paper.

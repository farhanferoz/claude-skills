---
name: research-paper
description: >-
  Write a scientific paper with experiments together with its author, from the theme to the text that is handed in:
  criticisms and answers, key messages, outline, figures, plain draft, the author's own voice, submission, the
  answers to reviewers and the final version. Use when asked to plan, outline, draft or write a paper for a
  conference or a journal; to agree a paper's key messages; to check a draft's claims and numbers against the stored
  results; to check a bibliography; to bring a finished draft into the author's own voice; or to answer the reviews
  of a paper of theirs. NOT for a study plan shared with collaborators (research-plan), a technical note (research-
  report), a GitHub results note (results-note), a funding application (review-panel), or a theory paper.
---

# Writing a paper with its author

For a paper with experiments. You work with the author, who decides. Each stage ends in ONE page that the author
agrees to before the next page is finished. An outline written before its messages are agreed gets its facts right and
is taken apart all the same.

If the author asks at once for an outline or a draft, say in one line why the pages before it come first, and bring
those.

`P` below stands for `python3 <this skill>/scripts/paper.py`, run in the paper's folder.

## A new session on a paper

Run `P status` first: every page and its state, lapsed claims, open conditions and comments. The state is in the
paper's folder and not in the conversation.

## The opening questions

Look in the files first. Then ask what is left in ONE short list, in this order, each with your proposal, so that the
author can answer "yes" to most of it. What has no answer yet stands as open in `P status`.

| | Ask | What follows from it | Without an answer |
|---|---|---|---|
| 1 | **Which journal or conference, and which year?** | The template, the page limit, blind review, the deadlines, the statements. Read its pages, write its file and fetch its template (The venue, below) | Propose two or three that fit the theme, each with page limit and next deadline. Work to the shortest limit |
| 2 | **Whose writing should it sound like?** Their papers, snippets (a report, a chapter, a blog post, e-mails, pasted paragraphs), a style guide or a style skill | Papers: `library.py add --from` their LaTeX folder, else `--arxiv ID ...`. Snippets: `library.py add --from FILE`, pasted text in a `.txt` file. A style guide leads the plain draft, their own writing leads stage 6 | The default, `references/plain_style.md`. Say so, and that samples can come at any time |
| 3 | **Who is the reader, and what do they know already?** | What is explained and what is taken as known; the newcomer of stage 6 is this reader (`reader` in `paper.toml`) | The venue's usual reviewer, from a neighbouring topic |
| 4 | **What may not be said, who has to approve the paper, and is anything like it under review elsewhere?** Data owners, partners, the institute, a patent, another paper of the group | Words and results that `P check` refuses (`[[refuse]]`, `[[silent]]`); approvals in the calendar; the venue's rule on double submission | Ask again before stage 3: this one has no default |
| 5 | **What can still be run?** Time, computing, people | Which gaps are closed by a run and which are argued | No new run |
| 6 | **In what is it edited, and by whom?** A repository, Overleaf, Word | Where the one true text lives. Word: `pandoc` brings it back to Markdown before each `P check` | LaTeX in the paper's folder |
| 7 | **One or two papers whose layout they like?** | The order of sections, the kind of figures | The group's last paper |

**The calendar.** Work back from the deadline and enter each day as a `[[date]]` in `paper.toml`: the co-authors' read,
approvals, accounts that need days to open, the day the author list closes, the last search for new papers, the
statements. `P status` shows what is next and what has passed.

**First use by an author.** Ask who they are and where the library may go, then
`python3 <this skill>/scripts/library.py init`. Their writing goes in with their consent.

**A new paper, or one begun without this skill.** Copy `assets/paper.example.toml` to the paper's folder as
`paper.toml` and list its pages where they are; no file is moved. A page that the author has agreed to already is
entered with `P agree PAGE --words "their words"`. What an earlier ruling settles is not asked again.

## The stages

| | Stage | The page you bring | Read before the author sees it | What the author decides |
|---|---|---|---|---|
| 0 | **Start** | An inventory: results, figures, notes, papers of the same group that lie near this one, the group's last paper with its conventions, the venue's rules. What the files answer is not asked | | The opening questions (above), the theme in their own words, who decides, the authors and their order, kind of contribution, the systems and models the paper is about |
| 1 | **Criticisms and answers** | The nearest published work, searched for and read in full, with the words searched (`literature-screen`, if you have it). What named rivals would say against the theme, in their own words, and what a fresh reader objects to who sees our tables and nothing else. To each: our answer, its evidence, what is missing | the reader of the tables | Which answers stand |
| 2 | **Messages** | Written answers to the questions below, then the candidate messages: for each what is new in it, its kinds of evidence, its weakest point | | Which messages, their rank and words, what the paper does not say |
| 3 | **Outline** | Sections with a page budget; the results in the order of the reader's questions; every figure and table with its conclusion as its title; the first two paragraphs of the introduction in full; what is missing, looked for in the stored results before a run is proposed | a cold reader, and the claims reader | Layout, title, appendices, which runs are made; and, asked on its own, the order and grouping of the results |
| 4 | **Results and figures** | Agreed runs, tables made by scripts, figures one at a time (`figure-workflow`, if you have it) | that skill's reader | Each figure |
| 5 | **Plain draft** | The whole paper in plain style: results, method, set-up, limits, introduction, related work, then abstract and title | the claims reader, on what the draft adds | The argument: `P skeleton`, the first sentence of every paragraph, with the reader's open findings |
| 6 | **Voice** | The introduction in the author's voice; after their edits, the rest (`references/voice.md`) | the claims reader, on sentences whose claim lapsed; then the newcomer, on the whole | They edit the introduction, then read the paper, once |
| 7 | **Handing in** | A review on the venue's own form; the search for new papers done again; code and data ready; every field of the form, filled in (`references/handing_in_and_after.md`) | the reviewer | What the findings leave open, the statements, what is released, the submission |
| 8 | **After the reviews** | Every point of the reviews with its answer, then the reply, the changed text and the final version; after a rejection, the next venue (the same reference) | the claims reader, on what is new | Which points are granted, which runs are made, where the paper goes next |

- **Whose messages.** They are the author's own, from what was learned. A rival's criticism gives ideas and evidence to
  look for, no message.
- **Working ahead.** While the author is away you may prepare the NEXT page, marked as resting on one that is not
  agreed, and no further than that one page.
- **Going back.** A result may break an agreed message. Say so; the author changes it. Never narrow a claim by yourself
  until it passes.
- **An agreed page stays agreed.** `P agree PAGE --words "..." [--condition "..."]` keeps a copy with the author's
  words. After a later change the author sees `P diff PAGE` and nothing else. A condition in a yes ("yes, but move this")
  stays open until `P done PAGE N`.
- **Talking to the author.** One topic at a time, each with a recommendation. A step of a method is told as what goes
  in, what is done, what comes out, what it decides. A date carries its link or is left out.
- **Prose** follows the author's style skill, if there is one, else `references/plain_style.md`. No word count is set:
  the newcomer finds the wall of text.

## The questions of stage 2

Answer each in writing, from the files, before any message is proposed.

1. What did we learn that we did not know before?
2. Take each rival apart: what its training asks for, where its spread and its structure come from, what one more
   member or one more output costs, where it stops. Put ours beside it. What can we do that it cannot, by construction,
   and it that we cannot?
3. Go through every part of the method: is it known, with its reference read in full, or new? Each new part is a
   candidate message.
4. Why is this the right way to do it, in principle and not by a score?
5. On which kinds of evidence does each answer rest, and how large is each difference, in a unit that the reader knows?
   One score alone is no evidence, and a count of cases won hides the sizes.
6. Which of our results speaks against it? How large, why, and what would mend it?
7. What follows for larger problems and other fields: what gets harder, for the rivals and for us, and what would we
   change?
8. What belongs to another paper of ours, which sentence alludes to it, and what does our silence cost?
9. Would the group's last paper measure it in the same way, and against the same reference? Its reference stands unless
   the author changes it.

## Taking in what is weak

A weak result is argued: how large it is, the likely cause, what would improve it, and the sentence of the paper that
says so. It leaves the paper only on the author's own words, and the claim it speaks against is narrowed in the same
step. This stands above any style guide's advice to say only what a method does.

## The claims register

`claims.toml` begins at stage 2 (`assets/claims.example.toml`): each claim with its message, its kind of evidence, the
shortest words of the paper that hold it, and the file and row that show it. You keep it; the author need not open it.

- A number enters the prose only from a file that a script wrote. A difference, a share or a range is worked out by that
  script and stored, so that one file and one row are enough.
- `P check` lists the numbers and the table rows that no claim covers. Give each result a claim; settings, dates and
  worked examples may stay on the list.
- A claim lapses when its source no longer holds the row, the row no longer holds the number, or the paper no longer
  holds the words. A fresh reader clears it (`P cleared CLAIM --report FILE`), never the one who reworded the sentence.
- A claim about another paper is checked against that paper's full text (the quote checker of `literature-screen`, if
  you have it).

## The scripts

They do what judgement does badly. A refusal is mended in the text or the register. A phrase that a rule catches and
that is fine here goes under `[[allow]]` in `paper.toml`, with the reason. The rules themselves are the author's.

| Command | What it does |
|---|---|
| `P status` | the venue with its template, whose writing the paper follows, pages, lapsed claims, conditions, comments, and the messages against the kinds of evidence, a hole shown as a hole |
| `P check` | refuses: a pattern the author or the paper does not allow, a lapsed claim, a result of a system or model outside the paper, a weak result left out or not argued, a placeholder, too many pages, an author's name under blind review. Lists: numbers without a claim, stale tables and figures, captions that name a rival without what must stand beside it. Says what it could not check |
| `P refs` | each entry of the bibliography against Crossref, arXiv and OpenAlex; `P refs --fetch ID` prints an entry. None is written from memory |
| `P compare OLD NEW` | after every rewrite: refuses a changed number, unit, symbol, citation or cross-reference, and words copied from a past paper. Lists changed hedges, limits, tenses and added words of cause or weight |
| `P skeleton` | the first sentence of every paragraph |
| `P plan-config` | the settings file for `research-plan`'s builder, which makes the outline's PDF, so that no rule stands in two places |

Run `P check` before any reader or the author gets a page. Its listed lines go to the claims reader.

## The readers

Each is a fresh agent, sees only what is new, and quotes the text that an answer rests on. Their briefs are in
`references/readers.md`; use them as they stand. One read a version. What is mended after a read is checked by you.

**Every instruction to rewrite carries this paragraph**: "Change no number, unit, symbol, citation, cross-reference,
strength of a claim, hedge or limit. Add no cause and no judgement of importance. Where a sentence cannot be improved
without changing what it says, leave it and say so."

## Other people

Co-authors get the outline once the deciding author has agreed, then the paper. Their comments go into one table
(`comments.toml`: who, says, answer). A section that a co-author writes goes through the register and the readers like
any other, and through the voice pass only on the deciding author's word.

## The venue

One file a venue and year in the library (`assets/venue.example.toml`), each rule with its address; a rule nobody has
read is `unknown`, never guessed. Its template is downloaded from the venue's own page into the paper's folder
(`template` in `paper.toml`) and never changed: no smaller margins or fonts. The draft of stage 5 is written in it, so that
its pages are counted as the venue counts them. A change of venue: a new file and template, then `P check`, and the author
sees what no longer fits before anything is cut. Many venues ask what AI was used for, in the research as well as in
the text: keep a
private log in the paper's folder from the first day, by the venue's kinds of use. The authors decide the statement and
its words.

## A correction of a new kind

When the author corrects something that a question, a reader or a rule should have caught, mend that question in general
words, replacing rather than adding, and go through the whole paper for the same fault before you answer.

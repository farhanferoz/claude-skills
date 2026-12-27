---
name: compute-application
description: >-
  Procedure for applying for computing time or cloud credits: a supercomputer allocation (EuroHPC, a national centre,
  the UK's AI Research Resource, INCITE, ACCESS), a GPU grant, or a cloud provider's research credits. Use when asked
  to find, compare, draft, rewrite or check such an application, to justify node hours or GPU hours, or to say why a
  machine fits. Not for research funding (review-panel checks
  those) and not for entering finished answers into a portal (form-fill does that).
allowed-tools:
  - Read
  - Write
  - Edit
  - Bash
  - Agent
  - WebSearch
  - WebFetch
---

# Compute application

The writing is rarely what costs the time. These cost it: the judge and the real form looked up after the first draft,
numbers sent out before anyone checked them, people and length settled last, and the same facts collected again for each
application. So the order below is the method. Do not start a step before the one above it is done.

## Files

One folder for each application, with:

- `application.toml`: the rules sheet, the people, and what is asked for (copy `templates/application.toml`);
- `form.md`: the text, one `## ` heading for each field of the form;
- the programme's rules and the pages of its form, saved.

One **facts file** for all applications, kept private (start from `templates/facts.md`): people, standing rules, awards,
speeds, memory, scaling, machines. Each value has its basis, source, and date.

`C = scripts/check_application.py` in this skill's folder. `C application.toml` checks one application and its facts
file, and `C --facts facts.md` the facts alone. It proves that a number stands in the words quoted from its source. It
cannot tell whether those words mean the same thing: that is yours, and the reader's.

## 1. The rules sheet

From the programme's own pages and its real form, never from a summary or another tool's brief:

- **Who judges**, and by what, in the programme's words. The centre's engineers judge the fit to the machine, and often
  read no science at all. A panel judges the science too. Everything after this depends on the answer.
- **The form's real fields and limits.** Forms change between rounds. If only a signed-in applicant can open the form,
  ask for that now. A form-filling skill, if you have one, can list the fields without saving anything. Save the pages:
  the checker looks up each field of the sheet in them. It cannot see a field that you left out, so list every one.
- **The machine's own limits,** from the centre's pages: longest job, nodes a job, storage, internet on the compute nodes.
  The programme's guidelines can be out of date: one gave 24 hours a job where the centre allowed 12.
- **The programme's other routes.** A page about one route often leaves out another that gives more.
- Who may lead, how long their contract has to run, how many applications a person or team may have, whether links are
  allowed, the length, the deadline with its time zone, and how long the answer takes.
- What applicants owe later: a report, reviews of other applications, an acknowledgement. What the judges see of your
  past use: hours left over from an earlier award need a sentence of explanation.

To choose between programmes, compare the hours that each gives for the work of applying, and the wait.

## 2. One list of questions

Ask the applicant once, in one numbered list, with a recommendation for each: the project, the machine, who is on it,
each person's time, and the length. Read the facts file first and leave out what it answers. Do not draft before the
answers are there.

The plan's working days have to fit the people's time: three months at half time are about 32 working days.

## 3. The facts

- A number goes in only from the facts file. One that is missing is measured, on the machine asked for or the same kind,
  or it is marked as calculated or planning, in the text as well.
- The source of a measurement is its log or record, not an earlier application that quotes it.
- A result lapses when its data, protocol, or code path changes. Look at the dates before reuse.
- Claims of readiness are facts too: name the run, the file, or the release. Code in a private copy is not released.
- Reuse facts, never paragraphs. Some centres name pasted text as a fault.
- Run `C --facts` first. A value that has left its source is corrected before it is used.
- Overlap with applications already submitted gets two sentences where the form asks for it, and no more work.

## 4. The machine case

A table with one row for each need: what the code needs, how much, and what the machine gives. **One thing in a cell.** The
calculation behind a number goes into an evidence file of our own, and the text says only "calculated" or "measured".

- Give each need beside the time of one training step or one unit of work. A feature that saves a few per cent goes out:
  an engineer reads praise for a part that the code does not need as a reason to refuse.
- Then the next smaller machine, and each other machine on offer, including your own: what happens there, with your own
  numbers. Try to break this answer yourself. A trick that saves memory in your plan may also make the work fit there.
- Check the chip. Software that has run on one maker's GPUs only is not ready for another's, and moving it is a project
  of its own.
- Show the speed you start from, not the efficiency alone, and only scaling curves of your own code.

## 5. The hours

Each thing asked for is one `[[request]]`: node hours, storage, money. Every line in it is a number of runs, times nodes,
times the amount for each, with the source of the unit and the reason for that many runs and not fewer. A line without a
count needs its reason. In a development project, a whole training or a full-size simulation reads as a production run:
keep the fewest, and say which question each one answers. A reserve is counted too: what can go wrong, and what it
would cost. The checker prints the share of the reserve and of such lumps, and an estimated single run is a
lump too: they are what an assessor cuts first.

The table of runs in the text has to give the same amounts as the form. Order the steps so that a smaller award can be
cut from the end, and give each step a "done when" that can fail.

## 6. The text

Write in the form's fields, with the judge's first criterion first and the science short. Each field stands alone: the
assessor sees no draft, no other form, and no note of ours.

**The title and the summary are for a stranger.** The title says what will exist at the end, in words that an engineer
outside your field uses. Neither holds the name of your model or method: say what it does. The summary gives, in this
order, the problem, why it needs this machine, what will be built, and what is left at the end. Put the terms that only
you know into `our_words`, and the checker refuses them there.

**Plain words must not change the project.** Before the first rewrite, agree with the applicant on the few plain words that
make the project this one, such as "probabilistic", and put them into `must_say`: the title and the summary each keep
them. When a name of ours goes out, what it stood for stays in: in the summary, in the description of the code, and in
the tests of the plan.

**The rest is for engineers, in their words.** Plain does not mean vague. Where the trade has a term, use it: distributed
training, model and data parallelism, all-reduce, parallel efficiency, strong and weak scaling, held-out data,
throughput. "The error" and not "how wrong", "resolution" or "scale" and not "size". `references/engineers_terms.toml`
lists phrases that a colleague marked, and the checker refuses them. No sentence leans on a bare "it", "this", or "they"
from the sentence before (one in a field is a note, two are refused). Whether numbers are measured or calculated is said once at the start of a field, and a field
with a label on every number is refused. Each heading, table row, and plan step is understood alone, and a step from one
topic to the next has its linking sentence.

**Explain every name where it first comes, in the whole text.** Software, data sets, projects, machines: a few words say
what it is, and our own software has its link. Each gets a `[[term]]` in the sheet. The checker refuses a name without one,
in every field.

**Say whose machine it is.** A shared or borrowed machine has an owner, and the text gives the owner and our access. The
checker refuses "our own node".

**Say each fact once,** where the assessor needs it to decide. Whatever does not change the decision stays out, however
true.

List the numbers that carry the argument as `[[figure]]` entries. A field that only the applicant can fill gets
`applicant = true`: it is listed as open, and never invented. Run `C application.toml` after each change until nothing
fails, and read its notes.

## 7. Two reads: a stranger, then the assessor

Before the applicant sees the text, and before it is posted anywhere.

**First, a stranger at first glance.** Give `references/first_glance_brief.md` and the text, and nothing else, to a fresh
reader: an engineer who does not know you or your field. The reader says what is built, why here, and what got in the way,
lists every name left unexplained and every doubtful sentence, and ends with a verdict. **Both lists have to be empty,
whatever the verdict.** Mend everything in them, by cutting before adding, look for the same fault in the rest of the
text, and give the mended parts to another fresh reader. One text of ours was handed over as CLEAR with four unexplained
names that the same report had listed, and the applicant found them. A number check cannot stand in for this read either:
an application of ours passed one with a title that nobody outside the team could follow. Save the report and name it in
`first_glance`.

**Then the assessor's role,** which recomputes the numbers:

1. Write the fact tables alone to a file: `C --facts facts.md --evidence evidence.md`. The facts file itself never goes to
   a reader: it holds people and rulings.
2. Use the `review-panel` skill with one reviewer, run as an agent and not through another company's tool. The run config
   goes into the application's folder, with PROFILE, FUNDER_CALL, FUNDER_TEXT, SECTION_MAP, DOCUMENTS, and a ROSTER of
   one. List `evidence.md` with `role: evidence`, so that the reader can recompute the numbers.
   - A centre's technical check: the profile `hpc_technical_assessment`.
   - A cloud provider's credits: the same profile, with REVIEWER_ROLE and AREAS replaced by the provider's own.
   - A peer-reviewed call: the profile of that call.
3. With one reader you are the moderator: check each point against the text and the source.
4. Mend what holds, in one batch, and run `C` again. **The answer to a question goes into the evidence file.** It goes into
   the text only if the assessor cannot decide without it, and then it replaces something. Texts grow by one sentence for
   each question until nobody can read them.
5. A second read only if the case itself changed, and then only of what changed.

**Then you, against the version before.** Neither reader knows the project, so neither can see what a rewrite lost or made
untrue. Put the old and the new text side by side and list what went out. Whatever describes the project goes back in, in
plain words, and the applicant is told of the rest at the handover. Check each sentence about the world outside the text (who
owns a machine, what has run, what is public) against the facts file. One rewrite of ours was cleared by both readers with
"probabilistic" gone from the title and a university's machine called "our own".

## 8. A colleague's feedback

Judge first, change second.

1. Save the comments as they came. Read every page as a picture too: hand-written marks are in no text layer.
2. **Do we agree?** One table, one row for each comment: Comment, Agree, Why. The measure is the programme's criteria and
   who judges, from the rules sheet, and not politeness to the colleague. Three answers are normal: yes, in substance
   (the fault is real and the proposed word is not the right one), and no. A comment against something that the call asks
   for in words is a no, with the line of the call, and usually still asks for a shorter version.
3. Check each comment about a fact, a library, or a machine at its source before agreeing or disagreeing. Where the
   colleague is right about the fact and the text did not need it, the sentence goes out, and the answer goes into the
   evidence file.
4. **What do the comments have in common?** Under a heading "The pattern", in the same file: the few rules behind them. A
   colleague marks examples and not every case.
5. Apply the rules to the whole text, in one pass, and to every other open application of the group. Compare the numbers
   of the old and the new text: none may go out or come in without a reason.
6. Whatever a program can see of the pattern goes into the checker or its list of terms, tried on the text before the
   feedback (it has to fail) and after (it has to pass).
7. Enter it as a `[[feedback]]` in the sheet. Then the first-glance read again, of what changed.
8. The applicant sees the table, above all each no, together with the new text.

## 9. Handing over, filling, and after

- Hand over the text with the list of what is still the applicant's: open fields, decisions, declarations, and the
  submission. Once those are in, `C application.toml --final` has to pass. Never submit, and never invite people through
  a portal.
- A form-filling skill (`form-fill`, if installed) enters the text. Then save the text as submitted, with the form's own
  export, in the application's folder.
- Write the request into the facts file under "Applications and awards". After an award, add its end, the hours left,
  the date from which a top-up can be asked for, and the date of the final report.
- A small development or benchmark award is the place to measure what the next, larger application needs: apply for one
  well over a month before the large call closes, and put those measurements in its plan.
- Whatever went wrong goes into the facts file as a standing rule, or into the checker as a test.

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

A table with one row for each need: what the code needs, how much, and what the machine gives.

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
count needs its reason. The checker prints the share of the reserve and of such lumps, and an estimated single run is a
lump too: they are what an assessor cuts first.

The table of runs in the text has to give the same amounts as the form. Order the steps so that a smaller award can be
cut from the end, and give each step a "done when" that can fail.

## 6. The text

Write in the form's fields, with the judge's first criterion first and the science short. Each field stands alone: the
assessor sees no draft, no other form, and no note of ours. List the numbers that carry the argument as `[[figure]]`
entries. A field that only the applicant can fill gets `applicant = true`: it is listed as open, and never invented. Run
`C application.toml` after each change until nothing fails, and read its notes.

## 7. One read in the assessor's role

Before the applicant sees the text, and before it is posted anywhere:

1. Write the fact tables alone to a file: `C --facts facts.md --evidence evidence.md`. The facts file itself never goes to
   a reader: it holds people and rulings.
2. Use the `review-panel` skill with one reviewer, run as an agent and not through another company's tool. The run config
   goes into the application's folder, with PROFILE, FUNDER_CALL, FUNDER_TEXT, SECTION_MAP, DOCUMENTS, and a ROSTER of
   one. List `evidence.md` with `role: evidence`, so that the reader can recompute the numbers.
   - A centre's technical check: the profile `hpc_technical_assessment`.
   - A cloud provider's credits: the same profile, with REVIEWER_ROLE and AREAS replaced by the provider's own.
   - A peer-reviewed call: the profile of that call.
3. With one reader you are the moderator: check each point against the text and the source.
4. Mend what holds, in one batch, and run `C` again.
5. A second read only if the case itself changed, and then only of what changed.

## 8. Handing over, filling, and after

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

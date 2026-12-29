---
name: training-change-checks
description: Use when a new model, loss, estimator or uncertainty calculation is designed, before any of it is built (analysis first, on a reduced problem); when a training run fails, stalls or misses its prediction and the cause must be found; when planning the next run of such an investigation or reporting one to the owner; before a change to how a model trains gets its first long run (a new or changed loss, parameterisation, normaliser or centring, bound or clamp, optimiser or schedule); before building a second fix for a training failure; and when choosing a toy or benchmark to validate such a change.
---

# Training change checks

## Overview
A training failure is solved by analysis on the smallest problem that keeps its mechanism, not by a search of
settings; and a change to how a model trains meets its hardest case in minutes before it gets hours. A long run
that fails costs hours and reports only that it failed. A long run is never a change's first test.

## Designing a model, loss or estimator: analysis first
A standing rule for statistical, mathematical and learned models in every project. Done before the code, written in the
design note, each step in a few lines; steps 1 and 2 before anyone is sent to write or review a design.

1. **The idea in its owner's steps.** What the model takes, does, scores and gives, numbered, in the owner's terms. A
   step left open, or that the designer would do otherwise, stands beside it as a question. The owner's yes to these
   steps comes first; "go ahead" is not a yes to a step they have not seen. Meanwhile only work that fits every reading
   of the idea goes on.
2. **Why its class fails where it fails.** The nearest relatives, those that work and those that do not, and the failures
   taken apart: what the objective rewards and ignores, what the model cannot hold, what the data lack, what training or
   drawing needs. For each cause: the evidence, whether this design answers it, what a relative that works does instead.
   "Nobody has made this work" opens this step and never closes it.
3. **Reduce.** The smallest setting that keeps the question: one input, a known noise law, exact probabilities, linear
   parts, unlimited rows. Say what was left out.
4. **Derive.** What the design converges to with unlimited data, and whether that is the thing wanted; what limited rows
   cost (bias and variance); the gradient each part receives; the special cases that must give back a known model. For
   every part taken over from another model: the reason it had there, and whether it holds here or another part now
   does its job. The simplest form that keeps the reasons wins.
5. **Compute the room.** With exact quantities on the real problems' own laws, nothing trained: the most the design can
   gain over the simplest rival, by problem and by setting. No room, no build, and no place among the test problems.
6. **Apply it.** What the maths settles goes into the design as settled; what it leaves is the list to test. Work ONE
   input through on paper, from what goes in to the answer and its uncertainty: where each number comes from, what is
   assumed, where it fails (the form in the `results-note` skill's `references/reader_brief.md`, steps 1 and 2). A step that
   cannot be filled in is not designed.
7. **Fix the comparison.** A few problems, small to large, with room, the true answer where one is known, and their cost
   on the machine at hand; the simplest rival and step 2's relatives on equal terms; the project's whole set of scores.
8. **Predict, then test small.** The prediction in numbers with its assumptions, then one small trained case before the
   full build or study. A miss is traced to the assumption that broke (steps 7 and 8 of the loop below), and the note says so.

**Two readers before the owner sees it.** Any new or changed method, in chat too. A separate reader without the session's
history answers `references/proposal_question.md` on the text, the owner's list and the page of what is settled (both
written from the project's rulings by `references/list_question.md` and `references/settled_question.md`, renewed when
rulings are added). Mend what it names. If it says STOP, a second reader answers `references/stop_question.md`: FORCED
ends the proposal; OPEN goes to the owner with the objection as its first line. It finds what the owner has objected to
before, not what he would say for the first time.

One review, after the owner's yes, of what is new; it asks first whether the design does the agreed steps.

What skipping cost: trained probabilities broke an assumption that held for exact ones, and turned the best of three
estimators into the worst (step 8). A design was written and read twice for a map its owner had not meant (step 1).

## Diagnosing a training failure: the analysis loop
Before each step, write the one question it answers and the plan item it serves. Anything else that comes up goes
on the list, not into a run.

1. **Facts from the records.** Every number or claim about a past run comes from a record opened now (its result
   files, the findings note), cited. Memory is not a source.
2. **Reduce and derive.** Take the smallest problem that keeps the mechanism (sizes known, noise known, labels
   told where they are not the question) and derive how it trains: the gradient or the flow, with a prediction in
   numbers. List the derivation's assumptions in the findings note, each with a status (open, held, broken).
3. **Review before building.** Test a design or a theory against stored data, or in seconds on a small case,
   before code is built or a job runs. A design is not "established" until that check has run.
   A number carried over from another system or another size is checked on stored data, or on a made-up case of
   the right size, before a run is planned on it.
4. **Plan each run on paper, in the note, before it runs:** what the analysis says; what the run changes and what
   it holds fixed; what you look for; the prediction in numbers; what you do with each possible result; why this
   is the cheapest run that answers it. No run without one. One run per question in flight; no chain of probes
   before the cause is analysed.
5. **Isolate.** List the pieces that can fail and make one exact at a time (the true noise, a fresh network, a
   fixed gate, the labels told); see whether the rest works. An exact piece is a diagnostic, never a candidate.
6. **Measure the floor first.** Before chasing an error down, measure the limit nothing can beat (the noise; the
   routing limit with the answer told). The target is the room above it; a result at the floor is finished.
7. **Record against the prediction at once:** each prediction held or failed, per seed, numbers from the record.
8. **Trace a failed prediction; do not judge the direction.** Find, from the data, which assumption broke, before
   any recommendation; the next step tests that piece. A direction is dropped only when its theory is shown
   wrong, never on one end-to-end comparison. What worked stays the baseline until a replacement is shown on the
   same setup.
9. **A cause is a candidate until its check has run.** Name the rival causes and the observation that tells them
   apart; run the cheapest discriminating check first; write "candidate" until then. Scale the effort to what the
   answer changes: one bad seed on an arm that otherwise held does not reopen the arm.
10. **Extend only once solved.** Move to the larger problem (more networks, kinds, dimensions, the real model)
    after the smaller one is solved, by a design built to generalise; one change from the last step.

Project facts (the assumptions table, the findings note, the run index, their paths) live in the project; this
skill holds the method.

## Comparing two versions

Every comparison of versions of a model or method by their scores goes this way, from old results too. The table and the
verdict are never made by hand.

1. **Before the first run:** copy `scripts/comparison_sheet.example.yaml`, fill it (the question and what each answer
   changes, the score files, the measures that answer what a user would ask, the reference in the first row, the
   prediction) and run `python3 scripts/comparison_page.py plan SHEET`. A job sheet names it under `comparison:`.
2. **After it:** `python3 scripts/comparison_page.py judge SHEET` fills one page with every gap beside its yardsticks (two
   trainings of one version; a simple forecast against the best possible) and asks a separate reader, who sees only that
   page with made-up names, for the ruling.
3. **The answer to the owner follows the ruling.** An objection without a new number does not change it. The
   like-for-like line of the report names the `.page.md`, or says that no versions are compared.

## Reporting it to the owner
- Answer the question asked in the first line, with its number (yes, no, or partly, and in which setting). Then
  stop or ask; propose new work only after the answer, and none when told only to answer.
- Describe a setup by what the model is told and what it learns, in words the owner uses; no label the owner has
  not defined.
- Answer "why" with the equation or gradient written out and one worked example with numbers.
- Length: the answer, the numbers that carry it (a small table if needed) and at most one next step, in about
  ten lines. Give the mechanism only when the owner asks why; otherwise one line saying where it is written.
- One step per message. The derivation goes in the note; the message gives its result.

## The checks (before the first long run of a training change; a failed check is fixed first)
1. **Measure the update, not the objective.** Training follows the gradient of the training loss through
   everything between the network's output and the loss as it runs in training mode: batch statistics
   with their gradient, running averages, clamps and soft bounds, stop-gradients, train/eval branches,
   sampled sub-objectives (dropout, random truncations). Read that gradient where the change matters
   most: add a zero leaf offset at the quantity in question, read d(training loss)/d(offset) per
   example and per loss term, in training mode and in evaluation mode. Report it as a push (minus the
   gradient; positive = gradient descent raises the quantity). A probe of the evaluation-mode score can
   point the other way.
2. **Test each building block's dynamics, not only its values.** For every normaliser, centring, bound
   or reparameterisation, a permanent unit test on synthetic inputs checks how it MOVES: under a pull
   every element shares, under uneven pulls, and with some elements in a bound's flat region. Property:
   no element is pushed against its own pull; a shared pull moves only whatever owns the shared level.
   Worked failure: centre over the batch with the gradient, then soft-cap. With g_i the loss gradient at
   element i after the cap and s_i the cap's slope there, the raw gradient is s_i g_i - mean_j(s_j g_j).
   A shared pull g becomes g (s_i - mean s): the elements highest on the cap (smallest s_i) are pushed
   away from the centre, which flattens s_i further, a positive feedback. Capping before centring gives
   s_i (g_i - mean g): a shared pull cancels. The same failure read as a constraint: a constraint (zero
   mean, unit length, a fixed sum) holds only where it is imposed, so impose and test it on the values the
   model actually uses, after every later transformation (zero mean before the cap is not zero mean after it).
3. **Stress before length.** From a real checkpoint, a few hundred updates with the hardest cases shown
   more often, check 1 repeated every N updates beside the run's own health gauges. The long run starts
   only when the stress run is flat.
4. **A toy proves nothing about a stressor it lacks.** Name what makes the real case hard, measure it in
   the real data and in the toy, and count a toy pass only if the toy carries it at a comparable size.
   Otherwise stress on the real case's hardest examples (check 3).
5. **Two failed fixes for one symptom: stop.** Before a third, list what the failing parts share (a
   function every part passes through, a common element of the training path) and probe that.

## After a failure is diagnosed
1. The failing case becomes a permanent test built from the failure's own numbers, red on the old code.
2. Its general rule goes into the check above that should have caught it; if none would have, add a check.
3. Search the code for the same construction elsewhere and fix it there too, or record why not.
4. Record the ruling where the project records rulings (DECISIONS.md).

## Red flags — stop
- "The fix test will tell us" as the first test of a mechanism
- A mechanism argued from the objective (the score, the likelihood) with no reading of the update
- A toy pass cited for a case whose stressor the toy lacks
- A third fix for the same symptom
- "The results say drop X" or "settle on Y" after one comparison, with the failed prediction untraced
- A cause written as fact before its check has run
- A run whose purpose you cannot state as the decision it changes; a second probe launched before the first is read
- A piece the plan did not ask for (a prior, a loss term, more networks, the next phase)
- An answer the owner has had to ask for twice

## Why
(A research project, 20 Nov 2026.) Three multiplier problems in a row (the amplitude, then the pattern sizes, then a new per-point scale)
were each answered by a fix tested with a training run of 45 minutes to 7 hours; each fix failed or moved
the problem. The probes that explained them took one to two minutes each. The last fix added a per-point
scale to own the noise of one very noisy training trajectory; its pattern sizes still ran to the guard in
10 epochs. A score probe said every truncation level wanted those sizes lower. The training-gradient
probe showed why they rose: batch centring with its gradient, followed by an arctan cap (check 2's worked
failure), turned a pull every window shared into an upward push on the windows already highest on the
cap; the share of the pull reaching each window matched the cap's slope window by window (0.28 at
z = 11.5). That construction sat under every multiplier from the day it was built. The toys the change
was checked on vary 3.8 and 2.0 nats in one-step change across windows against the failing system's 7.4;
a toy that carried the stressor (10.7) existed and was not used. Evidence: a research project's notes
`notes/design/rank_ladder/arfc_paper_runs/multiplier_drift/read_multiplier_drift.md`; DECISIONS D394, D396.

(A second research project, 5-6 Dec 2026: a gate routing rows to networks of different sizes, trained jointly.) 42 runs and
analysis steps and 207 owner messages were read from the session records. Before the owner asked for analysis
first, 2 of 16 runs had a prediction written before they ran; probes ran in chains and in parallel before a
cause was analysed, and one four-job chain measured the cause (12.5% of rows carrying 92% of the error) only
after two jobs. After it, 18 of 25 runs had a written prediction, and every held prediction came from a reduced
problem with one piece made exact. The owner's 39 corrections: explanations that could not be followed (the
largest group), a direction dropped on one result ("You're making a very hasty decision"; "We learn something.
We don't throw it away"), search before analysis ("Think about the problem first"), questions left unanswered,
complexity added without warrant, steps beyond the one asked ("I didn't mean that we should try more networks
just yet"). Evidence: `analysis_process/` of that project's build reports (owner_messages.md, runs.md,
patterns.md).

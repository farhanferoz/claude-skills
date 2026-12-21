# research-report — measured incidents

Anecdotes that used to live inline in `SKILL.md`, moved here verbatim (with
their dates) so the procedure stays short without losing the evidence for
why each rule exists. `SKILL.md` links here rather than re-telling these.

- **2026-08-12** — a draft at 43% of its agreed budget passed the guard clean,
  was treated as finished on that basis, and was rejected on sight.
- **2026-08-12** — the evidence gate recorded that seven of eight model
  subsections had no figure, ruled that none of them blocked drafting, and the
  missing figures were the first thing the reader complained about.
- **2026-08-12** — a section list stamped itself AGREED and the draft that
  followed came in at 43% of it; the conformance check catches that whether or
  not anyone signed.
- **2026-08-12** — the draft that failed reported its budget for the first
  section, then stopped reporting and wrote the remaining six in as many
  minutes.
- **2026-08-12** — two full cold reads once passed a document whose grid
  figures were unreadable, because the reader was judging content. The
  recurring cause is aspect ratio, not font size: pdflatex fits a canvas
  taller than it is wide to the page HEIGHT, collapsing every label.
- **2026-08-12** — the cold-reader prompt has always said to re-run after
  substantial fixes; it was not re-run — two reads on the first draft, then
  twelve tables and six figures replaced and a whole section added, and the
  document went out anyway.
- **2026-08-12** — three diagnoses in one triage session were wrong until the
  artifact was actually opened: figures called illegible because of font size
  were illegible because of aspect ratio; a colour scale said to have no
  possible normalisation already had one; and a cell blamed on a tight
  denominator was measured and both candidate denominators gave the same
  number, the cause being a model that never settled. The third was acted on
  before it was checked, the change made things worse, and it had to be
  reverted — the only wasted work of that day.
- **2026-08-12** — agreed medians were never restored, an agreed experiment
  stayed one sentence, and a merge dropped a whole set of difference tables,
  all because the agreements lived in a chat log and nothing refused while
  they were outstanding.
- **2026-08-13** — three consecutive review rounds on one report, every
  finding a presentation class, every fix an instance; the guard caught none
  of them, and the reader kept finding more. When four classes were finally
  written into the guard it flagged 15 blocking instances in one run, most on
  pages nobody had opened.
- **2026-09-05** — step 0 pointed at four reference documents totalling 53 KB
  across seven reference files, a large context cost paid before a word
  exists, competing for attention with the rules that actually decide how many
  findings the cold reader returns.
- **2026-09-05** — a session inherited a finished-looking draft, went straight
  to the cold-read gate, and spent three cold reads and an evening, because the
  cold reader was the first thing ever to enforce contract rule 3 (define
  every named object inline), and a fresh reader finds those gaps in full
  every time, so the finding counts did not fall between reads (13 → 89 → 102).
  Roughly half of every list was one cause: facts that exist in the code and
  were never written into the document.
- **2026-09-05** — sign-off was inferred from a forward-leaning reply and
  recorded as agreement; corrected as an invention. Section-list sign-off is
  now off by default and never inferred.
- **2026-09-05 postmortem**
  — a draft written in one 31 KB heredoc 7 minutes after loading ~200 KB of
  notes; the first cold reader ran on Sonnet by default; two of three reads
  were lost to the agent result channel, truncated at ~8.5 KB then ~4.1 KB;
  zero PDF pages were opened in the session that introduced six regressions;
  the reader prompt had grown 4.3 → 7.5 KB (5 → 8 exhaustive categories, no
  ranking, no exit rule); `SKILL.md` had grown 6.4 → 24.1 KB of anecdote
  around an unchanged rule. This rework (R1–R9, 2026-09-05) is the response.
- **2026-09-10** — a four-page note cost roughly a dozen owner review rounds,
  four of them full or near-full rewrites, and **almost none of it was a
  writing failure**. The subject was wrong for four rounds: the note was
  drafted as a monograph on one model when the subject was a capability with
  that model as one contribution — and the section list had already been
  agreed, against the wrong subject, so it agreed to the wrong document. A
  regional-coverage figure was built from scratch with **2 points per curve**
  while the same repository held the same measurement at **4** and at **7**,
  and a 20-level curve sat in the data. A case figure took four rounds of
  propose-and-refuse because its six candidates were never shown side by side;
  the owner eventually chose one from a directory they had never been shown.
  Nine first-person procedural constructions ("We evaluate under…", "We
  therefore report the panel…") read as a user manual rather than findings.
  The paragraph carrying the key innovation named neither the model nor the
  scheme. Metric names shipped ad-hoc and lowercase (`spread ÷ error`), and a
  unit read `(points)` in a document using "points" for grid points. Internal
  cell codes reached the built PDF **twice, inside images**, where no search
  over the markdown could see them. A case figure was deleted on the evidence
  of a 66 dpi render; at 200 dpi its labels were perfectly legible.
- **2026-09-10 toolchain** — `pandoc.Caption` does not exist before pandoc 3.6
  and the installed pandoc is 3.1.3, so the caption filter crashed on the
  report's first captioned table; the preflight had certified the toolchain
  because its three-line test document had no caption and ran no lua filter.
  Separately, and costing an hour: **pandoc parses YAML `header-includes` as
  Markdown**, so `- \usepackage{titling}` vanishes, and a fenced `{=latex}`
  block vanishes too — no error, no warning, no effect. A full page of
  geometry and title settings did nothing and the only symptom was a document
  that would not shrink; it was found by dumping the generated LaTeX and
  grepping. Bare inline LaTeX on its own line does work, and so does a file
  passed with `-H`.
- **2026-09-10 rework** — the response, built from the frozen incident
  register in the order it recommended, gates and scripts first and prose
  guidance last (it was refused: every instruction it would have added was
  already implied by the contract and was still missed).
  **1.** `references/short-note.md` — the mode's contract deltas (no sections,
  run-in leads that are technical claims, standard terms undefined and own
  objects always defined, captions of one to three sentences, a title of ≤ 9
  words on one line). **2.** `scripts/predraft_gate.sh` and guard rule 20 — the
  pre-draft register: subject and each contribution's role in one sentence, an
  asset inventory carrying **point counts**, a contact sheet for any figure
  chosen from a set, provenance for any figure this report's scripts did not
  draw, and a refusal when the section carrying a contribution never names it.
  **3.** Guard rules 21–23 — procedural voice counted as a note, metric proper
  names with their acronym expanded in the register, and a unit word colliding
  with a defined term. **4.** The preflight now builds a **captioned table and
  a figure through both lua filters** and states which preamble route this
  pandoc honours; both halves are mutation-tested against a copy of the skill.
  **5.** `scripts/verify_numbers.py` — every number in the prose traced to the
  evidence register, with `evidence/numbers.state` so the hand-over gate
  refuses a check made stale by a rewrite (the two errors it reproduces are
  the two it caught that day). **6.** A page-fill report from the build, and a
  **150 dpi floor for legibility judgements** in contract rule 10.
  Already shipped during the session itself and recorded here rather than
  redone: the `pandoc.Caption` fix, `--note` mode, and the per-report
  `preamble.tex` hook.
  ⚠ `SKILL.md` ends this rework at **8945 of its 9000 bytes**. The next
  addition to the loop has to displace something.
- **2026-10-14** — a cold reader reported paragraph breaks invisible on most
  pages of a 15-page note: every paragraph after the first table ran into the
  next with no gap. Cause: `caption_below.lua` emitted `\captionof` outside any
  group, so the caption package's options (a zero `\parskip` among them) leaked
  into the rest of the document. The filter now wraps the caption in braces;
  selftest R11b checks the emitted LaTeX and fails on an ungrouped copy.
- **2026-10-20** — a configuration key typed as plain text in an appendix table
  cell ("scale_factor 1 in the configuration table", three rows) passed the
  guard clean, because the code-reference rule only looked inside backtick
  spans; the author's render review caught it. Guard rule 6b now flags any bare
  snake_case identifier outside math, code, citations, links and comments. Run
  over earlier reports it was silent except for one real slip ("tau_max" in a
  shipped technical note's prose).
- **2026-10-20** — owner: "we don't want more than 1 cold reads" (autocast
  D234), tightening the two-read cap. The `--shareable` gate still refuses a
  read whose hash no longer matches, which every post-read fix causes; under
  the one-read rule the hand-over is the default build, said so in the
  hand-over message.
- **2026-11-30** — pdflatex refused `∼` (and 21 other characters: Greek, maths-italic letters, ∞ ∈ ∀ ◦ … ’ ˝) in quotes
  copied from paper PDFs, building the temporal-coherence literature extracts through ~/.claude/scripts/share_note;
  `assets/book_chapter.tex` now maps all 22.
- **2026-12-21** — two things the owner asked for on 20 December. **1.** A mode for a note that figures carry
  (`references/figure-led-note.md`), so that a topic is enough and the standard is not restated: a note on a method for
  readers new to it had taken two days, four cold reads and two adjudications, and the owner had to ask for the equations,
  the factors in the comparisons, a figure in the heaviest section and the speed-ups that had been left out. "Yes, add the
  mode, but it has to be validated": a fresh session gets the next real topic and nothing else. NOT VALIDATED YET.
  **2.** No number of words refuses a document any more ("Is it hard-coded? That is a really bad idea if it is
  hard-coded. Yes, we need to not have text wall, but there has to be flexibility in the word numbers"). A section far
  from its planned length, many of them at once, or one section that dominates the document is pointed out; tables and
  figures that were planned and are missing still refuse. An empty words cell in `SECTION_LIST.md` is accepted.

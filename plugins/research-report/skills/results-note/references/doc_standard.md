# Research-doc authoring standard

Projects add their own layer in their own repository; this file holds only the rules every project shares.

Follow it for any doc that explains code, maths, or experiment results.

**Goal: a reader can follow it cold, and every claim is true.**

## 1. Source-first: before writing a single claim
- Open and read the actual implementation you're describing (the functions, not a
  paraphrase from memory). Note the exact files/symbols you relied on.
- Fetch the actual numbers from the data source (logs, result files, the experiment tracker) *this session*, from the
  **same pull that generates the figures**. Every quantitative statement must trace to a
  value you pulled, not one you recalled. Compute extrema (peak / min / final / argmax)
  over the **full series**, never a convenience window.
- For each figure you'll show, confirm in the plotting code exactly which column and
  which split (train / val / test) it plots.

## 2. Define before you narrate
- Say each symbol in words where it first stands, before the formula that uses it: "the noise variance $s^2$", "$n_k$, the number of rows of
  pattern $k$". No table of symbols: nobody looks up one place while reading another (24 Dec 2026). One symbol, one meaning, in the whole note.
- Define every named term, with its formula when one
  exists, *before* it appears in prose.
- The appendix *derives*; it is not where basic terms are introduced.
- Expand every acronym on first use.

## 3. Figures: code + caption + prose must agree
- The caption/title states the data basis: which metric, train vs val.
- The plotting code must match the caption (verify the column actually plotted).
- The prose describing a figure must match the figure (same split, trend, numbers).

## 4. Data and figures move together (snapshot integrity)
A snapshot doc ("as of epoch N / date D") drifts the moment its figures and prose come
from different data states.
- **One anchor.** Pick a single snapshot point (epoch / date / commit), state it once,
  and derive *every* number and figure from it.
- **Pin the figures.** Snapshot figures must be cut to that anchor in the plotting code
  (e.g. filter `epoch <= N`), so re-running the script cannot silently advance them past
  the prose.
- **Same pull.** Hardcoded prose numbers come from the same data pull as the figures.
  If you regenerate figures, re-pull and re-verify the prose numbers in the same pass:
  regenerating one without the other is exactly what breaks the anchor.

## 4b. Math is typeset as math, never as code
- **Formulas go in LaTeX math**: inline `$...$` for symbols and short relations,
  **display math** (`$$...$$`) for any load-bearing equation (a definition, a loss, an
  SDE, anything with a fraction / sum / norm). A formula crammed inline that would read
  better displayed gets displayed.
- **Backticks are for code only**: identifiers, file paths, config keys, CLI commands,
  run ids. The moment a backtick span contains a Greek letter, an operator or
  `sqrt(`, it is a formula pretending to be code: convert it.
- Inside math delimiters write **pure-ASCII LaTeX** (`\lambda`, `\sigma`, `\sqrt{}`,
  `\lVert`), not unicode glyphs, so rendering never depends on per-doc unicode shims.
- **A known formula stands first in its textbook form**, with each step from there to the form the note uses: a reader who has to
  rearrange a formula to recognise it takes it for wrong. (A fitted Gaussian likelihood was once given as `ln(2 pi e S)/2`, right and
  unrecognisable; `ln(2 pi s^2)/2 + S/(2 s^2)`, then `s^2 = S`, then `ln(2 pi S)/2 + 1/2` is the same in three lines.) Write `\exp(x)`,
  since a bare `e` reads as a variable.
- A formula inside a sentence is a symbol or a short relation. A paragraph holds one step of the argument, not a chain of them.
- `note_check.py --maths` (guards plugin) holds the parts of this that a script can judge. The posting script runs it; for a note kept
  in a repository, run it yourself.

## 5. One whole-doc audit before showing the reader
A top-to-bottom pass; fix everything at once, not symptom-by-symptom:
- [ ] every term defined before first use (symbols: `note_check.py`)
- [ ] every number traces to a fetched source
- [ ] all figures and all prose numbers share one stated snapshot (epoch / date / commit)
- [ ] every figure labelled with its split; caption matches code; prose matches figure
- [ ] universal claims ("all / every / none / always") checked against each instance
- [ ] every "Fig N" / "section N" cross-reference resolves and is consistent
- [ ] every acronym expanded once
- [ ] **no "section 0"**: the summary stays unnumbered; numbering starts at 1
- [ ] **no formula lost**: after a cut every formula, derivation step and ± of the version before is still on the open page; only prose went
- [ ] **math in math mode**: no formulas inside backticks; display math for load-bearing equations; ASCII LaTeX inside `$...$` (section 4b)
- [ ] **ASCII only inside code spans**: no unicode root, half, norm or bracket glyphs; write `sqrt(...)`
- [ ] **figures placed in-section**: in a PDF build, use `\floatplacement{figure}{H}` (float package) so figures render where written instead of piling up pages later
- [ ] **tables**: keep cells single-line; pandoc CLIPS multiline-cell rows at page breaks (silently loses rows)
- [ ] **plots**: axes dynamic around the data (always including any reference line, e.g. a nominal level); a fixed 0-1 axis squashes clustered curves into unreadability
- [ ] read the output **as its reader gets it**, page by page: the posted page (`page.pdf` of the dry run) or the built PDF, never another rendering

If a box can't be ticked, fix it before the doc leaves your hands.

## Workflow that front-loads quality
Draft the **outline + Notation + Definitions + the list of claims to verify** first and
confirm the structure, *then* write prose. This catches scope/term gaps before they're
buried in paragraphs.

Keep a **claims ledger** while drafting: a table of (claim -> value -> which pull it came
from). Every number in the prose gets a row; that is what makes a stale number *visible*
instead of trusting recall.

**This standard governs itself.** It and the figure-generation scripts are subject to the
same audit. When a failure slips through, patch the standard so the next doc has a
tripwire for it.

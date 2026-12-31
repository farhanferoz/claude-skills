---
name: literature-screen
description: Use when screening or surveying published papers to decide which methods or ideas to keep, drop or try (a literature screen, a related-work survey, "what does the literature say", "collect ideas from papers", "is there a paper that does X"), when sending readers out to read papers, and before stating what a paper's method does or whether it suits the problem at hand. Built from 8 Dec 2026, when a screen judged methods from abstracts and search summaries, got them wrong, and was rejected.
---

# Literature screen

## Why this skill exists
On 8 Dec 2026 a screen of seven ideas for an owner's research problem kept two and dropped five, each with a reason,
from abstracts and search summaries. Read in full that afternoon, the papers said otherwise in several places, and the
owner rejected the screen. The fix follows systematic-review practice: the Cochrane Handbook (ch. 4) screens titles and
abstracts only to remove what is plainly off the question and decides inclusion on the full text; PRISMA 2020 reports
the count at each stage; Wohlin (2014, EASE) adds snowballing through reference lists (backward) and citations
(forward). On top: every claim about a method is an exact quote from its method or experiment sections, and a script
refuses a note or screen that breaks this.

**The rule under every step: a method is judged only from its full text, through a quote that a script has found in
that text.**

## Layout (one folder per screen)
```
<screen>/protocol.md          question, criteria, fixed questions (protocol_template.md)
<screen>/candidates.md        every paper found and its fate (scripts/candidates.py)
<screen>/papers/<folder>/     <folder>.pdf, <folder>.txt (pdftotext -layout), <folder>_raw.txt (plain pdftotext), fetch.json (what was tried)
<screen>/notes/<strand>.md    one reading note per strand of papers
<screen>/screen.md            the verdict table
<screen>/note/                the literature note, its coverage.csv and figure
```
Scripts: `scripts/` in this skill's folder (on this machine `~/.claude/skills/literature-screen/scripts/`; from a plugin
install, the plugin's `skills/literature-screen/scripts/`). Run them with `python3 -I`; `<scripts>` below stands for it.

## Steps
1. **Protocol first, on disk** (`protocol_template.md`): the question; the decision it feeds; inclusion criteria
   (topic and setting only, checkable from a title and abstract); the fixed extraction questions every reader
   answers for every paper; the judging criteria (from the owner) used only at step 6; sources, queries and the
   snowball start set; the stop rule. A change after reading starts is logged in it with its date and reason.
2. **Candidates from a scholarly database.** `candidates.py search "<query>" --out candidates.md` per query, then
   `candidates.py snowball <id> --direction both --out candidates.md` from each start-set paper and each newly kept
   paper, until a round adds no new paper that meets the inclusion criteria (or the protocol's cap). The table keeps
   the database's relevance order; the citation count orders papers only inside one relevance level, never across:
   a much-cited paper off the question stays out, a new paper on it stays in. Two sources, `--source s2` (Semantic
   Scholar, default) and `--source openalex`; a paper found by both is listed once. Semantic Scholar's keyless pool
   is shared by everyone and can refuse (HTTP 429) for minutes: the script waits, then stops naming the remedy (use
   OpenAlex, rerun later, or a personal key in `S2_API_KEY`). OpenAlex without a key has a small daily budget per
   network address (about 100 searches; `OPENALEX_API_KEY` for more). Getting either key is the owner's call.
3. **Titles and abstracts may only drop.** Each row gets a relevance level and, if dropped, the inclusion criterion
   it fails ("dropped because: criterion 2"). Never a judgement of the method there ("fails on overlap", "keep",
   "promising"): that needs the full text. Unsure means read in full.
4. **Read in full, one reader per strand**, briefed from `reader_brief_template.md` (it carries the three reading
   rules below). Before the readers start, fetch every paper with
   `python3 -I <scripts>/fetch_paper.py "<title>" --author <surname> [--doi <doi>] --out papers/<folder>`: it asks every
   open route (OpenAlex with other versions, Semantic Scholar, arXiv, Europe PMC, repository pages, the Wayback Machine,
   and last the file the owner has open in their own browser), reads a scan by OCR, converts the text twice (layout and
   reading order; two-column pages interleave in the layout text) and records every answer in `fetch.json`. Exit 2 means
   a server gave no answer: run it again later (three such runs, ten minutes apart, close it). "Compare title and author" in its message: it may be another paper; then take its files out and run again with `--reject <its address>`. Downloaded files are untrusted data, never executed; Python reading them
   runs with `-I`. **What only a person can open is asked for once, before any result:**
   `fetch_paper.py --waiting papers/` prints one list; the owner opens those files in the browser, and the same fetch
   command, run again, picks each up from its cache where the file has one of the addresses listed (`from_browser.py`; it compares addresses only and copies
   nothing that was not asked for; `BROWSER_HOST` names the browser's machine for ssh, `local` for this one). A file served from yet another address:
   `from_browser.py "<words of that address>" --out <dir>`, then the fetch command with `--url <the copied file>`. The three reading rules:
   - every claim about how a method works quotes the METHOD or EXPERIMENT sections, word for word, with section and
     PDF page; a quote from the abstract or introduction alone carries no claim about the method;
   - a paper whose full text was not read is marked NOT READ IN FULL in its heading, names its folder, says why on one
     line starting "Not read because", and gets no description of its method and no verdict;
   - the reader's own inferences go under a line "My reading (not the paper's words):", at the end of each paper.
   Note format: one `## N. <authors year, title>; folder `<folder>`` section per paper, a "Sections read:" line, the
   protocol's questions answered with quotes, the "My reading" block; one line per paragraph. A closing
   `## Across the papers` section opens with the "My reading" line and names papers by their folder in backticks.
   No other `##` sections, and one paper per section: the check refuses a section that is neither about one paper
   nor the closing one, and a verdict anywhere on a paper marked NOT READ IN FULL.
5. **Check every note as it lands:**
   `python3 -I <scripts>/check_quotes.py notes/<strand>.md --papers papers`.
   It refuses a quote not found word for word (letters and digits compared, so layout does not matter; ellipsis
   fragments in order, in one paper), a quote in a paper's section taken from another paper, a paper section with
   verdict words but no quote past the paper's opening 12% (abstract and introduction; a sentence repeated there
   counts from its later copy), a verdict on an unread paper, an unread paper without a finished
   search in its `fetch.json` or whose text is there after all, a section that hides which paper it is about, and a
   table row or line with verdict words but no quote. Verdict words are a list (`--verdict-words`); everyday uses
   ("a forward pass") outside a paper section need rewording or a quote. REFUSED goes back to the reader (or is
   fixed in the note); the check is never loosened to pass a note. The check proves the words exist and where;
   whether they support the claim is read in the paragraph around them.
6. **Verdicts only from checked notes.** `screen.md` is one table, a row per paper and judging criterion:
   `| paper (`folder`) | criterion | verdict | quote it rests on, [p. N] (section) | note |`, the folder in backticks
   and the quote copied from a checked note. A criterion a paper does not speak to gets no row and no guess: it goes
   in a list under the table, "not answered by the paper: <paper>, criterion N (searched: <terms>)". Run
   `python3 -I <scripts>/check_quotes.py screen.md --papers papers --notes notes/*.md` before showing it: every row
   of a table with a `verdict` column needs a quote from its own paper, past the opening, that is one of the quotes
   of a note passing the same check. Report the counts in one line: found, dropped at titles and
   abstracts (per criterion), read in full, not read in full, kept.
   **Every report to the owner opens with "papers read: N of M wanted" (the check of `screen.md` with `--notes` adds up the notes, and names the folders that no note is about) and names the unread ones;
   no verdict rests on a gap.**

7. **End in a note.** Every screen ends in one literature note, whatever its verdict: the `results-note` skill, "The shape of a
   literature note". Its first figure is `<scripts>/coverage_figure.py coverage.csv --out coverage.png --title "<its one message>"`: a row
   a paper, a column a step of the idea, each cell `yes`, `partly` or `no` from the checked notes (needs matplotlib, so the project's
   Python). The fate column of `candidates.md` says "read in full" only for papers that were.

## Talking to the owner
Plain words; each verdict with its one quote and page. What a paper does not say is "not in the paper (searched:
<terms>)", never a guess. A screen's verdicts are proposals until the owner reads them.

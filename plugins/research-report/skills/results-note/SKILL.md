---
name: results-note
description: >-
  Write, revise or post a results note, study write-up or scoping issue as a GitHub
  issue or a repository note: figures and tables carry the results, prose stays short,
  maths stays rigorous. Covers the note's shape, the procedure from a visuals plan to
  a posted issue, and publish_issue.py, which uploads the figures, refuses internal
  codes and broken maths, and creates or edits the issue. Not the research-report
  chapter loop (a self-contained PDF chapter) and not plans (research-plan).
---

# Results note

## The standard

Figures and tables carry the results. Prose stays short. Maths stays rigorous. The base rules (source-first, define
before narrating, one snapshot, maths as maths, the whole-note audit, the claims ledger) are in
`references/doc_standard.md`; a project adds its own layer in its own repository.

## The shape of a note

In this order:

1. Title.
2. One header line: labels, data, snapshot date.
3. **Question**: what the note asks.
4. **Answer**: numbered findings, one or two sentences each, with their numbers.
5. **Notation**: a table of every symbol.
6. **Definitions**: every named term, before it is used.
7. Numbered sections. Each opens with its figure or table, whose title states the section's one message, then short
   prose. A derivation section uses display maths where there is no stored result.
8. **Limits**.
9. **References**.
10. `## Internal sources`, always LAST: job ids, decision codes, local paths. The heading is matched exactly. It is
    dropped from everything published, and an internal code above it stops the publish.

## Procedure

1. **Visuals plan.** For each figure, write its one-sentence message and the marks that prove it, and agree the plan
   with the reader before drawing. Use the `figure-workflow` skill.
2. **Figures and numbers from data.** Figures come from tracked code reading stored records. A claims ledger
   (claim | value | source) is generated from the same data pull, so no number in the prose is typed by hand.
3. **One audit.** Run the whole-note audit (`references/doc_standard.md`, "One whole-doc audit before showing the
   reader") and `note_check.py` from the `guards` plugin.
4. **Dry run.** `scripts/publish_issue.py NOTE.md --repo OWNER/NAME --issue N` (or `--title TITLE` for a new issue)
   without `--publish`. It writes `body.md` and `rendered.html` and prints the formula counts. Show the render to the
   reader.
5. **Publish.** Add `--publish` only after the reader's go. Add `--parent N` to attach a new issue as a sub-issue of
   issue N, and `--labels a,b` to label it.

What the script does, in order: drops `## Internal sources`; refuses internal codes (absolute paths, decision codes,
job numbers; a project adds its own with `--internal-pattern REGEX`, repeatable); refuses a backslash before
punctuation inside maths (below); joins hard wraps; uploads each local image and swaps in the returned URL (a dry run uploads nothing and shows placeholders);
renders the body with GitHub's own Markdown renderer and refuses on a code block, on italics inside maths, or on a
`$$` left unrendered.

## Maths on GitHub

Display maths is `$$` on its own lines with a blank line before and after; inline maths is `$...$`. Never a
` ```math ` fence (a guard refuses it in every `.md`). The render check is the proof, not this rule: the dry run's
`rendered.html` must show the formulas as math elements.

GitHub applies Markdown's backslash escapes inside maths, so `\,` prints a comma, `\{` a bare brace and `\\` a
single backslash (seen 2026-12-07). Write a thin space as a plain space, `\{ \}` as `\lbrace \rbrace`, `\|` as
`\Vert` or `\parallel`, and each line of a multi-line display as its own `$$` block. The script refuses the
escapes with their line numbers.

## Files

Images are uploaded to the issue through the attachments endpoint (`publish_issue.py` does it). Any other file (HTML,
PDF) is committed and linked at a pinned commit; the script refuses a local link to a non-image and says so.

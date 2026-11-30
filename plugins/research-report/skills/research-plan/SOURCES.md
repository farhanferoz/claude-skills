# Sources

Retrieved 30 November 2026.

| Source | Trust | Confidence | Contribution | Constraints |
|---|---|---|---|---|
| Three review sessions of one plan (owner's own transcripts, 30 Nov 2026), distilled into 24 rules with the reviewer's words, counts and repeats | canonical | high | every rule in `references/plan-rules.md`; the fixtures in `scripts/selftest.sh` | private; only paraphrases are published here |
| The research-report skill (this plugin): contract, guard, short-note mode, LaTeX template, table filters | canonical | high | the loop shape (mechanical gate, render review, one cold read), the build, the CLASS rule | reused, not copied |
| `share_note.lua` (moved into research-report's assets in the same change) | canonical | high | the sharing rule: internal section dropped, private links and paths refused | its tests in `tests/test_share_note.py` |
| The skill-writer skill (sentry-skills) | secondary | high | workflow-process class, transformed examples, sources file | |
| Notion help: "Getting started with projects and tasks" | secondary | medium | tasks relate to one project; boards by project | read 30 Nov 2026; the workspace was checked directly |
| Notion's own `notion-research-documentation` skill and community "research to Notion" skills | untrusted | medium | considered and rejected: they gather Notion pages into documents, they do not write or check a plan | not installed |
| Vale prose linter (custom existence rules, table scopes) | secondary | medium | considered and rejected: most checks are about table structure and item ids, which a pandoc filter reads directly; Vale would add a dependency for both users | not installed |
| pandoc 3.1.3 Lua filter API, probed on this machine | canonical | high | metadata lists arrive as `List`, scalars as `Inlines` (`pandoc.utils.type`) | re-probe on a pandoc major version change |

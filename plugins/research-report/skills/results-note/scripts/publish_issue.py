#!/usr/bin/env python3
"""Publish a results note as a GitHub issue: internal-code check, figure upload, render check, create or edit.

Steps, in order:

1. Drop the note's ``## Internal sources`` section and refuse any internal code left above it.
   Refuse a backslash before punctuation inside maths (``\\,``, ``\\{``), which GitHub's Markdown would eat.
2. Join hard wraps (``note_check.unwrap``) so GitHub shows each paragraph as one.
3. Upload every local image link (cached by content hash) and swap in the returned URL; refuse a local link to
   anything but an image.
4. Render the body with GitHub's Markdown renderer and refuse a code block, italics inside maths, or a ``$$`` left
   unrendered; print the formula counts.
5. Dry run (default): write ``body.md`` and ``rendered.html``; uploads nothing (images get placeholder URLs).
   ``--publish``: upload, then create the issue or replace its body, and with ``--parent`` attach it as a sub-issue.

Usage::

    publish_issue.py NOTE.md --repo OWNER/NAME (--issue N | --title TITLE) [--labels a,b] [--parent N]
                     [--out DIR] [--internal-pattern REGEX ...] [--publish]
"""

from __future__ import annotations

import argparse
import hashlib
import html.parser
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# note_check lives in the guards plugin, a sibling of this plugin in the marketplace layout.
NOTE_CHECK_DIR = Path(__file__).resolve().parents[4] / "guards" / "hooks" / "lib"
try:
    sys.path.insert(0, str(NOTE_CHECK_DIR))
    import note_check
except ImportError as missing:
    msg = f"note_check.py not found in {NOTE_CHECK_DIR}: install the guards plugin next to this one (it provides unwrap)"
    raise SystemExit(msg) from missing

DEFAULT_UPLOAD_CACHE = Path.home() / ".cache" / "results-note" / "uploads.json"
# Facts of our note format (not run settings): the heading that opens a note's
# internal trail, and the shapes of the codes that must stay below it.
INTERNAL_HEADING_RE = re.compile(r"^## Internal sources[ \t]*$", re.MULTILINE)
INTERNAL_CODE_RES: dict[str, re.Pattern[str]] = {
    # An absolute path on this machine or a cluster; "figures/x.png" is relative.
    "absolute path": re.compile(r"(?<![\w./~-])(?:/home/|/mnt/|/scratch/|/projects/|/lus/|~/)"),
    # A decision code such as D519; "3D" and "D-day" are not.
    "decision code": re.compile(r"\bD\d{2,4}\b"),
    # A Slurm job number: exactly seven digits standing alone. Not inside a longer number or a decimal (a comma-grouped
    # figure such as 1,000,000 has no seven-digit run), and not part of an identifier: after a letter, '/', ':', '=' or '-'
    # (arXiv:physics/0605197, a URL's ...?id=6615698) or before a letter (a DOI's 0015198X).
    "job number": re.compile(r"(?<![\w./:=-])\d{7}(?![\w])(?!\.\d)"),
}
# Fact: the endpoint GitHub's web editor uses for issue attachments. It is undocumented; the same call worked for
# PNG figures on 2026-10-09. content_type is the image's MIME type.
UPLOAD_URL = "https://uploads.github.com/user-attachments/assets?name={name}&content_type={content_type}&repository_id={repo_id}"
# Fact: the MIME types of the image formats an upload is made for; any other extension is refused.
IMAGE_CONTENT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif"}
# Facts of the Markdown syntax this script reads.
IMAGE_LINK_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)((?:\s+\"[^\"]*\")?)\)")
PLAIN_LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
CODE_SPAN_RE = re.compile(r"(`[^`]*`)")
# Fact: CommonMark lets a backslash escape any ASCII punctuation, and GitHub applies that inside $...$ and $$...$$ too
# (rendered 2026-12-07: \, \{ \} \; \\ \| \! \: all lost their backslash), so such a TeX command changes silently.
ESCAPED_IN_MATH_RE = re.compile(r"\\[!-/:-@\[-`{-~]")
# Facts of GitHub's maths syntax: display maths between $$ marks (on their own lines or not), inline maths between
# single $ marks on one line; a $ after a backslash is a literal dollar.
DISPLAY_MATH_RE = re.compile(r"\$\$(.+?)\$\$", re.DOTALL)
INLINE_MATH_RE = re.compile(r"(?<![\\$])\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)")
# Fact: the classes GitHub's renderer puts on the elements it will typeset as maths.
INLINE_MATH_CLASS = "js-inline-math"
DISPLAY_MATH_CLASS = "js-display-math"
PLACEHOLDER_URL = "https://example.invalid/uploaded/{name}"


@dataclass(frozen=True)
class RenderCounts:
    """Formulas GitHub rendered as maths."""

    inline: int
    display: int


class NoteRefusedError(ValueError):
    """The note cannot be published as written; the message names what to change."""


def shareable_text(note_text: str) -> str:
    """The note above its ``## Internal sources`` heading; whole if it has none."""
    heading = INTERNAL_HEADING_RE.search(note_text)
    return note_text if heading is None else note_text[: heading.start()]


def refuse_internal_codes(text: str, patterns: dict[str, re.Pattern[str]] = INTERNAL_CODE_RES) -> None:
    """Raise ``ValueError`` listing each internal code in shareable ``text``.

    Line numbers are those of the note, since the text is the note's prefix.
    """
    hits = [
        f"line {number}: {kind} {match.group(0)!r}"
        for number, line in enumerate(text.splitlines(), start=1)
        for kind, pattern in patterns.items()
        for match in pattern.finditer(line)
    ]
    if hits:
        msg = "internal codes in the shareable text; for each, move it under ## Internal sources:\n  " + "\n  ".join(hits)
        raise ValueError(msg)


def _blank(match: re.Match[str]) -> str:
    return re.sub(r"[^\n]", " ", match.group(0))


def math_spans(text: str) -> list[tuple[int, int]]:
    """Start and end offsets in ``text`` of each formula's contents, display and inline, outside code.

    Fenced code and code spans are blanked first (offsets kept), then display maths, so ``$`` inside either is not read
    as a formula mark.
    """
    lines, fenced = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            lines.append(" " * len(line))
        else:
            lines.append(" " * len(line) if fenced else CODE_SPAN_RE.sub(_blank, line))
    masked = "\n".join(lines)
    display = [(m.start(1), m.end(1)) for m in DISPLAY_MATH_RE.finditer(masked)]
    inline = [(m.start(1), m.end(1)) for m in INLINE_MATH_RE.finditer(DISPLAY_MATH_RE.sub(_blank, masked))]
    return sorted(display + inline)


def refuse_markdown_escapes_in_maths(text: str) -> None:
    """Raise ``NoteRefusedError`` listing each backslash before ASCII punctuation inside maths in ``text``.

    GitHub's Markdown eats that backslash before the maths is typeset, so ``\\,`` prints a comma and ``\\{`` a bare
    brace. Line numbers are those of the note.
    """
    hits = [
        f"line {text.count(chr(10), 0, m.start()) + 1}: {m.group(0)!r}"
        for start, end in math_spans(text)
        for m in ESCAPED_IN_MATH_RE.finditer(text, start, end)
    ]
    if hits:
        msg = (
            "GitHub drops the backslash of these inside maths: write \\, \\; \\: as a plain space and drop \\!, write \\{ \\} as "
            "\\lbrace \\rbrace and \\| as \\Vert or \\parallel, and give each line of a multi-line display its own $$ block:\n  "
            + "\n  ".join(hits)
        )
        raise NoteRefusedError(msg)


def internal_patterns(extra: list[str] | None) -> dict[str, re.Pattern[str]]:
    """The shared internal-code patterns plus a project's own (``--internal-pattern``), which add to them."""
    return {**INTERNAL_CODE_RES, **{f"pattern {p!r}": re.compile(p) for p in extra or []}}


def _gh(*args: str) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout


def upload(path: Path, repo_id: str, cache: dict[str, str], cache_path: Path = DEFAULT_UPLOAD_CACHE) -> str:
    """The figure's GitHub URL, uploading only bytes not uploaded before."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest not in cache:
        token = _gh("auth", "token").strip()
        out = subprocess.run(
            [
                *("curl", "-sS", "-X", "POST"),
                *("-H", f"Authorization: Bearer {token}"),
                *("-H", f"Content-Type: {IMAGE_CONTENT_TYPES[path.suffix.lower()]}"),
                *("--data-binary", f"@{path}"),
                UPLOAD_URL.format(name=path.name, content_type=IMAGE_CONTENT_TYPES[path.suffix.lower()], repo_id=repo_id),
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        cache[digest] = json.loads(out)["url"]
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, indent=1))
    return cache[digest]


def _is_local(target: str) -> bool:
    return "://" not in target and not target.startswith(("#", "mailto:"))


def rewrite_images(text: str, base_dir: Path, uploader: Callable[[Path], str]) -> str:
    """``text`` with each local image link replaced by ``uploader(path)``; refuse any other local link.

    Fenced code and code spans are left alone. Raises ``NoteRefusedError`` for a missing image, an image format with
    no upload type, and a link to a local non-image file (which must be committed and linked at a pinned commit).
    """
    problems: list[str] = []

    def image(match: re.Match[str]) -> str:
        alt, target, title = match.groups()
        if not _is_local(target):
            return match.group(0)
        path = (base_dir / target).resolve()
        if path.suffix.lower() not in IMAGE_CONTENT_TYPES:
            problems.append(f"image {target!r}: format not uploadable; convert it to PNG")
        elif not path.is_file():
            problems.append(f"image {target!r}: file not found beside the note")
        else:
            return f"![{alt}]({uploader(path)}{title})"
        return match.group(0)

    def plain(match: re.Match[str]) -> str:
        if _is_local(match.group(2)):
            problems.append(f"link {match.group(2)!r}: a local file that is not an image; commit it and link it at a pinned commit")
        return match.group(0)

    fenced = False
    out: list[str] = []
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            out.append(line)
            continue
        if fenced:
            out.append(line)
            continue
        parts = CODE_SPAN_RE.split(line)
        for i in range(0, len(parts), 2):
            parts[i] = PLAIN_LINK_RE.sub(plain, IMAGE_LINK_RE.sub(image, parts[i]))
        out.append("".join(parts))
    if problems:
        msg = "local links that cannot be published:\n  " + "\n  ".join(problems)
        raise NoteRefusedError(msg)
    return "\n".join(out)


class _RenderAudit(html.parser.HTMLParser):
    """Walks GitHub's rendered HTML counting formulas and collecting what must be refused."""

    def __init__(self) -> None:
        super().__init__()
        self.inline = 0
        self.display = 0
        self.problems: list[str] = []
        self._math_depth = 0
        self._code_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = dict(attrs).get("class") or ""
        if tag == "math-renderer":
            self._math_depth += 1
            self.inline += INLINE_MATH_CLASS in classes.split()
            self.display += DISPLAY_MATH_CLASS in classes.split()
        elif tag == "pre":
            self.problems.append("a code block (<pre>) in the render; write it as text, or maths between $$ lines")
        elif tag == "em" and self._math_depth:
            self.problems.append("italics inside maths: a bare underscore or asterisk pair was read as emphasis; put the maths on its own $$ lines")
        elif tag == "code":
            self._code_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "math-renderer":
            self._math_depth -= 1
        elif tag == "code":
            self._code_depth -= 1

    def handle_data(self, data: str) -> None:
        if "$$" in data and not self._math_depth and not self._code_depth:
            snippet = data.strip().replace("\n", " ")[:60]
            self.problems.append(f"a literal $$ left outside maths ({snippet!r}): a display block needs a blank line before and after it")


def check_render(rendered: str) -> RenderCounts:
    """Formula counts of GitHub's ``rendered`` HTML; raise ``NoteRefusedError`` on a code block, italics in maths or a leftover ``$$``."""
    audit = _RenderAudit()
    audit.feed(rendered)
    audit.close()
    if audit.problems:
        msg = "the render check refused the body:\n  " + "\n  ".join(dict.fromkeys(audit.problems))
        raise NoteRefusedError(msg)
    return RenderCounts(audit.inline, audit.display)


def render_markdown(body: str, repo: str) -> str:
    """GitHub's own rendering of ``body`` (gfm mode, in the context of ``repo``).

    The request goes on standard input: one command-line argument over 128 KiB is refused by the kernel (measured
    2026-12-07: 120,000 bytes passed, 140,000 failed with "Argument list too long").
    """
    request = json.dumps({"text": body, "mode": "gfm", "context": repo})
    return subprocess.run(["gh", "api", "markdown", "--input", "-"], input=request, capture_output=True, text=True, check=True).stdout


def build_body(note_text: str, base_dir: Path, patterns: dict[str, re.Pattern[str]], uploader: Callable[[Path], str]) -> str:
    """The issue body: shareable text, no internal codes, hard wraps joined, local images uploaded."""
    text = shareable_text(note_text)
    try:
        refuse_internal_codes(text, patterns)
    except ValueError as refusal:
        raise NoteRefusedError(str(refusal)) from refusal
    refuse_markdown_escapes_in_maths(text)
    return rewrite_images(note_check.unwrap(text), base_dir, uploader).rstrip() + "\n"


def post_issue(repo: str, body_file: Path, *, issue: int | None, title: str | None, labels: list[str]) -> dict[str, object]:
    """Create the issue (``title``) or replace the body of ``issue``; return the API's issue object.

    Uses the REST API directly: ``gh issue edit`` fails on the retired Projects classic API.
    """
    label_args = [arg for label in labels for arg in ("-f", f"labels[]={label}")]
    if issue is None:
        out = _gh("api", f"repos/{repo}/issues", "-f", f"title={title}", "-F", f"body=@{body_file}", *label_args)
    else:
        out = _gh("api", "-X", "PATCH", f"repos/{repo}/issues/{issue}", "-F", f"body=@{body_file}", *label_args)
    return json.loads(out)


def add_sub_issue(repo: str, parent: int, sub_issue_id: int) -> None:
    """Attach the issue with database id ``sub_issue_id`` under issue number ``parent``.

    Endpoint and payload from https://docs.github.com/en/rest/issues/sub-issues#add-sub-issue :
    ``POST /repos/{owner}/{repo}/issues/{issue_number}/sub_issues`` with the integer body field ``sub_issue_id``,
    which is the issue's ``id``, not its number.
    """
    _gh("api", f"repos/{repo}/issues/{parent}/sub_issues", "-F", f"sub_issue_id={sub_issue_id}")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("note", type=Path)
    parser.add_argument("--repo", required=True, help="OWNER/NAME of the repository holding the issue")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--issue", type=int, help="number of the issue whose body is replaced")
    target.add_argument("--title", help="title of a new issue")
    parser.add_argument("--labels", default="", help="comma-separated labels; on an existing issue they replace its labels")
    parser.add_argument("--parent", type=int, help="issue number to attach the issue to as a sub-issue")
    parser.add_argument("--out", type=Path, help="folder for body.md and rendered.html (default: a new temporary folder)")
    parser.add_argument("--internal-pattern", action="append", metavar="REGEX", help="an internal-code pattern to refuse; repeatable; added to the shared list")
    parser.add_argument("--upload-cache", type=Path, default=DEFAULT_UPLOAD_CACHE, help="JSON cache of uploads keyed by content hash")
    parser.add_argument("--publish", action="store_true", help="upload, then create or edit the issue (default: dry run)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the steps in the module docstring; 1 on a refusal."""
    args = parse_args(argv)
    note = args.note.resolve()
    patterns = internal_patterns(args.internal_pattern)
    cache = json.loads(args.upload_cache.read_text()) if args.upload_cache.exists() else {}
    if args.publish:
        repo_id = _gh("api", f"repos/{args.repo}", "--jq", ".id").strip()

        def uploader(path: Path) -> str:
            return upload(path, repo_id, cache, args.upload_cache)
    else:

        def uploader(path: Path) -> str:
            return PLACEHOLDER_URL.format(name=path.name)

    out_dir = args.out or Path(tempfile.mkdtemp(prefix="results-note-"))
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        body = build_body(note.read_text(), note.parent, patterns, uploader)
        (out_dir / "body.md").write_text(body)
        rendered = render_markdown(body, args.repo)
        (out_dir / "rendered.html").write_text(rendered)
        counts = check_render(rendered)
    except NoteRefusedError as refusal:
        print(f"[publish_issue] REFUSED: {refusal}\n[publish_issue] nothing was posted.")
        return 1
    print(f"[publish_issue] render ok: {counts.inline} inline and {counts.display} display formulas; body and render in {out_dir}")
    if not args.publish:
        print("[publish_issue] dry run: nothing uploaded or posted (pass --publish).")
        return 0
    labels = [label for label in args.labels.split(",") if label]
    issue = post_issue(args.repo, out_dir / "body.md", issue=args.issue, title=args.title, labels=labels)
    print(f"[publish_issue] {issue['html_url']}")
    if args.parent is not None:
        add_sub_issue(args.repo, args.parent, int(str(issue["id"])))
        print(f"[publish_issue] attached as a sub-issue of #{args.parent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

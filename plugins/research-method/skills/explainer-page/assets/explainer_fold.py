"""How a page of several sections is organised: every section closes to its heading, and the closed page is the index.

The owner, 20 Dec 2026, of a finished page: "it has too much stuff. And an index right at the top. Can we just have collapsed sections? And then
user can click on it and uncollapse it?", then "Ensure that this is also generic fix to the process." So every builder folds its sections with
`foldable`, in place of a table of questions and answers on top, and `publish` refuses a page that does not (`fold_problem`).
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping, Sequence

FOLD_STYLE = """h1.part{font-size:1.25rem;color:#4a5260;margin:2.2rem 0 .3rem}
.fold h2{margin:0;border-top:1px solid #d5dae1;padding:.8rem .4rem .8rem 2rem;position:relative;font-size:1.25rem}
.foldable .fold h2{cursor:pointer} .foldable .fold h2:hover{background:#f4f6f8}
.foldable .fold h2::before{content:"\\25B8";position:absolute;left:.5rem;color:#c2410c} .foldable .fold.open h2::before{content:"\\25BE"}
.foldable .fold:not(.open) .inside{display:none} .inside{padding:0 .4rem 1.6rem 2rem} #open-all{font:inherit;padding:.3rem .9rem;cursor:pointer}
@media (max-width:640px){.inside{padding-left:.4rem}} @media print{.foldable .fold:not(.open) .inside{display:block}}"""
FOLD_SCRIPT = """<script>(function(){const all=[...document.querySelectorAll('.fold')],button=document.getElementById('open-all');
document.body.classList.add('foldable');button.hidden=false;
const set=(s,open)=>{s.classList.toggle('open',open);s.querySelector('h2').setAttribute('aria-expanded',open);
button.textContent=all.every(x=>x.classList.contains('open'))?'Close all sections':'Open all sections'};
all.forEach(s=>{const h=s.querySelector('h2');h.tabIndex=0;h.setAttribute('role','button');set(s,false);
const flip=()=>set(s,!s.classList.contains('open'));h.addEventListener('click',flip);
h.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();flip()}})});
button.addEventListener('click',()=>{const open=!all.every(x=>x.classList.contains('open'));all.forEach(s=>set(s,open))});
const follow=()=>{const id=location.hash.slice(1);if(id==='open'||id.startsWith('step='))all.forEach(s=>set(s,true));
const h=id&&document.getElementById(id);if(h&&h.closest('.fold')){set(h.closest('.fold'),true);h.scrollIntoView()}};
window.addEventListener('hashchange',follow);follow()})();</script>"""

_FOLDED = re.compile(r'<section class="fold">\s*<h2\b')


def foldable(sections: Mapping[str, str], parts: Mapping[str, Sequence[str]] | None = None) -> str:
    """The sections (id -> HTML starting with its <h2>) as folds that start closed, under the titles of `parts` when given; add FOLD_STYLE to the page's style.

    A section's heading is its question with its short answer, so the closed page tells the story. Without scripts, and in print, every section
    stands open, and the written checks read all of the text.
    """
    parts = parts or {"": list(sections)}
    named = [name for names in parts.values() for name in names]
    if named != list(sections):
        msg = f"the parts name {named}, the page has {list(sections)}: every section belongs to one part, in the page's order"
        raise ValueError(msg)
    out = '<p><button id="open-all" hidden>Open all sections</button></p>'
    for title, names in parts.items():
        out += f'<h1 class="part">{html.escape(title)}</h1>' if title else ""
        for name in names:
            heading, inside = sections[name].split("</h2>", 1)
            out += f'<section class="fold">{heading}</h2><div class="inside">{inside}</div></section>'
    return out + FOLD_SCRIPT


def fold_problem(page_html: str) -> str | None:
    """Why the page's organisation is not the agreed one; None when it is, or when the page has a single section."""
    headings = len(re.findall(r"<h2\b", page_html))
    if headings < 2:  # noqa: PLR2004 - one section has nothing to fold
        return None
    folded = len(_FOLDED.findall(page_html))
    if folded < headings:
        return f"{headings - folded} of {headings} sections do not fold: build the page's sections with explainer_fold.foldable"
    if re.search(r'<a [^>]*href="#', page_html.split("<h2", 1)[0]):
        return "an index stands above the sections: drop it, the closed sections are the index"
    return None

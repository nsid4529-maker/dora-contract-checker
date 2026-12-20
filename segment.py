"""Split a contract's plain text into clauses, each with a citable location.

A clause starts at a numbered marker ("1.", "4.2", "A.", "Clause 7") or after a blank line. Lettered
sub-items ("(a)", "(ii)") stay inside their parent clause, so "Customer may terminate if: (a) ...; (b) ..."
is one unit. Each clause remembers the section number, the nearest heading and (for PDFs) the page.
"""
import re
from dataclasses import dataclass

PAGE = re.compile(r"^\[\[page (\d+)\]\]$")
# "1." / "4.2" / "4.2.1." / "A." -- a bare number needs its dot, so a wrapped line starting "30 days" is not a section
SECTION = re.compile(r"^(?:clause\s+|section\s+)?(\d{1,2}\.(?:\d{1,2}\.?){0,3}|[A-Z]\.)\s+(?=\S)")
SUBITEM = re.compile(r"^(\(?[a-z]{1,4}\)|\(\d{1,2}\)|[ivx]{1,4}\.)\s")
# A "heading": short line, no closing punctuation, not a sub-item.
HEADING = re.compile(r"^(?!(Download|Print|Share|Skip)\b)[A-Z][^.;:%]{2,80}(?<![,(])$")
# DORA addenda often label clauses "Service Location - Art 30.2.(b). The locations ..." -> heading + body
ART_LABEL = re.compile(r"^(?:\d{1,2}\.(?:\d{1,2}\.?){0,3}\s+|[A-Z]\.\s+)?(?P<title>[A-Z][^.]{2,140}?\s[-\u2013]\s*Art(?:icle|\.)?\s*[\d.()a-z ,]+?(?:and[^.]{0,40})?\.)\s+(?P<body>[A-Z].*)$")
FOOTER = re.compile(r"\bPage \d+ of \d+\b", re.I)  # running PDF footers, e.g. "... Addendum Page 3 of 3"


@dataclass
class Clause:
    doc: str
    section: str
    heading: str
    page: int | None
    text: str

    @property
    def location(self) -> str:
        parts = []
        if self.section:
            parts.append(f"§{self.section}")
        if self.heading and self.heading != self.section:
            parts.append(f'"{self.heading[:60]}"')
        if self.page:
            parts.append(f"p.{self.page}")
        return " ".join(parts) or "(unnumbered)"


def _is_heading(line: str) -> bool:
    return bool(HEADING.match(line)) and len(line.split()) <= 10 and not SUBITEM.match(line)


def segment(text: str, doc: str) -> list[Clause]:
    clauses: list[Clause] = []
    page, section, heading = None, "", ""
    buf: list[str] = []

    def flush():
        if buf:
            body = " ".join(buf).strip()
            head = heading
            if m := ART_LABEL.match(body):
                head, body = m.group("title"), m.group("body")
            if len(body.split()) >= 4:
                clauses.append(Clause(doc, section, head, page, body))
            buf.clear()

    prev_blank = True
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            prev_blank = True
            continue
        if m := PAGE.match(line):
            page = int(m.group(1))
            continue
        if FOOTER.search(line) and len(line.split()) <= 14:
            continue
        sec = SECTION.match(line)
        if sec:
            flush()
            section = sec.group(1).rstrip(".")
            rest = line[sec.end():]
            # "4. Audit Rights" on its own line is a heading for the section that follows
            if _is_heading(rest):
                heading = rest
                prev_blank = False
                continue
        elif SUBITEM.match(line):
            pass  # stays in the parent clause
        elif _is_heading(line) and (prev_blank or not buf or buf[-1].rstrip().endswith((".", ":", ";"))):
            flush()
            heading = line
            prev_blank = False
            continue
        elif prev_blank and buf:
            flush()
        buf.append(line)
        prev_blank = False
    flush()
    return clauses

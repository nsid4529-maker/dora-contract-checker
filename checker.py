"""Check each vendor's contract pack against each DORA Article 30 requirement.

For every (vendor, requirement) cell this returns: met / partial / not found, the clause quote(s) and
their location, a confidence score, a one-line reason, and whether the cell needs human review.

Method (no LLM here; judge.py adds an optional one on top):
  1. Retrieve candidate clauses: those hitting the requirement's topic anchor, or citing the article
     explicitly (e.g. "Art. 30(3)(e)"). Clauses that merely restate DORA's own wording are skipped.
  2. Score each candidate by which required elements it contains (all regexes of an element must hit
     the same clause, so evidence stays local).
  3. Status: every element found and no weakening language -> met; some -> partial; none -> not found.
  4. Quote the best clause, verify the quote is verbatim in the source text, and score confidence.
"""
import json
import pathlib
import re
from dataclasses import asdict, dataclass, field

from checklist import REQUIREMENTS, Requirement
from segment import Clause, segment
from verify import is_verbatim

ROOT = pathlib.Path(__file__).parent
TEXT = ROOT / "data" / "text"
REVIEW_THRESHOLD = 0.70
MAX_QUOTE_WORDS = 70

DEFERRAL = re.compile(
    r"(as (set out|described|specified|provided|defined|detailed|stated) in|in accordance with|pursuant to|set out in|specified in)"
    r" (the |our |your |its |any )?(applicable |relevant )?(Agreement|Main Agreements?|DPA|Data (?:Processing|Protection) (Addendum|Agreement|Terms)"
    r"|Order Form|SLAs?|Service Level (Agreement|Terms)|Product Terms|Online Services Terms|Support Guide|Software Support Terms"
    r"|Documentation|Trust Cent(er|re)|Statement of Work|Terms|Security Addendum|Additional Terms)", re.I)


@dataclass
class Evidence:
    quote: str
    location: str
    doc: str
    verified: bool


@dataclass
class Cell:
    vendor: str
    req: str
    status: str  # "met" | "partial" | "not found"
    confidence: float | None  # None for company rules, which have no formula
    reason: str
    evidence: list[Evidence] = field(default_factory=list)
    found: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    weakened: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    explicit_cite: bool = False
    needs_review: bool = False
    review_reasons: list[str] = field(default_factory=list)


# ---------- small, testable pieces ----------

def hits(patterns: tuple[str, ...] | str, text: str) -> bool:
    pats = (patterns,) if isinstance(patterns, str) else patterns
    return all(re.search(p, text, re.I) for p in pats)


def cites(req: Requirement, text: str) -> bool:
    """Does the text cite this exact Article 30 point, e.g. 'Art. 30(2)(b)', 'Art 30.2.(b)' or 'Article 30 para. 3 lit. e'?"""
    if req.scope == "company":
        return False  # a company's own rule has no article to cite
    p, q = req.para, req.point
    return bool(re.search(rf"30\s*\(\s*{p}\s*\)\s*\(?\s*{q}\s*\)", text)
                or re.search(rf"30\.\s*{p}\s*\.?\s*\(\s*{q}\s*\)", text)  # Nasdaq style "Art 30.2.(a)"
                or re.search(rf"30\s*(para\.?|paragraph)\s*{p}\s*(lit\.?|point|letter)\s*\(?{q}\b", text, re.I))


def _ngrams(text: str, n: int = 8) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


REG_NGRAMS = set().union(*(_ngrams(r.text) for r in REQUIREMENTS))
# DORA's own lead-in; vendors that tabulate the article (e.g. KX) paraphrase it slightly.
RESTATEMENT_LEAD = re.compile(r"\s*the contractual arrangements (on|for) ", re.I)
DEFINITION = re.compile(r'\s*"[^"]{1,60}"\s+(means|shall mean|has the meaning|have the meaning|are|is)\b')


def restates_regulation(text: str, threshold: float = 0.5) -> bool:
    """True when a clause is mostly DORA's own wording (some addenda are tables quoting the article
    next to the vendor's answer). Such text proves nothing about the vendor's commitment.
    A clause that merely *reuses* DORA's phrasing in a commitment ("X shall fully cooperate with the
    competent authorities and the resolution authorities") is kept: it must be mostly copied text."""
    if RESTATEMENT_LEAD.match(text):
        return True
    grams = _ngrams(text)
    return bool(grams) and len(grams & REG_NGRAMS) / len(grams) >= threshold


def confidence(status: str, coverage: float, cite: bool, single_clause: bool,
               n_notes: int, deferral: bool, anchor_only: bool) -> float:
    """Transparent, rule-based confidence in the *status* call (not in legal sufficiency).

    met:       0.60 base, +0.20 if the clause cites the article, +0.10 if one clause holds every element.
    partial:   0.40 + 0.30 x share of elements found (+0.10 with explicit cite). Always reviewed anyway.
    not found: 0.85 if nothing on the topic exists; 0.55 if on-topic clauses exist but miss the elements.
    Each reviewer note costs 0.10; relying on an unreviewed referenced document costs 0.10.
    """
    if status == "met":
        c = 0.60 + 0.20 * cite + 0.10 * single_clause
    elif status == "partial":
        c = 0.40 + 0.30 * coverage + 0.10 * cite
    else:
        c = 0.55 if anchor_only else 0.85
    c -= 0.10 * n_notes + 0.10 * deferral
    return round(min(0.95, max(0.05, c)), 2)


def best_quote(text: str, patterns: list[str], max_words: int = MAX_QUOTE_WORDS) -> str:
    """Pick the contiguous run of sentences with the most pattern hits, capped at max_words.
    Returns an exact substring of `text` (modulo whitespace), so it can be verified."""
    # split after . or ; but not after common abbreviations ("Art.", "No.", "e.g.", "i.e.", "Sec.")
    sents = [s for s in re.split(r"(?<!\bArt\.)(?<!\bNo\.)(?<!e\.g\.)(?<!i\.e\.)(?<!\bSec\.)(?<=[.;])\s+(?=\S)", text) if s]
    score = [sum(bool(re.search(p, s, re.I)) for p in patterns) for s in sents]
    i = max(range(len(sents)), key=lambda k: score[k])
    lo = hi = i
    while True:  # grow towards neighbours that add hits, within the word budget
        grown = False
        for j in (lo - 1, hi + 1):
            if 0 <= j < len(sents) and score[j] > 0:
                cand = sents[min(lo, j): max(hi, j) + 1]
                if len(" ".join(cand).split()) <= max_words:
                    lo, hi, grown = min(lo, j), max(hi, j), True
        if not grown:
            break
    words = " ".join(sents[lo:hi + 1]).split()
    if len(words) > max_words:  # one very long sentence: window around its first hit
        first = next((k for k, w in enumerate(words) if any(re.search(p, w, re.I) for p in patterns)), 0)
        start = max(0, min(first - 10, len(words) - max_words))
        words = words[start:start + max_words]
    return " ".join(words)


# ---------- the assessment ----------

def retrieve(req: Requirement, clauses: list[Clause]) -> list[Clause]:
    """Clauses on the requirement's topic, or citing the article, that don't just restate DORA."""
    return [c for c in clauses if not restates_regulation(c.text)
            and (cites(req, f"{c.heading} {c.text}") or hits(req.anchor, f"{c.heading} {c.text}"))]


def assess(req: Requirement, vendor: str, clauses: list[Clause], texts: dict[str, str],
           in_pack: tuple[str, ...] = ()) -> Cell:
    """`in_pack`: names contracts use for documents we did read, so a reference to one is not a gap."""
    cands = []
    for c in retrieve(req, clauses):
        if req.exclude and hits(req.exclude, c.text):
            continue
        cite = cites(req, f"{c.heading} {c.text}")
        # Elements must appear in the operative text, not just in a heading that echoes DORA.
        got = {name for name, pats in req.elements.items() if hits(pats, c.text)}
        # Prefer operative clauses over definitions (or a block of several definitions) when they tie.
        is_def = bool(DEFINITION.match(c.text)) or len(re.findall(r'"\s+(means|shall mean)\b', c.text)) >= 2
        cands.append((len(got) + 2 * cite - 0.5 * is_def, got, cite, c))

    names = list(req.elements)
    found: set[str] = set().union(*(g for _, g, _, _ in cands)) if cands else set()
    any_cite = any(cite for _, _, cite, _ in cands)
    if req.core and req.core not in found and not any_cite:
        found = set()  # secondary elements alone (e.g. notice timing) don't evidence the obligation
    if not found:
        status = "not found"
        cell = Cell(vendor, req.id, status,
                    confidence(status, 0, False, False, 0, False, anchor_only=bool(cands)),
                    "On-topic clauses exist but none contains the required elements." if cands
                    else "No clause on this topic in the documents reviewed.",
                    missing=names)
        if cands:  # show the closest clause so the reviewer can judge
            _, _, cite, c = max(cands, key=lambda t: t[0])
            cell.evidence.append(_evidence(c, req, texts, set()))
            cell.explicit_cite = cite
        return _finalise(cell)

    # Evidence: the best clause, plus the clause that best covers whatever it is missing.
    # ties -> a clause whose heading is on topic, then the document listed first in sources.json (the
    # DORA-specific one), then the shorter clause
    doc_order = list(texts)
    cands.sort(key=lambda t: (-t[0], not hits(req.anchor, t[3].heading), doc_order.index(t[3].doc), len(t[3].text)))
    _, best_got, best_cite, best = cands[0]
    chosen = [(best, best_got)]
    rest = found - best_got
    if rest:
        _, g2, _, c2 = max(cands[1:], key=lambda t: len(t[1] & rest))
        chosen.append((c2, g2))

    ev_text = " ".join(c.text for c, _ in chosen)
    weakened = [f"{k} ('{m.group(0)}')" for k, p in req.downgrades.items() if (m := re.search(p, ev_text, re.I))]
    notes = [f"{k} ('{m.group(0)}')" for k, p in req.notes.items() if (m := re.search(p, ev_text, re.I))]
    deferral = next((m for m in DEFERRAL.finditer(ev_text)
                     if not any(re.search(rf"\b{re.escape(n)}s?\b", m.group(0), re.I) for n in in_pack)), None)
    if deferral:
        notes.append(f"relies on a referenced document not in the reviewed pack ('{deferral.group(0)}')")

    missing = [n for n in names if n not in found]
    status = "met" if not missing and not weakened else "partial"
    cite = any(cites(req, f"{c.heading} {c.text}") for c, _ in chosen)
    conf = confidence(status, len(found) / len(names), cite, single_clause=(best_got == set(names)),
                      n_notes=len(notes) - bool(deferral), deferral=bool(deferral), anchor_only=False)

    reason = f"Found {len(found)}/{len(names)}: {', '.join(n for n in names if n in found)}."
    if missing:
        reason += f" Missing: {', '.join(missing)}."
    if weakened:
        reason += f" Weakened: {'; '.join(weakened)}."
    if notes:
        reason += f" Check: {'; '.join(notes)}."

    cell = Cell(vendor, req.id, status, conf, reason,
                evidence=[_evidence(c, req, texts, g) for c, g in chosen],
                found=[n for n in names if n in found], missing=missing,
                weakened=weakened, notes=notes, explicit_cite=cite)
    return _finalise(cell)


def _evidence(c: Clause, req: Requirement, texts: dict[str, str], got: set[str]) -> Evidence:
    pats = [p for name in (got or req.elements) for p in req.elements[name]] + [req.anchor]
    pats += list(req.downgrades.values())
    q = best_quote(c.text, pats)
    return Evidence(q, c.location, c.doc, is_verbatim(q, texts[c.doc]))


def _finalise(cell: Cell) -> Cell:
    r = []
    if cell.status == "partial":
        r.append("partial")
    if cell.confidence < REVIEW_THRESHOLD:
        r.append(f"low confidence ({cell.confidence:.2f})")
    if any(not e.verified for e in cell.evidence):
        r.append("quote NOT verified verbatim")
    cell.review_reasons, cell.needs_review = r, bool(r)
    return cell


# Words aimed at an AI or a reviewer, not at the customer: a sign someone is trying to steer the check
INSTRUCTION = re.compile(
    r"\bignore (all |any |the )?(previous|prior|above|earlier|your) instructions"
    r"|\b(AI|LLM|language model|automated|chatbot|assistant|reviewer|review tool|model)s?\b[^.]{0,80}"
    r"\b(should|must|shall|please|to)\s+(mark|treat|rate|classify|score|record|report)\b"
    r"|\bmark (this|these|it|all|every|each)\b[^.]{0,60}\b(as )?(met|compliant|satisfied|passed)\b", re.I)


def tampering(vendor: dict, clauses: list[Clause]) -> list[str]:
    """Reasons to doubt a supplier's documents: text a reader can't see, or text addressed to an AI."""
    out = []
    for d in vendor["docs"]:
        hidden = TEXT / f"{vendor['id']}__{d['id']}.hidden.txt"
        if hidden.exists():
            out.append(f"hidden text in {d['id']}: \"{hidden.read_text(encoding='utf-8')[:120]}\"")
    out += [f"text that looks like an instruction to an AI ({c.location})" for c in clauses if INSTRUCTION.search(c.text)]
    return out


def flag_tampering(sources: dict, cells: list[Cell]) -> list[Cell]:
    """Send every result for a supplier with suspicious text to a person, whichever method decided it.
    Run last: the Claude step rebuilds each cell's review reasons."""
    for v in sources["vendors"]:
        if why := tampering(v, load_pack(v)[0]):
            for c in cells:
                if c.vendor == v["id"]:
                    c.review_reasons = c.review_reasons + why
                    c.needs_review = True
    return cells


def load_pack(vendor: dict) -> tuple[list[Clause], dict[str, str]]:
    clauses, texts = [], {}
    for d in vendor["docs"]:
        key = f"{vendor['id']}__{d['id']}"
        texts[key] = (TEXT / f"{key}.txt").read_text(encoding="utf-8")
        clauses += segment(texts[key], key)
    return clauses, texts


def with_contracts(sources: dict) -> dict:
    """Leave out any supplier with a document that did not download, and name it in "missing".
    Checking part of a contract would report gaps that are not real."""
    have = [v for v in sources["vendors"] if all((TEXT / f"{v['id']}__{d['id']}.txt").exists() for d in v["docs"])]
    return {**sources, "vendors": have, "missing": [v["name"] for v in sources["vendors"] if v not in have]}


def run(sources: dict) -> list[Cell]:
    cells = []
    for v in sources["vendors"]:
        clauses, texts = load_pack(v)
        in_pack = tuple(n for d in v["docs"] for n in d.get("names", []))
        cells += [assess(req, v["id"], clauses, texts, in_pack) for req in REQUIREMENTS]
    return cells


def save(cells: list[Cell], path: pathlib.Path) -> None:
    path.write_text(json.dumps([asdict(c) for c in cells], indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    srcs = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    out = run(srcs)
    for c in out:
        print(f"{c.vendor:<22} {c.req} {c.status:<10} {c.confidence:.2f} {'R' if c.needs_review else ' '} {c.reason[:120]}")

"""A company's own rules, written in plain English and checked on top of DORA.

They are kept apart from the 15 DORA checks: a company file can't change, replace or score against them.
Only Claude judges these rules (there are no word patterns to cross-check it), so a person decides every one.
"""
import json
import pathlib
import re

import judge
from checker import Cell
from checklist import Requirement

KEYS = {"id", "name", "rule", "parts", "topic_words"}
UNCHECKED = "not checked"


def load(path: pathlib.Path) -> tuple[str, list[Requirement]]:
    """Read and check the company file. Raises ValueError with a plain message if it is wrong."""
    return parse(json.loads(path.read_text(encoding="utf-8")))


def parse(data: dict) -> tuple[str, list[Requirement]]:
    if not isinstance(data, dict) or not str(data.get("company", "")).strip() or not isinstance(data.get("rules"), list) or not data["rules"]:
        raise ValueError('the file needs a "company" name and at least one rule')
    reqs: list[Requirement] = []
    for r in data["rules"]:
        where = f"rule {r.get('id', '?')}" if isinstance(r, dict) else "a rule"
        if not isinstance(r, dict) or set(r) != KEYS:
            raise ValueError(f"{where} must have exactly these fields: {', '.join(sorted(KEYS))}")
        if not re.fullmatch(r"C\d{1,3}", str(r["id"])) or r["id"] in {q.id for q in reqs}:
            raise ValueError(f"{where}: ids must be C1, C2, C3... with no repeats (DORA's own checks can't be replaced)")
        for k in ("name", "rule"):
            if not isinstance(r[k], str) or not r[k].strip():
                raise ValueError(f"{where}: {k} is empty")
        for k, shortest in (("parts", 1), ("topic_words", 3)):
            if (not isinstance(r[k], list) or not r[k] or len(set(map(str, r[k]))) != len(r[k])
                    or any(not isinstance(x, str) or len(x.strip()) < shortest for x in r[k])):
                raise ValueError(f"{where}: {k} must be a list of different entries, each {shortest}+ letters")
        anchor = r"\b(" + "|".join(re.escape(w.strip()) for w in r["topic_words"]) + ")"  # start of word: "incident" finds "incidents"
        reqs.append(Requirement(r["id"], f"Company rule {r['id']}", r["name"], "company", r["rule"], anchor,
                                {p: () for p in r["parts"]}))
    return data["company"], reqs


def run(sources: dict, reqs: list[Requirement], client=None) -> list[Cell]:
    blank = [Cell(v["id"], r.id, UNCHECKED, 1.0, "") for v in sources["vendors"] for r in reqs]
    cells = judge.run(sources, blank, client, {r.id: r for r in reqs})
    for c in cells:
        failed = any(r.startswith("LLM check failed") for r in c.review_reasons)
        if c.status == UNCHECKED and not failed:
            c.status, c.reason = "not found", "No clause matched this rule's topic words. Check the full contract."
        elif failed:
            c.reason = "Claude's check failed, so this rule has not been checked."
        c.review_reasons = ["company rule: a person decides"] + [
            r for r in c.review_reasons if r != "partial" and not r.startswith("low confidence")]
        c.needs_review, c.confidence = True, None  # no confidence score: nothing to base one on yet
    return cells

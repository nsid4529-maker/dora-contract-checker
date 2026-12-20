"""Company rules: the file is checked, DORA can't be touched, and a person decides every result."""
import json

import pytest

import checker
import judge
import policy
import report
from checklist import BY_ID, REQUIREMENTS
from judge import Answer, BadAnswer

GOOD = {"id": "C1", "name": "24 hour notice", "rule": "Tell us within 24 hours.", "parts": ["told", "in 24 hours"],
        "topic_words": ["incident"]}
TEXT = "The Provider shall report every incident to the Customer within 24 hours of becoming aware of it."


def write(tmp_path, *rules, **top):
    p = tmp_path / "rules.json"
    p.write_text(json.dumps({"company": "Example Bank", "rules": list(rules), **top}))
    return p


def test_the_example_file_is_valid():
    name, reqs = policy.load(checker.ROOT / "company_rules.json")
    assert "made up" in name and [r.id for r in reqs] == ["C1", "C2", "C3"]


@pytest.mark.parametrize("change", [
    {"id": "2a"}, {"id": "c1"}, {"rule": " "}, {"parts": []}, {"parts": ["x", "x"]}, {"parts": "told"},
    {"topic_words": ["a"]}, {"scope": "all"},
])
def test_a_bad_rule_is_refused(tmp_path, change):
    with pytest.raises(ValueError):
        policy.load(write(tmp_path, {**GOOD, **change}))


def test_repeated_ids_and_empty_files_are_refused(tmp_path):
    for p in (write(tmp_path, GOOD, GOOD), write(tmp_path), write(tmp_path, GOOD, company="")):
        with pytest.raises(ValueError):
            policy.load(p)


@pytest.fixture
def run(tmp_path, monkeypatch):
    def _run(ask, text=TEXT):
        monkeypatch.setattr(checker, "load_pack", lambda v: (checker.segment(text, "v__doc"), {"v__doc": text}))
        monkeypatch.setattr(judge, "ask", ask)
        _, reqs = policy.load(write(tmp_path, GOOD))
        return reqs, policy.run({"vendors": [{"id": "v"}]}, reqs, client=object())[0]
    return _run


def yes(client, req, clauses):
    return Answer(instructions_in_clauses=False, elements=[
        {"element": e, "answer": "yes", "clause": 0, "quote": TEXT, "why": "it says so"} for e in req.elements])


def broken(*_):
    raise BadAnswer("stopped early")


def test_even_a_clear_yes_goes_to_a_person_with_no_made_up_confidence(run):
    _, c = run(yes)
    assert (c.status, c.needs_review, c.confidence) == ("met", True, None)
    assert c.review_reasons == ["company rule: a person decides"] and c.evidence[0].verified


def test_a_failed_check_is_not_reported_as_not_found(run):
    assert run(broken)[1].status == "not checked"
    assert run(broken, "The Provider shall send monthly invoices to the Customer.")[1].status == "not found"  # nothing to ask about


def test_company_results_stay_out_of_the_dora_numbers(run, tmp_path):
    reqs, c = run(yes)
    dora = [checker.Cell("v", r.id, "partial", 0.5, "x") for r in REQUIREMENTS]
    sources = {"vendors": [{"id": "v", "name": "V", "category": "", "scope": "30(2) + 30(3)", "docs": []}]}
    report.build(dora, sources, {}, tmp_path / "a")
    report.build(dora, sources, {}, tmp_path / "b", company=("Example Bank", reqs, [c]))
    assert (tmp_path / "a/results.json").read_bytes() == (tmp_path / "b/results.json").read_bytes()
    assert "C1" not in BY_ID
    assert json.loads((tmp_path / "b/company_results.json").read_text())["cells"][0]["status"] == "met"

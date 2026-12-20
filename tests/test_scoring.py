import pathlib

import pytest

from checker import Cell, assess, best_quote, cites, confidence, restates_regulation, _finalise
from checklist import BY_ID, REQUIREMENTS
from segment import segment
from verify import is_verbatim

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run_on(text: str, req_id: str):
    req = BY_ID[req_id]
    return assess(req, "test", segment(text, "doc"), {"doc": text})


# ---- confidence formula ----

def test_confidence_met_with_citation_and_single_clause_is_highest():
    assert confidence("met", 1, True, True, 0, False, False) == 0.90
    assert confidence("met", 1, False, False, 0, False, False) == 0.60


def test_confidence_penalties_and_bounds():
    assert confidence("met", 1, False, False, 2, True, False) == pytest.approx(0.30)
    assert 0.05 <= confidence("partial", 0, False, False, 9, True, False) <= 0.95


def test_confidence_not_found_depends_on_whether_topic_exists():
    assert confidence("not found", 0, False, False, 0, False, anchor_only=False) == 0.85
    assert confidence("not found", 0, False, False, 0, False, anchor_only=True) == 0.55


# ---- status calls on small synthetic clauses ----

def test_exit_clause_with_all_elements_is_met_and_quote_verified():
    text = ("12.1 Exit. Upon termination the Provider shall provide a transition period of twelve (12) months "
            "during which it will continue to provide the Services and assist the Customer to migrate to another provider.")
    cell = run_on(text, "3f")
    assert cell.status == "met"
    assert cell.evidence and all(e.verified for e in cell.evidence)


def test_transition_left_to_negotiation_is_downgraded_to_partial():
    text = ("12.1 Exit. Upon termination the Provider shall provide a transition period of twelve (12) months "
            "during which it will continue to provide the Services and assist the Customer to migrate to another provider, "
            "on terms to be agreed in good faith negotiations.")
    cell = run_on(text, "3f")
    assert cell.status == "partial" and cell.weakened and cell.needs_review


def test_audit_capped_once_per_year_is_partial():
    text = ("7.1 Audit. The Customer, its appointed auditor and any competent authority may audit and inspect the Provider "
            "on-site and take copies, no more than once per calendar year, and the Provider will share SOC 2 reports and "
            "details of scope and frequency.")
    cell = run_on(text, "3e")
    assert cell.status == "partial"
    assert any("capped" in w for w in cell.weakened)


def test_missing_topic_is_not_found_with_high_confidence():
    cell = run_on("1.1 Fees. The Customer shall pay all fees within thirty days of invoice.", "3d")
    assert cell.status == "not found" and cell.confidence == 0.85 and not cell.needs_review


def test_timing_without_notice_obligation_is_not_found():
    # notice *timing* words alone must not count when there is no notification duty (core element rule)
    cell = run_on("3.1 Reporting. Reports are produced promptly and within 5 days of month end.", "3b")
    assert cell.status == "not found"


def test_clause_that_only_restates_dora_is_ignored():
    text = ("The contractual arrangements for the provision of critical or important functions shall include the "
            "obligation of the ICT third-party service provider to participate and fully cooperate in the financial "
            "entity's TLPT as referred to in Articles 26 and 27.")
    assert restates_regulation(text)
    assert run_on(text, "3d").status == "not found"


def test_vendor_commitment_reusing_dora_words_is_kept():
    text = "G. Cooperation. Amplitude shall fully cooperate with the competent authorities and the resolution authorities of Customer."
    assert not restates_regulation(text)
    assert run_on(text, "2g").status == "met"


def test_unverified_quote_forces_review():
    from checker import Evidence
    cell = Cell("v", "2a", "met", 0.9, "r", evidence=[Evidence("made up", "§1", "doc", verified=False)])
    assert _finalise(cell).needs_review


# ---- helpers ----

@pytest.mark.parametrize("text", ["Art. 30(3)(e)", "Article 30 (3) (e)", "Art 30.3 (e)", "Art 30.3.(e)", "Article 30 para. 3 lit. e"])
def test_article_citation_formats(text):
    assert cites(BY_ID["3e"], text)


def test_citation_does_not_match_other_point():
    assert not cites(BY_ID["3e"], "Art. 30(3)(f)")


def test_best_quote_is_substring_and_capped():
    text = " ".join(f"Sentence {i} is filler." for i in range(40)) + " The Provider will notify the Customer of any material impact."
    q = best_quote(text, [r"notify", r"material"], max_words=20)
    assert is_verbatim(q, text) and "notify" in q and len(q.split()) <= 20


def test_regulation_text_in_checklist_is_verbatim_from_official_journal():
    dora = (ROOT / "data" / "text" / "dora.txt").read_text(encoding="utf-8")
    for req in REQUIREMENTS:
        assert is_verbatim(req.text, dora), req.article


# ---- mistakes found when Microsoft's DPA, Product Terms and SLA were added ----
def test_gdpr_transfer_notice_is_not_notice_of_a_location_change():
    text = ("process the Personal Data only on documented instructions, including transfers to a third country, unless "
            "required by law; in such a case, the Provider shall inform Customer of that requirement before processing.")
    assert "advance notice of location change" in run_on(text, "2b").missing


def test_unrelated_if_any_does_not_weaken_service_levels():
    text = "Service Levels are set out below and may be updated. Uptime is 99.9%. The successor, if any, is listed online."
    assert run_on(text, "2e").status == "met"


def test_incident_help_at_rates_current_on_the_day_is_weakened_not_missing():
    text = ("5.1 Provider will provide assistance with an ICT Incident at a cost determined pursuant to its published "
            "support offerings current as of the date of the ICT Incident.")
    cell = run_on(text, "2f")
    assert cell.status == "partial" and cell.weakened and not cell.missing


@pytest.mark.parametrize("name", ["DPA", "Data Protection Addendum", "Product Terms", "Service Level Agreement"])
def test_reference_to_a_document_in_the_pack_is_not_flagged(name):
    text = f"6.6 As set out in the {name}, Provider may engage a subcontractor with prior notice to Customer."
    args = BY_ID["2a"], "v", segment(text, "doc"), {"doc": text}
    assert assess(*args).notes
    assert not assess(*args, in_pack=(name,)).notes


# ---- findings from the code review of 18 Dec 2026 ----
def test_making_subcontractors_test_their_plans_is_not_testing_your_own():
    theirs = "6.4 Provider will require that Important Providers implement and test business continuity plans."
    own = "6.4 Provider will implement and test business continuity plans."
    assert "plans are tested" not in run_on(theirs, "3c").found
    assert "plans are tested" in run_on(own, "3c").found


def test_exchange_is_not_a_change():
    assert "updates and revisions" in run_on("The Service Levels are described below for Exchange Online.", "2e").missing


def test_conditional_sla_is_weakened():
    assert run_on("The SLAs are, where applicable, described in Annex 2 and may be updated.", "2e").status == "partial"


@pytest.mark.parametrize("text, is_target", [
    ("Uptime Percentage Service Credit < 99.9% 10% < 99% 25%", True),
    ("Service Credit applies where >10% of volumes within this deployment do not meet SLA.", False),
    ("Customer shall pay 110% of the fee and Provider keeps the service levels in effect before termination.", False),
])
def test_percentage_must_measure_the_service(text, is_target):
    assert ("quantitative targets" in run_on(text, "3a").found) == is_target


def test_tie_goes_to_the_clause_with_the_on_topic_heading():
    first = "Risk\n\nProvider assesses the location from which a vendor will provide services."
    second = "Location of Customer Data\n\nProvider will store Customer Data at rest within the geographic area that Customer selects."
    cell = assess(BY_ID["2b"], "v", segment(first, "a") + segment(second, "b"), {"a": first, "b": second})
    assert cell.evidence[0].doc == "b"

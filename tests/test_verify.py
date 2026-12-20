import checker
from verify import is_verbatim, locate, squash

SOURCE = """4.2 Audit Rights.
Customer may audit the Provider\n[[page 3]]\nonce per year , on 30 days' notice."""


def test_exact_quote_is_verified():
    assert is_verbatim("Customer may audit the Provider", SOURCE)


def test_whitespace_line_breaks_and_page_markers_are_ignored():
    assert is_verbatim("Customer may audit the Provider once per year, on 30 days' notice.", SOURCE)


def test_changed_word_fails():
    assert not is_verbatim("Customer may audit the Provider twice per year", SOURCE)


def test_dropped_word_fails():
    assert not is_verbatim("Customer may audit Provider", SOURCE)


def test_reordered_phrase_fails():
    assert not is_verbatim("on 30 days' notice, once per year", SOURCE)


def test_empty_quote_is_never_verified():
    assert not is_verbatim("   ", SOURCE)


def test_case_is_not_forgiven():
    assert not is_verbatim("customer MAY audit the provider", SOURCE)


def test_locate_returns_offset_or_minus_one():
    assert locate("Audit Rights", SOURCE) == squash(SOURCE).index("Audit Rights")
    assert locate("not in there", SOURCE) == -1


def test_a_supplier_with_a_missing_document_is_left_out_and_named(tmp_path, monkeypatch):
    monkeypatch.setattr(checker, "TEXT", tmp_path)
    for name in ("a__x", "b__x"):
        (tmp_path / f"{name}.txt").write_text("text")
    docs = [{"id": "x"}]
    out = checker.with_contracts({"vendors": [{"id": "a", "name": "A", "docs": docs}, {"id": "b", "name": "B", "docs": docs + [{"id": "y"}]}]})
    assert [v["id"] for v in out["vendors"]] == ["a"] and out["missing"] == ["B"]

import io
import zipfile

from fetch import to_text

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def word(body: str) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
    return to_text(buf.getvalue())


def para(text: str, level: int | None = None) -> str:
    num = "" if level is None else f'<w:pPr><w:numPr><w:ilvl w:val="{level}"/><w:numId w:val="1"/></w:numPr></w:pPr>'
    return f"<w:p>{num}<w:r><w:t>{text}</w:t></w:r></w:p>"


def test_word_file_keeps_paragraphs_and_joins_split_runs():
    text = word("<w:p><w:r><w:t>Customer may </w:t></w:r><w:r><w:t>extract data.</w:t></w:r></w:p>"
                "<w:p><w:r><w:t>Second clause.</w:t></w:r></w:p>")
    assert text == "Customer may extract data.\n\nSecond clause."


def test_word_list_items_stay_with_their_lead_in():
    text = word(para("Provider will notify Customer at least 90 days in advance of:") + para("any change of region;", 0)
                + para("any new subprocessor.", 0) + para("Next clause."))
    assert text == ("Provider will notify Customer at least 90 days in advance of: any change of region; "
                    "any new subprocessor.\n\nNext clause.")


def test_numbered_sections_are_not_glued_together():
    assert word(para("Provider shall notify of:", 0) + para("changes.", 1) + para("Audit.", 0)) == (
        "Provider shall notify of: changes.\n\nAudit.")


CELLS = [["Uptime Percentage", "Service Credit"], ["&lt; 99.9%", "10%"]]


def test_small_tables_become_one_clause_in_word_and_html():
    joined = "Uptime Percentage Service Credit < 99.9% 10%"
    rows = "".join("<w:tr>" + "".join(f"<w:tc>{para(c)}</w:tc>" for c in r) + "</w:tr>" for r in CELLS)
    assert word(f"<w:tbl>{rows}</w:tbl>") == joined
    rows = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in CELLS)
    assert to_text(f"<html><body><table>{rows}</table></body></html>".encode()) == joined


def test_tables_of_prose_keep_cells_apart():
    prose = "word " * 30
    html = f"<html><body><table><tr><td>{prose}</td><td>Our answer.</td></tr></table></body></html>"
    assert to_text(html.encode()).split("\n\n")[-1] == "Our answer."

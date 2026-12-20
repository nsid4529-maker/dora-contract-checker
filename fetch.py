"""Download and cache the regulation and the vendor contract documents listed in sources.json.

Raw bytes go to data/raw/, extracted plain text to data/text/, and data/manifest.json records
source URL, final URL, retrieval time and SHA-256 for each file. Cached files are never re-downloaded
unless --refresh is passed.
"""
import argparse
import datetime as dt
import hashlib
import io
import json
import pathlib
import re
import time
import zipfile
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

ROOT = pathlib.Path(__file__).parent
RAW, TEXT = ROOT / "data" / "raw", ROOT / "data" / "text"
MANIFEST = ROOT / "data" / "manifest.json"
# Generic UA: identifies the tool, carries no personal details.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; dora-contract-research/0.1)"}
POLITE_DELAY_S = 5  # one request every 5s (KX's robots.txt asks for crawl-delay 5)

PAGE_MARK = "\n[[page {n}]]\n"  # page markers let the checker cite PDF page numbers

_CHAR_MAP = str.maketrans({
    "“": '"', "”": '"', "‘": "'", "’": "'", " ": " ",
    "–": "-", "—": "-", "‑": "-", "ﬁ": "fi", "ﬂ": "fl", "​": "",
})


def normalise(text: str) -> str:
    """Unify quotes/dashes/spaces so quotes can be matched reliably. Keeps line breaks."""
    text = text.translate(_CHAR_MAP)
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def pdf_to_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "".join(PAGE_MARK.format(n=i) + (p.extract_text() or "") for i, p in enumerate(reader.pages, 1))


def table_text(rows: list[list[str]]) -> str | None:
    """A table of short cells (e.g. uptime against credit) as one clause, or one per row if it is long.
    None for a table that is really page layout (prose in cells), whose cells stay separate paragraphs."""
    if any(len(c.split()) > 25 for r in rows for c in r):
        return None
    lines = [" ".join(" ".join(r).split()) for r in rows]
    return (" " if sum(len(x.split()) for x in lines) <= 60 else "\n\n").join(lines)


def docx_to_text(data: bytes) -> str:
    """Text of a Word file, one blank line between paragraphs. List items are joined to the lead-in they
    complete ("Provider will notify Customer of:"). Word stores no page numbers."""
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(data))
    root = ElementTree.fromstring(z.read("word/document.xml"))
    styles = ElementTree.fromstring(z.read("word/styles.xml")) if "word/styles.xml" in z.namelist() else []
    styles = {s.get(w + "styleId"): s for s in styles if s.tag == w + "style"}
    for parent in list(root.iter()):  # text boxes are stored twice (Choice + legacy Fallback); drop the copy
        for child in [c for c in parent if c.tag.endswith("}Fallback")]:
            parent.remove(child)

    def text(el) -> str:
        return "".join(t.text or "" if t.tag == w + "t" else " " for t in el.iter()
                       if t.tag in (w + "t", w + "tab", w + "br"))

    def numbering(el) -> tuple[str, int] | None:
        """(list id, level) from the paragraph itself or, failing that, its style."""
        while el is not None:
            ppr = el.find(w + "pPr")
            num = ppr.find(w + "numPr") if ppr is not None else None
            if num is not None and num.find(w + "numId") is not None:
                lvl = num.find(w + "ilvl")
                return num.find(w + "numId").get(w + "val"), int(lvl.get(w + "val")) if lvl is not None else 0
            ref = el.find(w + "basedOn") if el.tag == w + "style" else ppr.find(w + "pStyle") if ppr is not None else None
            el = styles.get(ref.get(w + "val")) if ref is not None else None
        return None

    tables = {}  # paragraph inside a data table -> the table's text (first paragraph) or "" (the rest)
    for tbl in root.iter(w + "tbl"):
        joined = table_text([[" ".join(map(text, c.iter(w + "p"))) for c in r.iter(w + "tc")] for r in tbl.iter(w + "tr")])
        if joined is not None:
            for i, p in enumerate(tbl.iter(w + "p")):
                tables.setdefault(p, "" if i else joined)

    out, prev, first = [], None, None  # first: numbering of the current lead-in's first item
    for p in root.iter(w + "p"):
        num, t = (None, tables[p]) if p in tables else (numbering(p), text(p))
        if not t.strip():
            continue
        if num and out and (first and num[0] == first[0] and num[1] >= first[1]
                            or num != prev and out[-1].rstrip().endswith(":")):
            first = first or num
            out[-1] += " " + t
        else:
            first = None
            out.append(t)
        prev = num
    return "\n\n".join(out)


def html_to_text(data: bytes) -> str:
    soup = BeautifulSoup(data, "lxml")
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "form", "svg", "button", "aside"]):
        tag.decompose()
    main = soup.find("main") or soup.find("article") or soup.body or soup
    for tbl in main.find_all("table"):
        if joined := table_text([[c.get_text(" ") for c in r.find_all(["td", "th"])] for r in tbl.find_all("tr")]):
            tbl.string = joined
    for br in main.find_all("br"):
        br.replace_with("\n")
    for tag in main.find_all(["p", "div", "li", "tr", "td", "h1", "h2", "h3", "h4", "h5", "h6", "section", "table"]):
        tag.insert_before("\n")
        tag.append("\n")
    return main.get_text("")


def to_text(data: bytes) -> str:
    if data[:5] == b"%PDF-":
        return normalise(pdf_to_text(data))
    return normalise(docx_to_text(data) if data[:4] == b"PK\x03\x04" else html_to_text(data))


# Inline styles that hide text from a reader. `(?<![\w-])` keeps "background-color" from matching "color".
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|(?<![\w-])font-size\s*:\s*0(px|pt|em|rem|%)?\s*(;|!|$)"
                           r"|(?<![\w-])opacity\s*:\s*0(\.0+)?\s*(;|!|$)|(?<![\w-])color\s*:\s*(#fff\b|#ffffff\b|white\b|transparent\b)", re.I)


def hidden_text(data: bytes, checked: str) -> list[str]:
    """Text a person reading the document can't see but this tool reads: a place to hide instructions or
    keywords. A piece counts only if it ends up in `checked` (the text the tool reads) and is not also somewhere
    a reader can see, so hidden menus and white headings repeating the visible title don't.
    shortcut: inline styles, Word's hidden or white text and tiny PDF text only; CSS classes and white PDF
    text are missed. Add a renderer-based check if a supplier is ever caught hiding text another way."""
    hidden, shown = [], []
    if data[:5] == b"%PDF-":
        def visit(t, cm, tm, font, size):
            (hidden if t.strip() and 0 < abs(size * tm[0] * cm[0]) < 4 else shown).append(t)  # under 4 points high
        for page in PdfReader(io.BytesIO(data)).pages:
            page.extract_text(visitor_text=visit)
        hidden = ["".join(hidden)]
    elif data[:4] == b"PK\x03\x04":
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        root = ElementTree.fromstring(zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml"))
        coloured = {el for el in root.iter()  # a table cell, paragraph or run with a coloured background
                    for shd in el.findall(f"{w}tcPr/{w}shd") + el.findall(f"{w}pPr/{w}shd") + el.findall(f"{w}rPr/{w}shd")
                    if shd.get(w + "fill", "auto").upper() not in ("AUTO", "FFFFFF")}
        on_colour = {p for el in coloured for p in el.iter(w + "p")}
        for para in root.iter(w + "p"):  # the hidden runs of one paragraph form one piece
            runs = []
            for run in para.findall(w + "r"):
                props = run.find(w + "rPr")
                colour = props.find(w + "color") if props is not None else None
                text = "".join(t.text or "" for t in run.iter(w + "t"))
                white = colour is not None and colour.get(w + "val", "").upper() == "FFFFFF" and para not in on_colour \
                    and run not in coloured
                if props is not None and (props.find(w + "vanish") is not None or white):
                    runs.append(text)
                else:
                    shown.append(text)
            hidden.append("".join(runs))
            shown.append(" ")
    else:
        soup = BeautifulSoup(data, "lxml")
        found = [e for e in soup.find_all(True) if e.has_attr("hidden") or _HIDDEN_STYLE.search(e.get("style") or "")]
        hidden = [e.get_text(" ") for e in found]
        for e in found:
            e.clear()
        shown = [soup.get_text(" ")]
    flat, visible = " ".join(checked.split()), " ".join(normalise("".join(shown)).split())
    pieces = (" ".join(normalise(p).split()) for p in hidden)
    return list(dict.fromkeys(p for p in pieces if p and p in flat and p not in visible))


def download(url: str, dest: pathlib.Path, refresh: bool) -> dict | None:
    if dest.exists() and not refresh:
        return None
    time.sleep(POLITE_DELAY_S)
    headers = dict(HEADERS)
    if "publications.europa.eu" in url:  # Cellar content negotiation: English XHTML of the OJ act
        headers.update({"Accept": "application/xhtml+xml", "Accept-Language": "eng"})
    r = requests.get(url, headers=headers, timeout=60)
    r.raise_for_status()
    dest.write_bytes(r.content)
    return {"final_url": r.url, "content_type": r.headers.get("content-type", ""),
            "retrieved_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}


def trim(text: str, start: str | None, end: str | None) -> str:
    """Cut web-page chrome (menus, footers) using text anchors from sources.json. `end` is kept."""
    if start:
        text = text[text.index(start):]
    if end:
        text = text[: text.index(end) + len(end)]
    return text


def all_docs(sources: dict):
    reg = sources["regulation"]
    yield reg["id"], reg["url"], reg["title"], {}
    for v in sources["vendors"]:
        for d in v["docs"]:
            yield f"{v['id']}__{d['id']}", d["url"], d["title"], d


def main(refresh: bool = False) -> None:
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    RAW.mkdir(parents=True, exist_ok=True)
    TEXT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    for key, url, title, doc in all_docs(sources):
        raw_path = RAW / f"{key}.bin"
        try:
            meta = download(url, raw_path, refresh)
        except requests.RequestException as e:
            print(f"  FAILED {key}: {e}")
            continue
        data = raw_path.read_bytes()
        if meta:
            manifest[key] = {"title": title, "url": url, **meta}
        manifest[key].update({"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
        try:
            text = trim(to_text(data), doc.get("start"), doc.get("end"))
        except ValueError:  # an error page, or the supplier rewrote it: don't check the wrong text
            print(f"  FAILED {key}: the page no longer has the text sources.json expects")
            (TEXT / f"{key}.txt").unlink(missing_ok=True)
            if meta:
                raw_path.unlink()
            continue
        (TEXT / f"{key}.txt").write_text(text, encoding="utf-8")
        hidden = TEXT / f"{key}.hidden.txt"
        if found := hidden_text(data, text):
            hidden.write_text("\n".join(found), encoding="utf-8")
            print(f"  WARNING {key}: text a reader can't see: {found[0][:80]!r}")
        else:
            hidden.unlink(missing_ok=True)
        print(f"  {key:<36} {len(text.split()):>7,} words  {'(fetched)' if meta else '(cached)'}")
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download even if cached")
    main(ap.parse_args().refresh)

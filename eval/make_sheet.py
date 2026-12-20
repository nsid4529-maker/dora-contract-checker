"""Draw 20 fresh cells and write a blind hand-check page (no tool verdicts shown).

    .venv/bin/python eval/make_sheet.py    # writes eval/hand_check_fresh.html
"""
import csv
import html
import json
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import checker
import score
from checklist import BY_ID, REQUIREMENTS

SEED, N = 20261220, 20
# Not fresh: all of Microsoft (rules reworked on it), plus cells whose results were read while fixing the tools.
SEEN_VENDORS = {"microsoft"}
SEEN = {("cloud_software_group", r) for r in ("2a", "3a", "3f")} | {
    ("kx", "2d"), ("kx", "3d"), ("ice", "3e"), ("deutsche_boerse", "2a"), ("deutsche_boerse", "2e"),
    ("pure_storage", "3d"), ("commvault", "3b"), ("incident_io", "2e")}

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DORA hand check</title><style>
:root{color-scheme:light dark}body{font:16px/1.55 -apple-system,"Segoe UI",sans-serif;max-width:820px;margin:0 auto;padding:24px 16px 100px}
section{border:1px solid #8886;border-radius:10px;padding:16px;margin:20px 0}h2{font-size:18px;margin:0 0 6px}
blockquote{margin:8px 0;padding:6px 12px;border-left:3px solid #6a8fc7}.small{font-size:13px;opacity:.8}
label{margin-right:18px;cursor:pointer}textarea{width:100%;box-sizing:border-box;font:inherit;margin-top:8px}
pre{white-space:pre-wrap;font:14px/1.5 inherit;font-family:inherit;max-height:60vh;overflow:auto;border:1px solid #8886;padding:10px}summary{cursor:pointer;margin:8px 0}fieldset{border:0;padding:0;margin:12px 0 0}legend{font-weight:600}
footer{position:fixed;bottom:0;left:0;right:0;padding:12px 16px;background:Canvas;border-top:1px solid #8886;text-align:center}
button{font:inherit;padding:6px 16px}</style></head><body>
<h1>Check these 20 cells by hand</h1>
<p>For each one, read what DORA asks for, then read the contract clauses and pick an answer.</p>
<ul><li><b>Met:</b> the contract covers every part DORA asks for.</li>
<li><b>Partial:</b> it covers some parts, or a part falls short of DORA's wording.</li>
<li><b>Not found:</b> it doesn't commit to this at all.</li></ul>
<p>Judge against DORA's wording, not a perfect contract. A fee or condition is a gap only if DORA rules it out or it lets the supplier avoid the duty. "May" is not a promise. Repeating DORA's text without agreeing to it doesn't count.</p>
<p>The clauses shown were picked by topic words, so some are irrelevant and one could be missing. Before you answer "not found" or "partial", open the full contract text and search it for the missing part. Don't look at the reports until you've finished.</p>
__CELLS__
<footer><span id="n" role="status"></span> <button id="copy">Copy my answers</button></footer>
<script>
const K='dora-fresh-__SEED__';let A={};try{A=JSON.parse(localStorage.getItem(K))||{}}catch(e){}
const S=[...document.querySelectorAll('section')];
const save=()=>{try{localStorage.setItem(K,JSON.stringify(A))}catch(e){}document.getElementById('n').textContent=S.filter(s=>A[s.id]&&A[s.id].s).length+' of '+S.length+' answered'};
for(const s of S){const a=A[s.id]||={};const t=s.querySelector('textarea');t.value=a.t||'';t.oninput=()=>{a.t=t.value;save()};
 for(const r of s.querySelectorAll('input')){r.checked=r.value===a.s;r.onchange=()=>{a.s=r.value;save()}}}
document.getElementById('copy').onclick=async e=>{const q=x=>'"'+String(x||'').replace(/"/g,'""').replace(/\\n/g,' ')+'"';
 const c='vendor,req,my_status,what I found in the source\\n'+S.map(s=>[...s.id.split('|'),A[s.id].s||'',q(A[s.id].t)].join(',')).join('\\n');
 try{await navigator.clipboard.writeText(c);e.target.textContent='Copied'}catch(_){prompt('Copy this:',c)}};
save();</script></body></html>"""


def main() -> None:
    sources = json.loads((checker.ROOT / "sources.json").read_text(encoding="utf-8"))
    done = {(r["vendor"], r["req"]) for n in ("first_pass", "holdout")
            for r in csv.DictReader((score.HERE / f"hand_check_{n}.csv").open(encoding="utf-8"))}
    vendors = {v["id"]: v for v in sources["vendors"] if v["id"] not in SEEN_VENDORS}
    pool = [(v, r.id) for v in vendors for r in REQUIREMENTS if (v, r.id) not in done | SEEN]
    picks = sorted(random.Random(SEED).sample(pool, N))
    e, out = html.escape, []
    for i, (vid, rid) in enumerate(picks, 1):
        v, r = vendors[vid], BY_ID[rid]
        all_clauses, texts = checker.load_pack(v)
        shown = checker.retrieve(r, all_clauses)
        clauses = "".join(f"<blockquote>{e(c.text)}<div class='small'>{e(c.location)}</div></blockquote>" for c in shown)
        links = " · ".join(f'<a href="{e(d["url"])}" target="_blank" rel="noopener">{e(d["title"])}</a>' for d in v["docs"])
        radios = "".join(f'<label><input type="radio" name="c{i}" value="{s}"> {s.capitalize()}</label>' for s in ("met", "partial", "not found"))
        out.append(f"<section id='{vid}|{rid}'><h2>{i}. {e(v['name'])}: {e(r.name)}</h2><div class='small'>Article {r.article}</div>"
                   f"<p><b>DORA asks for:</b> {e(r.text)}</p><p><b>Parts to look for:</b> {e('; '.join(r.elements))}</p>"
                   f"<details open><summary>Contract clauses on this topic ({len(shown)})</summary>{clauses or '<p>None found. Read the full contract below.</p>'}</details>"
                   f"<details><summary>Full contract text ({sum(len(t.split()) for t in texts.values()):,} words)</summary>"
                   f"<pre>{e(chr(10).join(texts.values()))}</pre></details>"
                   f"<p class='small'>Original online: {links}</p><fieldset><legend>Your answer</legend>{radios}</fieldset>"
                   f"<textarea rows='2' aria-label='Why' placeholder='Why? One line, with the section number'></textarea></section>")
    path = score.HERE / "hand_check_fresh.html"
    path.write_text(PAGE.replace("__SEED__", str(SEED)).replace("__CELLS__", "\n".join(out)), encoding="utf-8")
    print(f"{len(pool)} fresh cells; drew {N}: {', '.join(f'{a} {b}' for a, b in picks)}\nwrote {path}")


if __name__ == "__main__":
    main()

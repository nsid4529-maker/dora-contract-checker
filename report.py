"""Write output/report.html (matrix + review queue + per-vendor gaps), results.json and results.csv."""
import csv
import html
import json
import pathlib
from dataclasses import asdict

from checker import Cell
from checklist import EURLEX, REQUIREMENTS

OUT = pathlib.Path(__file__).parent / "output"
METHOD = {False: "Verdicts come from word rules, which match wording, not meaning.",
          True: "Claude read the retrieved clauses and judged each element; word rules ran as a cross-check, "
                "and any disagreement is in the review queue."}
POINTS = {"met": 1.0, "partial": 0.5, "not found": 0.0}


def coverage(cells: list[Cell], scope: str) -> dict:
    """Share of requirements met (partial = half). 30(3) only counts if the vendor offers critical terms."""
    s2 = [c for c in cells if c.req.startswith("2")]
    s3 = [c for c in cells if c.req.startswith("3")]
    pct = lambda cs: round(100 * sum(POINTS[c.status] for c in cs) / len(cs)) if cs else None
    return {"art30_2": pct(s2), "art30_3": pct(s3) if not scope.startswith("30(2) only") else None}


def build(cells: list[Cell], sources: dict, manifest: dict, out: pathlib.Path = OUT, llm: bool = False,
          company: tuple | None = None) -> None:
    """`company`: (name, its rules, their cells). Kept out of the DORA counts and scores."""
    out.mkdir(parents=True, exist_ok=True)
    rows = [asdict(c) for c in cells]
    (out / "results.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    with (out / "results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["vendor", "requirement", "status", "confidence", "needs_review", "reason", "quote", "location", "quote_verified"])
        for c in cells:
            e = c.evidence[0] if c.evidence else None
            w.writerow([c.vendor, c.req, c.status, c.confidence, c.needs_review, c.reason,
                        e.quote if e else "", e.location if e else "", e.verified if e else ""])

    vendors = []
    for v in sources["vendors"]:
        vc = [c for c in cells if c.vendor == v["id"]]
        docs = [{"title": d["title"], "url": d["url"], "note": d.get("note", ""),
                 "retrieved": manifest.get(f"{v['id']}__{d['id']}", {}).get("retrieved_at", "")[:10]} for d in v["docs"]]
        vendors.append({"id": v["id"], "name": v["name"], "category": v["category"], "scope": v["scope"],
                        "docs": docs, "coverage": coverage(vc, v["scope"])})
    reqs = [{"id": r.id, "article": r.article, "name": r.name, "scope": r.scope, "text": r.text} for r in REQUIREMENTS]
    n_quotes = sum(len(c.evidence) for c in cells)
    n_ok = sum(e.verified for c in cells for e in c.evidence)
    data = {"cells": rows, "vendors": vendors, "reqs": reqs, "eurlex": EURLEX, "method": METHOD[llm],
            "stats": {"cells": len(cells), "review": sum(c.needs_review for c in cells),
                      "quotes": n_quotes, "verified": n_ok,
                      "met": sum(c.status == "met" for c in cells), "partial": sum(c.status == "partial" for c in cells),
                      "nf": sum(c.status == "not found" for c in cells)}}
    if company:
        name, rules, pcells = company
        data["policy"] = {"company": name, "cells": [asdict(c) for c in pcells],
                          "rules": [{"id": r.id, "article": r.article, "name": r.name, "scope": r.scope, "text": r.text} for r in rules]}
        (out / "company_results.json").write_text(json.dumps(data["policy"], indent=2, ensure_ascii=False), encoding="utf-8")
    missing = f" <b>Not checked, because a document did not download: {html.escape(', '.join(sources['missing']))}.</b>" if sources.get("missing") else ""
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    (out / "report.html").write_text(TEMPLATE.replace("__N__", str(len(vendors))).replace("__MISSING__", missing)
                                     .replace("__DATA__", payload), encoding="utf-8")


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>DORA Contract Checker</title>
<style>
:root{--bg:#fbfbf9;--fg:#1d1d1b;--muted:#6b6b66;--line:#e4e3de;--card:#fff;
--met:#2f7d4f;--met-bg:#dff0e5;--part:#9a6a00;--part-bg:#fbefcf;--nf:#a3362f;--nf-bg:#f8dcd8;--accent:#2b4c7e}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecebe6;--muted:#9c9b94;--line:#2e2d2a;--card:#1f1f1d;
--met:#7fd19c;--met-bg:#1d3a28;--part:#f0c25a;--part-bg:#3d3112;--nf:#f0948c;--nf-bg:#45201d;--accent:#8fb0e3}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif}
main{max-width:1280px;margin:0 auto;padding:28px 16px 60px}h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 10px}
.sub{color:var(--muted);max-width:900px}.kpis{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;min-width:120px}.kpi b{display:block;font-size:20px}
.kpi span{color:var(--muted);font-size:12px}.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--card)}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
.matrix th.req{font-size:11px;font-weight:600;min-width:62px;text-align:center;cursor:help}.matrix th.grp{text-align:center;font-size:12px;color:var(--muted)}
.matrix td.v{white-space:nowrap;font-weight:600}.matrix td.v small{display:block;font-weight:400;color:var(--muted);font-size:11px}
.cell{text-align:center;cursor:pointer;font-size:12px;font-weight:600;border-left:1px solid var(--line)}
.cell:hover{outline:2px solid var(--accent);outline-offset:-2px}.cell.sel{outline:2px solid var(--accent);outline-offset:-2px}
.met{background:var(--met-bg);color:var(--met)}.partial{background:var(--part-bg);color:var(--part)}.nf{background:var(--nf-bg);color:var(--nf)}
.cell .flag{font-size:10px;font-weight:400;display:block;opacity:.85}.na{opacity:.45}
.legend{display:flex;gap:14px;flex-wrap:wrap;margin:8px 0;color:var(--muted);font-size:12px}.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;vertical-align:-2px;margin-right:4px}
#detail{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin-top:12px;min-height:80px}
blockquote{margin:8px 0;padding:8px 12px;border-left:3px solid var(--accent);background:var(--bg);font-family:Georgia,serif}
.badge{display:inline-block;font-size:11px;padding:1px 7px;border-radius:99px;border:1px solid var(--line);margin-right:6px;color:var(--muted)}
.ok{color:var(--met)}.bad{color:var(--nf)}a{color:var(--accent)}.muted{color:var(--muted)}
.vgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}.vcard{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}
.vcard h3{margin:0 0 2px;font-size:15px}.bar{height:6px;background:var(--line);border-radius:3px;overflow:hidden;margin:4px 0 8px}.bar i{display:block;height:100%;background:var(--met)}
.vcard ul{margin:6px 0 0;padding-left:18px}.vcard li{margin:2px 0}.queue td{font-size:13px}.queue tr{cursor:pointer}.queue tr:hover td{background:var(--bg)}
.note{font-size:12px;color:var(--muted);margin-top:8px}details summary{cursor:pointer;color:var(--accent)}
</style></head><body><main>
<h1>DORA Article 30 contract check: __N__ ICT providers</h1>
<p class="sub">Each provider's public DORA addendum (and, for Microsoft, the Financial Services Amendment, DPA, Product Terms and SLA it relies on) checked against the
key contractual provisions of <a id="eurlex" href="#">Regulation (EU) 2022/2554, Article 30</a>. Every finding cites a quote that was machine-verified
to appear verbatim in the source. Partial, low-confidence or unverified findings go to the human review queue. <span id="method"></span> <b>This is not a compliance verdict or legal advice.</b> It shows what the documents read do and don't say:
public documents may differ from what a firm actually signs, and the main agreement, DPA and SLA these addenda refer to were not reviewed for the other vendors.__MISSING__</p>
<div class="kpis" id="kpis"></div>

<h2>Vendor × requirement matrix</h2>
<div class="legend"><span><i class="met"></i>met</span><span><i class="partial"></i>partial</span><span><i class="nf"></i>not found in the documents read (it may be in one that wasn't)</span>
<span>⚑ = in review queue</span><span>Faded 30(3) cells = vendor offers 30(2) terms only</span><span>Click a cell for the clause</span></div>
<div class="scroll"><table class="matrix" id="matrix"></table></div>
<div id="detail"><span class="muted">Select a cell to see the quoted clause, its location, the confidence score and the reasoning.</span></div>

<div id="policy" hidden><h2 id="pname"></h2>
<p class="sub">The company's own rules, separate from DORA and not counted in any DORA score. Claude judged these with no second check, so <b>a person decides every one</b>. Click a cell for the quote; it opens above.</p>
<div class="scroll"><table class="matrix" id="pmatrix"></table></div></div>

<h2>Human review queue</h2>
<p class="sub">Cells that are partial, below 0.70 confidence, or whose quote failed verification (and, in an LLM run, where Claude and the rules disagree), sorted by confidence (lowest first). Click a row to open it above.</p>
<div class="scroll"><table class="queue" id="queue"></table></div>

<h2>Per-vendor gap summary</h2>
<p class="sub">The score counts met as 1 and partial as ½, over the requirements in scope. A low score does not mean a vendor is non-compliant: the missing terms may be in a document that was not read, or in the contract a firm actually signed. Each card lists the documents read.</p>
<div class="vgrid" id="vendors"></div>
<p class="note">Sources: see each vendor card. Regulation text from the EU Publications Office (Official Journal L 333, 27.12.2022). Method, limits and accuracy (labels made by Claude Code, not a person): README.md and FINDINGS.md.</p>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const cls={met:'met',partial:'partial','not found':'nf'};const short={met:'MET',partial:'PART','not found':'—'};
const V=Object.fromEntries(D.vendors.map(v=>[v.id,v]));const R=Object.fromEntries(D.reqs.map(r=>[r.id,r]));
const C=Object.fromEntries(D.cells.map(c=>[c.vendor+'|'+c.req,c]));
const P=D.policy;if(P){for(const r of P.rules)R[r.id]=r;for(const c of P.cells)C[c.vendor+'|'+c.req]=c}
document.getElementById('eurlex').href=D.eurlex;document.getElementById('method').textContent=D.method;
const s=D.stats;document.getElementById('kpis').innerHTML=[
 [s.cells,'cells checked (__N__ × 15)'],[s.met,'met'],[s.partial,'partial'],[s.nf,'not found'],[s.review,'sent to human review'],[`${s.verified}/${s.quotes}`,'quotes verified verbatim']]
 .map(([b,t])=>`<div class="kpi"><b>${b}</b><span>${t}</span></div>`).join('');
const r2=D.reqs.filter(r=>r.scope==='all'),r3=D.reqs.filter(r=>r.scope!=='all');
let h=`<tr><th></th><th class="grp" colspan="${r2.length}">Art. 30(2): all ICT services</th><th class="grp" colspan="${r3.length}">Art. 30(3): critical or important functions</th></tr><tr><th>Vendor</th>`;
for(const r of D.reqs)h+=`<th class="req" title="${esc(r.article+' '+r.name)}">${r.article.replace('30','')}<br><span class="muted" style="font-weight:400">${esc(r.name.split(' ')[0])}</span></th>`;
h+='</tr>';
for(const v of D.vendors){h+=`<tr><td class="v">${esc(v.name)}<small>${esc(v.category)}</small></td>`;
 for(const r of D.reqs){const c=C[v.id+'|'+r.id];const na=r.scope!=='all'&&v.scope.startsWith('30(2) only');
  h+=`<td class="cell ${cls[c.status]} ${na?'na':''}" data-k="${v.id}|${r.id}" title="${esc(r.article+' '+r.name+': '+c.status+' ('+c.confidence.toFixed(2)+')')}">${short[c.status]}<span class="flag">${c.needs_review?'⚑ ':''}${c.confidence.toFixed(2)}</span></td>`;}
 h+='</tr>';}
document.getElementById('matrix').innerHTML=h;
const art=r=>r.scope==='company'?esc(r.article):'Article '+esc(r.article);
function show(k){document.querySelectorAll('.cell.sel').forEach(e=>e.classList.remove('sel'));const el=document.querySelector(`.cell[data-k="${k}"]`);if(el)el.classList.add('sel');
 const c=C[k],v=V[c.vendor],r=R[c.req];
 let x=`<div><span class="badge ${cls[c.status]}" style="border:none">${c.status.toUpperCase()}</span>${c.confidence==null?'':`<span class="badge">confidence ${c.confidence.toFixed(2)}</span>`}${c.explicit_cite?'<span class="badge">vendor cites this article</span>':''}${c.needs_review?`<span class="badge bad">review: ${esc(c.review_reasons.join(', '))}</span>`:''}</div>
 <h3 style="margin:8px 0 2px">${esc(v.name)} · ${art(r)}: ${esc(r.name)}</h3><p>${esc(c.reason)}</p>`;
 for(const e of c.evidence)x+=`<blockquote>“${esc(e.quote)}”</blockquote><div class="muted" style="font-size:12px">${esc(e.location)} · ${esc(e.doc.split('__')[1].replace('_',' '))} · <span class="${e.verified?'ok':'bad'}">${e.verified?'✓ verified verbatim in source':'✗ NOT found verbatim in source'}</span></div>`;
 if(!c.evidence.length)x+='<p class="muted">No clause on this topic was found in the documents reviewed.</p>';
 x+=`<details style="margin-top:10px"><summary>What ${art(r)} requires</summary><blockquote>${esc(r.text)}</blockquote></details>`;
 document.getElementById('detail').innerHTML=x;}
document.getElementById('matrix').addEventListener('click',e=>{const t=e.target.closest('.cell');if(t)show(t.dataset.k)});
if(P){document.getElementById('policy').hidden=false;document.getElementById('pname').textContent='Company policy: '+P.company;
 document.getElementById('pmatrix').innerHTML='<tr><th>Vendor</th>'+P.rules.map(r=>`<th class="req" title="${esc(r.text)}">${esc(r.id)}<br><span class="muted" style="font-weight:400">${esc(r.name)}</span></th>`).join('')+'</tr>'+
 D.vendors.map(v=>`<tr><td class="v">${esc(v.name)}</td>`+P.rules.map(r=>{const c=C[v.id+'|'+r.id];return `<td class="cell ${cls[c.status]||''}" data-k="${v.id}|${r.id}">${esc(c.status.toUpperCase())}<span class="flag">⚑ a person decides</span></td>`}).join('')+'</tr>').join('');
 document.getElementById('pmatrix').addEventListener('click',e=>{const t=e.target.closest('.cell');if(t){show(t.dataset.k);document.getElementById('detail').scrollIntoView({behavior:'smooth',block:'center'})}});}
const q=D.cells.filter(c=>c.needs_review).sort((a,b)=>a.confidence-b.confidence);
document.getElementById('queue').innerHTML='<tr><th>Vendor</th><th>Article</th><th>Status</th><th>Conf.</th><th>Why review</th><th>Reason</th></tr>'+
 q.map(c=>`<tr data-k="${c.vendor}|${c.req}"><td>${esc(V[c.vendor].name)}</td><td>${esc(R[c.req].article)}</td><td class="${cls[c.status]}">${esc(c.status)}</td><td>${c.confidence.toFixed(2)}</td><td>${esc(c.review_reasons.join(', '))}</td><td>${esc(c.reason)}</td></tr>`).join('');
document.getElementById('queue').addEventListener('click',e=>{const t=e.target.closest('tr[data-k]');if(t){show(t.dataset.k);document.getElementById('detail').scrollIntoView({behavior:'smooth',block:'center'})}});
document.getElementById('vendors').innerHTML=D.vendors.map(v=>{const cs=D.reqs.map(r=>C[v.id+'|'+r.id]);
 const only2=v.scope.startsWith('30(2) only');const gaps=cs.filter(c=>c.status!=='met'&&!(only2&&c.req.startsWith('3')));
 const bar=(p,l,q)=>{const n=s=>cs.filter(c=>c.req.startsWith(q)&&c.status===s).length;return p==null?`<div class="muted" style="font-size:12px">${l}: not offered</div>`:`<div style="font-size:12px">${l}: ${n('met')} met, ${n('partial')} partial, ${n('not found')} not found <span class="muted">(score ${p}%)</span></div><div class="bar"><i style="width:${p}%"></i></div>`};
 return `<div class="vcard"><h3>${esc(v.name)}</h3><div class="muted" style="font-size:12px">${esc(v.scope)}</div>
 ${bar(v.coverage.art30_2,'Art. 30(2)','2')}${bar(v.coverage.art30_3,'Art. 30(3)','3')}
 <b style="font-size:12px">To check (${gaps.length})</b><ul>${gaps.map(c=>`<li><a href="#" data-k="${c.vendor}|${c.req}">${esc(R[c.req].article)}</a> ${esc(R[c.req].name)}: <span class="${cls[c.status]}" style="background:none">${esc(c.status)}</span>${c.weakened.length?` <span class="muted">(${esc(c.weakened[0].split(' (')[0])})</span>`:''}</li>`).join('')||'<li>none</li>'}</ul>
 <div class="note"><b>Documents read</b><br>${v.docs.map(d=>`<a href="${esc(d.url)}">${esc(d.title)}</a> · retrieved ${esc(d.retrieved)}${d.note?` · ${esc(d.note)}`:''}`).join('<br>')}</div></div>`}).join('');
document.getElementById('vendors').addEventListener('click',e=>{const a=e.target.closest('a[data-k]');if(a){e.preventDefault();show(a.dataset.k);document.getElementById('matrix').scrollIntoView({behavior:'smooth'})}});
</script></body></html>
"""

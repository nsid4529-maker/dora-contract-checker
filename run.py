"""One command: fetch (or reuse cached) documents -> check every vendor x requirement -> write the report.

    .venv/bin/python run.py            # uses cached documents in data/
    .venv/bin/python run.py --refresh  # re-download everything first
    .venv/bin/python run.py --llm      # also have Claude judge meaning; writes output/llm/ (paid API calls)
    .venv/bin/python run.py --rules company_rules.json   # also check a company's own rules with Claude;
                                                         # writes output/company/ (paid API calls)
"""
import argparse
import json
import pathlib

import checker
import fetch
import report

ROOT = pathlib.Path(__file__).parent


def main(refresh: bool, llm: bool = False, rules: pathlib.Path | None = None) -> None:
    out, company = report.OUT, None
    if rules:  # check the company file before doing anything slow or paid
        import policy
        out = report.OUT / "company"
        try:
            name, company_reqs = policy.load(rules)
        except (OSError, ValueError) as e:
            raise SystemExit(f"{rules}: {e}")
    elif llm:
        out = report.OUT / "llm"

    print("1/3 documents")
    fetch.main(refresh)
    sources = checker.with_contracts(json.loads((ROOT / "sources.json").read_text(encoding="utf-8")))
    if sources["missing"]:
        print(f"    NOT CHECKED, a document did not download: {', '.join(sources['missing'])}. Run again to retry, or save\n"
              "    the page from the link in sources.json as data/raw/<name shown above>.bin")
    if not sources["vendors"]:
        raise SystemExit("    no contracts to check, so no report was written")
    manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))

    print(f"2/3 checking (retrieval + rules{', then Claude' if llm or rules else '; no LLM'})")
    cells = checker.run(sources)
    if llm or rules:
        import anthropic
        import judge
        try:
            if llm:
                cells = judge.run(sources, cells)
            if rules:
                company = (name, company_reqs, policy.run(sources, company_reqs))
        except (anthropic.AnthropicError, TypeError) as e:
            if isinstance(e, TypeError) and "authentication" not in str(e):  # the SDK's "no credentials" error
                raise
            raise SystemExit(f"    stopped, no report written: {e}\n"
                             "    Sign in with `ant auth login` or set ANTHROPIC_API_KEY. Finished answers are cached.")
        why = [r for c in cells + (company[2] if company else []) for r in c.review_reasons]
        print(f"    Claude and the rules disagree on {sum(r.startswith('rules said') for r in why)} DORA cells; "
              f"{sum(r.startswith('LLM check failed') for r in why)} LLM checks failed")
    cells = checker.flag_tampering(sources, cells)
    if company:
        company = (*company[:2], checker.flag_tampering(sources, company[2]))
    bad = [(c.vendor, c.req) for c in cells for e in c.evidence if not e.verified]
    print(f"    {len(cells)} cells, {sum(c.needs_review for c in cells)} for human review, "
          f"{sum(len(c.evidence) for c in cells) - len(bad)}/{sum(len(c.evidence) for c in cells)} quotes verified verbatim")
    if bad:
        print(f"    UNVERIFIED quotes (sent to review): {bad}")

    print("3/3 report")
    report.build(cells, sources, manifest, out, llm, company)
    print(f"    wrote {out / 'report.html'}, results.json, results.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download source documents")
    ap.add_argument("--llm", action="store_true", help="have Claude judge meaning too (paid API calls)")
    ap.add_argument("--rules", type=pathlib.Path, metavar="FILE", help="also check a company's own rules (paid API calls)")
    args = ap.parse_args()
    main(args.refresh, args.llm, args.rules)

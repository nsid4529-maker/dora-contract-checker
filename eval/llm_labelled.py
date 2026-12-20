"""Have Claude judge only the 32 labelled cells, then score it. Cheap way to test a prompt change.

    .venv/bin/python eval/llm_labelled.py    # paid API calls; answers are cached for a later full run
"""
import csv
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import checker
import judge
import score

OUT = score.HERE.parent / "output" / "llm_labelled.json"

if __name__ == "__main__":
    labelled = {(r["vendor"], r["req"]) for p in score.LABELS.values() for r in csv.DictReader(p.open(encoding="utf-8"))}
    sources = json.loads((checker.ROOT / "sources.json").read_text(encoding="utf-8"))
    cells = judge.run(sources, [c for c in checker.run(sources) if (c.vendor, c.req) in labelled])
    checker.save(cells, OUT)
    print("first run, old prompt")
    score.main(score.HERE / "llm_first_run_results.json")
    print("\nthis run")
    score.main(OUT)

"""Score a results file against the 32 labels (made by Claude Code reading the source text, not by a person).

    .venv/bin/python eval/score.py                              # current output/results.json
    .venv/bin/python eval/score.py eval/first_pass_results.json # the frozen first pass
"""
import csv
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
LABELS = {"first-pass sample (20, random seed 30)": HERE / "hand_check_first_pass.csv",
          "holdout (12, random seed 2026, drawn after tuning)": HERE / "hand_check_holdout.csv"}


def main(results_path: pathlib.Path) -> None:
    got = {(c["vendor"], c["req"]): c for c in json.loads(results_path.read_text(encoding="utf-8"))}
    print(f"results: {results_path}")
    for name, path in LABELS.items():
        every = list(csv.DictReader(path.open(encoding="utf-8")))
        rows = [r for r in every if (r["vendor"], r["req"]) in got]
        wrong = [(r["vendor"], r["req"], got[(r["vendor"], r["req"])]["status"], r["my_status"])
                 for r in rows if got[(r["vendor"], r["req"])]["status"] != r["my_status"]]
        missed = [w for w in wrong if not got[(w[0], w[1])]["needs_review"]]
        print(f"  {name}: {len(rows) - len(wrong)}/{len(rows)} statuses match the label; "
              f"{len(missed)} of {len(wrong)} errors escaped the review queue"
              + (f"; {len(every) - len(rows)} labelled cells not in these results" if len(rows) < len(every) else ""))
        for v, q, tool, me in wrong:
            print(f"      {v} {q}: tool={tool!r} label={me!r}")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "output" / "results.json")

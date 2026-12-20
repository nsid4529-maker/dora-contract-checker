#!/bin/sh
# One command: set up the venv (first time only), run the checker, then the tests.
#   ./run.sh                              check all suppliers and write output/
#   ./run.sh --refresh                    download the contracts again first
#   ./run.sh --llm                        also have Claude judge meaning (paid API calls)
#   ./run.sh --rules company_rules.json   also check a company's own rules (paid API calls)
#   ./run.sh app                          write company rules in a browser form
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/pytest ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
[ "$1" = "app" ] && exec .venv/bin/python rules_app.py
.venv/bin/python run.py "$@"
.venv/bin/python -m pytest -q

"""A form for writing company rules, so nobody has to edit company_rules.json by hand.

    .venv/bin/python rules_app.py      # or ./run.sh app, or double-click "Edit company rules.command"

Runs only on this computer. Free: it makes no API calls.
"""
import json
import os
import pathlib
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import checker
import policy

ROOT = pathlib.Path(__file__).parent
PORT = 8765
MAX_BYTES = 1_000_000


def matches(reqs: list, packs: dict) -> dict:
    """For each rule, the suppliers with no clause matching its topic words."""
    return {r.id: [name for name, clauses in packs.items() if not checker.retrieve(r, clauses)] for r in reqs}


def make_server(path: pathlib.Path, port: int = PORT) -> ThreadingHTTPServer:
    sources = checker.with_contracts(json.loads((ROOT / "sources.json").read_text(encoding="utf-8")))
    packs = {v["name"]: checker.load_pack(v)[0] for v in sources["vendors"]}

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code: int, body: bytes, kind: str = "application/json") -> None:
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def reply_json(self, code: int, data: dict) -> None:
            self.reply(code, json.dumps(data).encode())

        def from_this_page(self) -> bool:
            """Other websites open in the same browser must not be able to read or change the rules."""
            host = f"127.0.0.1:{self.server.server_port}"
            return self.headers.get("Host") == host and self.headers.get("Origin", f"http://{host}") == f"http://{host}"

        def do_GET(self) -> None:
            if not self.from_this_page():
                return self.reply_json(403, {"error": "not allowed"})
            if self.path == "/":
                return self.reply(200, (ROOT / "rules_app.html").read_bytes(), "text/html")
            if self.path != "/rules":
                return self.reply_json(404, {"error": "no such page"})
            if not path.exists():
                return self.reply_json(200, {"company": "", "rules": [], "unmatched": {}, "suppliers": len(packs)})
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                _, reqs = policy.parse(data)
            except (OSError, ValueError) as e:
                return self.reply_json(500, {"error": f"{path.name} can't be read: {e}"})
            self.reply_json(200, {**data, "unmatched": matches(reqs, packs), "suppliers": len(packs)})

        def do_POST(self) -> None:
            if not self.from_this_page() or self.headers.get("Content-Type") != "application/json":
                return self.reply_json(403, {"error": "not allowed"})
            size = self.headers.get("Content-Length", "")
            if self.path != "/rules" or not size.isdigit() or int(size) > MAX_BYTES:
                return self.reply_json(400, {"error": "that request can't be saved"})
            try:
                data = json.loads(self.rfile.read(int(size)))
                _, reqs = policy.parse(data)
            except ValueError as e:
                return self.reply_json(400, {"error": str(e)})
            # shortcut: last save wins, fine for one person; add a version check if several people edit at once
            tmp = path.with_suffix(".tmp")
            try:
                tmp.write_text(json.dumps({"company": data["company"], "rules": data["rules"]}, indent=2, ensure_ascii=False) + "\n",
                               encoding="utf-8")
                os.replace(tmp, path)
            except OSError as e:
                return self.reply_json(500, {"error": f"the file could not be saved: {e}"})
            self.reply_json(200, {"unmatched": matches(reqs, packs), "suppliers": len(packs)})

        def log_message(self, *args) -> None:
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    try:
        server = make_server(ROOT / "company_rules.json")
    except OSError:
        raise SystemExit(f"Already open? Try http://127.0.0.1:{PORT} in your browser.")
    url = f"http://127.0.0.1:{PORT}"
    print(f"Company rules: {url}\nKeep this window open while you use the page. Close it when you're done.")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

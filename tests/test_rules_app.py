"""The rules form's server: saves good rules, refuses bad ones, ignores other websites."""
import json
import threading

import pytest
import requests

import checker
import policy
import rules_app

RULE = {"id": "C1", "name": "n", "rule": "r", "parts": ["p"], "topic_words": ["incident", "zzzz"]}
GOOD = {"company": "Bank", "rules": [RULE]}


@pytest.fixture
def app(tmp_path, monkeypatch):
    text = "The Provider shall report every incident to the Customer."  # no contract files needed
    monkeypatch.setattr(checker, "with_contracts", lambda sources: sources)
    monkeypatch.setattr(checker, "load_pack", lambda v: (checker.segment(text, "doc"), {"doc": text}))
    path = tmp_path / "rules.json"
    server = rules_app.make_server(path, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", path
    server.shutdown()
    server.server_close()


def test_save_then_reload(app):
    url, path = app
    assert requests.get(url + "/rules").json()["rules"] == []
    saved = requests.post(url + "/rules", json=GOOD)
    assert saved.status_code == 200 and saved.json()["unmatched"]["C1"] == []
    assert policy.load(path)[0] == "Bank" and requests.get(url + "/rules").json()["rules"] == [RULE]
    none = requests.post(url + "/rules", json={"company": "B", "rules": [{**RULE, "topic_words": ["zzzz"]}]}).json()
    assert len(none["unmatched"]["C1"]) == none["suppliers"] == 11


@pytest.mark.parametrize("bad", [{"company": "", "rules": [RULE]}, {"company": "B", "rules": []}, {"company": "B", "rules": {"a": 1}},
                                 {"company": "B", "rules": [{**RULE, "id": "2a"}]}, []])
def test_bad_rules_leave_the_saved_file_alone(app, bad):
    url, path = app
    requests.post(url + "/rules", json=GOOD)
    before = path.read_bytes()
    assert requests.post(url + "/rules", json=bad).status_code == 400 and path.read_bytes() == before


def test_other_websites_cannot_read_or_save(app):
    url, path = app
    assert requests.post(url + "/rules", json=GOOD, headers={"Origin": "https://evil.example"}).status_code == 403
    assert requests.post(url + "/rules", data=json.dumps(GOOD), headers={"Content-Type": "text/plain"}).status_code == 403
    assert requests.get(url + "/rules", headers={"Host": "evil.example"}).status_code == 403
    assert not path.exists()


def test_a_broken_file_is_reported(app):
    url, path = app
    path.write_text("{oops")
    r = requests.get(url + "/rules")
    assert r.status_code == 500 and "can't be read" in r.json()["error"]

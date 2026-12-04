# tests/test_hostguard.py
from fastapi.testclient import TestClient

from server.app import create_app
from server.hostguard import host_ok, origin_ok


def test_host_ok_accepts_local_names_and_ips(monkeypatch):
    monkeypatch.delenv("CHALKBOARD_ALLOWED_HOSTS", raising=False)
    for h in ["127.0.0.1:8000", "localhost:8000", "localhost", "app.localhost:8000",
              "192.168.1.20:8000", "[::1]:8000", "100.64.1.2"]:
        assert host_ok(h), h


def test_host_ok_refuses_other_names(monkeypatch):
    monkeypatch.delenv("CHALKBOARD_ALLOWED_HOSTS", raising=False)
    for h in ["evil.example:8000", "rebind.attacker.test", "", "[::1"]:
        assert not host_ok(h), h


def test_host_ok_extra_names_and_wildcard(monkeypatch):
    monkeypatch.setenv("CHALKBOARD_ALLOWED_HOSTS", "box.tailnet.ts.net, Studio")
    assert host_ok("box.tailnet.ts.net:8000")
    assert host_ok("studio:8000")
    assert not host_ok("other.example")
    monkeypatch.setenv("CHALKBOARD_ALLOWED_HOSTS", "*")
    assert host_ok("anything.example")


def test_origin_ok():
    assert origin_ok("http://127.0.0.1:8000", "127.0.0.1:8000")
    assert origin_ok("http://localhost", "localhost")
    assert not origin_ok("http://localhost:9999", "localhost")
    assert not origin_ok("https://evil.example", "127.0.0.1:8000")
    assert not origin_ok("http://127.0.0.1:9000", "127.0.0.1:8000")
    assert not origin_ok("null", "127.0.0.1:8000")
    assert not origin_ok("file://", "127.0.0.1:8000")


def _client():
    return TestClient(create_app())


def test_cross_site_post_is_refused():
    r = _client().post("/api/jobs/upload", data={"topic": "x"},
                       headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_rebinding_host_is_refused():
    r = _client().get("/api/jobs", headers={"Host": "rebind.attacker.test:8000"})
    assert r.status_code == 403


def test_same_origin_and_no_origin_pass_the_guard():
    c = _client()
    r = c.get("/api/jobs")
    assert r.status_code != 403
    r = c.get("/api/jobs", headers={"Origin": "https://evil.example"})
    assert r.status_code != 403  # reads are left to the browser's same-origin rule
    r = c.post("/api/jobs/upload", data={}, headers={"Origin": "http://testserver"})
    assert r.status_code != 403

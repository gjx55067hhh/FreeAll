import json
import threading

import httpx
import pytest

from freeall.core import config as cfgmod
from freeall.serve import make_handler, serve

http = httpx.Client(trust_env=False)  # never route localhost through a proxy


@pytest.fixture
def server():
    httpd = serve(0)
    port = httpd.server_address[1]
    httpd.RequestHandlerClass = make_handler(port, reinstall=False)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{port}"
    httpd.shutdown()


def test_get_report_embeds_token(server):
    html = http.get(server + "/").text
    assert cfgmod.load()["serve"]["token"] in html


def test_settings_write_requires_token(server):
    body = json.dumps({"time": "06:45", "channels": {"pixai": {"enabled": True}}})
    r = http.post(server + "/api/settings", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 403
    tok = cfgmod.load()["serve"]["token"]
    r = http.post(
        server + "/api/settings", content=body, headers={"X-FreeAll-Token": tok, "Origin": "https://evil.example"}
    )
    assert r.status_code == 403
    r = http.post(server + "/api/settings", content=body, headers={"X-FreeAll-Token": tok})
    assert r.status_code == 200, r.text
    assert cfgmod.load()["schedule"]["time"] == "06:45"
    r = http.post(server + "/api/settings", content=json.dumps({"time": "99:99"}), headers={"X-FreeAll-Token": tok})
    assert r.status_code == 400

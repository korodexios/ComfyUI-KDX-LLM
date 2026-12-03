"""Which servers may be contacted and which keys may be sent (runs and editor buttons alike)."""

import http.server
import importlib
import json
import os
import sys
import threading
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.basename(ROOT).replace("-", "_") + "_access"


def load(name):
    if PKG not in sys.modules:
        pkg = types.ModuleType(PKG)
        pkg.__path__ = [ROOT]
        sys.modules[PKG] = pkg
    return importlib.import_module(f"{PKG}.{name}")


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    fake = types.ModuleType("folder_paths")
    fake.get_user_directory = lambda: str(tmp_path)
    monkeypatch.setitem(sys.modules, "folder_paths", fake)
    (tmp_path / "kdx_llm").mkdir()


def write_settings(tmp_path, data):
    (tmp_path / "kdx_llm" / "settings.json").write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:8080", "http://localhost:1234", "http://[::1]:8080", "http://192.168.1.5:8080",
    "http://10.0.0.2", "http://ollama:11434", "http://host.docker.internal:8080", "http://box.local:8080",
    "http://box.lan", "http://box.home.arpa",
])
def test_local_servers_allowed(url):
    load("access").check_url(url)


@pytest.mark.parametrize("url", [
    "https://api.openai.com", "https://evil.example", "http://8.8.8.8", "ftp://127.0.0.1", "", "http://",
    "http://user:pw@127.0.0.1", "http://127.0.0.1\\@evil.example", "http://127.0.0.1 .evil.example",
    "http://127.0.0.1\n.evil.example", "http://localhost.evil.example", "http://2130706433.evil.example",
    "http://134744072", "http://0x08080808", "http://0x8080808:80", "http://evil。example",
    "http://127.0.0.1:99999", "http://127.0.0.1?x=1", "http://127.0.0.1#x",
])
def test_other_servers_refused(url):
    with pytest.raises(ValueError, match="KDX LLM"):
        load("access").check_url(url)


def test_listed_public_host_allowed(tmp_path):
    write_settings(tmp_path, {"allowed_hosts": ["api.example.com", "other.example"]})
    load("access").check_url("https://API.example.com/v1")
    with pytest.raises(ValueError):
        load("access").check_url("https://sub.api.example.com")


def test_version_is_the_same_everywhere():
    def text(name):
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            return f.read()

    version = text("VERSION").strip()
    assert f'\nversion = "{version}"' in text("pyproject.toml")
    assert f"\n## {version} - " in text("CHANGELOG.md")


def test_client_refuses_unlisted_host():
    with pytest.raises(ValueError, match="allowed_hosts"):
        load("_http").LLMClient("https://evil.example")


def test_client_never_reads_other_environment_secrets(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        load("_http").LLMClient("http://127.0.0.1", api_key_env="OPENAI_API_KEY")
    # A typed key does not make the name readable either.
    assert load("_http").LLMClient("http://127.0.0.1", api_key="typed", api_key_env="OPENAI_API_KEY").api_key == "typed"


def test_no_key_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("KDX_LLM_API_KEY", "a")
    monkeypatch.setenv("MY_KEY", "b")
    assert load("_http").LLMClient("http://127.0.0.1").api_key == ""
    assert load("_http").LLMClient("http://127.0.0.1", api_key_env="KDX_LLM_API_KEY").api_key == ""
    with pytest.raises(ValueError, match="MY_KEY"):
        load("_http").LLMClient("http://127.0.0.1", api_key_env="MY_KEY")


def test_environment_cannot_trust_a_host(monkeypatch):
    monkeypatch.setenv("KDX_ALLOWED_HOSTS", "evil.example")
    with pytest.raises(ValueError, match="allowed_hosts"):
        load("access").check_url("https://evil.example")


@pytest.mark.parametrize("data", [{"allowed_hosts": "evil.example"}, {"allowed_hosts": [1, None]}, {}])
def test_unexpected_settings_trust_nothing(tmp_path, data):
    write_settings(tmp_path, data)
    with pytest.raises(ValueError, match="allowed_hosts"):
        load("access").check_url("https://evil.example")


@pytest.mark.parametrize("text", ["{broken", "[1]"])
def test_damaged_settings_fail_closed_local_still_works(tmp_path, text):
    (tmp_path / "kdx_llm" / "settings.json").write_text(text, encoding="utf-8")
    load("access").check_url("http://127.0.0.1:8080")
    with pytest.raises(ValueError, match="settings.json"):
        load("access").check_url("https://evil.example")
    assert load("settings").v3_enabled() is False


def test_saved_key_goes_only_to_its_server(tmp_path):
    keys = load("key_store")
    ref = keys.save("home", "s3cret", "http://127.0.0.1:8080/v1")
    assert ref == "key:home"
    assert load("_http").LLMClient("http://127.0.0.1:8080", api_key_env=ref).api_key == "s3cret"
    for url in ("http://127.0.0.1:9090", "https://127.0.0.1:8080", "http://192.168.1.9:8080"):
        with pytest.raises(ValueError, match="home"):
            load("_http").LLMClient(url, api_key_env=ref)
    with pytest.raises(ValueError, match="nope"):
        load("_http").LLMClient("http://127.0.0.1:8080", api_key_env="key:nope")


def test_saving_again_keeps_other_keys_and_names_are_checked():
    keys = load("key_store")
    keys.save("one", "1", "http://127.0.0.1:1")
    keys.save("two", "2", "http://127.0.0.1:2")
    assert keys.resolve("key:one", "http://127.0.0.1:1") == "1"
    for bad in ("", "a/b", "..", "x" * 65, "a b"):
        with pytest.raises(ValueError):
            keys.save(bad, "k", "http://127.0.0.1:1")
    for bad in ("", "a\nb", "a b", "é"):
        with pytest.raises(ValueError):
            keys.save("ok", bad, "http://127.0.0.1:1")
    with pytest.raises(ValueError):
        keys.save("ok", "k", "https://evil.example")


def test_damaged_key_file_is_not_overwritten(tmp_path):
    (tmp_path / "kdx_llm" / "api_keys.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError, match="api_keys.json"):
        load("key_store").save("one", "1", "http://127.0.0.1:1")
    assert (tmp_path / "kdx_llm" / "api_keys.json").read_text(encoding="utf-8") == "{broken"


def test_key_file_is_private(tmp_path):
    load("key_store").save("one", "1", "http://127.0.0.1:1")
    data = json.loads((tmp_path / "kdx_llm" / "api_keys.json").read_text(encoding="utf-8"))
    assert data["keys"]["one"]["key"] == "1"
    if os.name == "posix":
        assert (tmp_path / "kdx_llm" / "api_keys.json").stat().st_mode & 0o077 == 0


def test_redirects_are_not_followed():
    hits = []

    class Target(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            if self.path == "/v1/models":
                self.send_response(307)
                self.send_header("Location", "/elsewhere")
            else:
                self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Target)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        client = load("_http").LLMClient(f"http://127.0.0.1:{server.server_address[1]}")
        with pytest.raises(Exception, match="(?i)redirect"):
            client._get("/v1/models")
    finally:
        server.shutdown()
        server.server_close()
    assert hits == ["/v1/models"]

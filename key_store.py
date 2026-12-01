"""API keys kept on the server, so workflows and images carry only a name (``key:<name>``).

File: ``<ComfyUI user dir>/kdx_llm/api_keys.json`` (or ``$KDX_LLM_API_KEYS_FILE``), readable by its owner only.
Every key belongs to one server (scheme, host and port) and is never sent to another one. No route returns a key.
"""

import json
import os
import re
import tempfile
import threading

from .access import origin
from .kdx_core.env import env

FILE_NAME = "api_keys.json"
PREFIX = "key:"
_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")
_lock = threading.Lock()


def store_path() -> str:
    path = env("KDX_LLM_API_KEYS_FILE")
    if path:
        return os.path.expanduser(path)
    try:
        import folder_paths
        return os.path.join(folder_paths.get_user_directory(), "kdx_llm", FILE_NAME)
    except Exception:
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), FILE_NAME)


def _read() -> dict:
    try:
        with open(store_path(), "r", encoding="utf-8") as f:
            keys = json.load(f)["keys"]
        if not isinstance(keys, dict):
            raise TypeError
        return keys
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError(f"KDX LLM: {FILE_NAME} cannot be read. Repair or delete {store_path()}.") from None


def save(name: str, key: str, url: str) -> str:
    """Keep ``key`` for the server of ``url``; returns the reference for ``api_key_env``."""
    name, key = (name or "").strip(), (key or "").strip()
    if not _NAME.fullmatch(name):
        raise ValueError("KDX LLM: a key name has 1-64 letters, digits, '_' or '-'.")
    if not key or any(ord(c) <= 32 or ord(c) >= 127 for c in key):
        raise ValueError("KDX LLM: the API key is empty or has characters a key cannot have.")
    server = origin(url)
    path = store_path()
    folder = os.path.dirname(path) or "."
    with _lock:
        keys = _read()
        keys[name] = {"key": key, "server": server}
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".api_keys-", suffix=".tmp")  # created owner-only
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "keys": keys}, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except OSError:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
    return PREFIX + name


def resolve(ref: str, url: str) -> str:
    """The saved key, only for the server it was saved for."""
    name = (ref or "").strip().removeprefix(PREFIX)
    entry = _read().get(name)
    if not isinstance(entry, dict) or not isinstance(entry.get("key"), str):
        raise ValueError(f"KDX LLM: no saved API key '{name}' on this server. Type it into api_key and use 🔑 save key.")
    if entry.get("server") != origin(url):
        raise ValueError(
            f"KDX LLM: the saved API key '{name}' belongs to another server, so it is not sent to {origin(url)}. "
            "Save it again for this server if that is what you want."
        )
    return entry["key"]

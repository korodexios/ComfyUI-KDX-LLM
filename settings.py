"""Settings edited by hand: ``<ComfyUI user dir>/kdx_llm/settings.json``.

``{"allowed_hosts": ["api.example.com"], "v3": false}``

Read-only on purpose: no node, route or workflow can change which servers are trusted. Read again on every
check, so an edit works without a restart. Anything unexpected adds nothing.
"""

import json
import os

FILE_NAME = "settings.json"


def settings_path() -> str:
    try:
        import folder_paths
        return os.path.join(folder_paths.get_user_directory(), "kdx_llm", FILE_NAME)
    except Exception:
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), FILE_NAME)


def _load() -> dict:
    path = settings_path()
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        raise ValueError(f"KDX LLM: {FILE_NAME} cannot be read. Repair or delete {path}.") from None
    return data


def allowed_hosts() -> set[str]:
    hosts = _load().get("allowed_hosts")
    if not isinstance(hosts, list):
        return set()
    return {host.strip().lower() for host in hosts if isinstance(host, str) and host.strip()}


def v3_enabled() -> bool:
    try:
        return _load().get("v3") is True
    except ValueError:
        return False  # a damaged file must not stop the package from loading

"""Which servers KDX LLM may contact and which API keys it may send.

A workflow comes with its own URL and key name, so a workflow from someone else must not be able to send
the prompt, an image or a secret of this machine to a server of its choice. ``LLMClient`` checks both here,
for runs and for the editor's buttons.

* Servers: this machine and the local network; anything else only when listed in ``allowed_hosts``
  of the settings file (``settings.py``).
* Keys: only a typed one or a saved one. Environment variables are not read.
* Saved keys (``key:<name>``, see ``key_store``): only to the server they were saved for.
"""

import ipaddress
import re
from urllib.parse import urlsplit

from .settings import allowed_hosts, settings_path

DEFAULT_KEY_ENV = ""
#: The old default, still stored in saved workflows. It means "no key".
LEGACY_KEY_ENV = "KDX_LLM_API_KEY"
#: Name endings that are never public internet names.
LOCAL_SUFFIXES = (".localhost", ".local", ".lan", ".internal", ".home.arpa")
_HOST_NAME = re.compile(r"[a-z0-9_]([a-z0-9_-]*[a-z0-9_])?(\.[a-z0-9_]([a-z0-9_-]*[a-z0-9_])?)*")
_NUMBER = re.compile(r"(0x[0-9a-f]*|[0-9]+)")


def _is_local(host: str) -> bool:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        address = getattr(address, "ipv4_mapped", None) or address
        return address.is_private or address.is_loopback or address.is_link_local
    if not _HOST_NAME.fullmatch(host):
        return False
    if "." not in host:  # a machine or container on this network; a bare number is an IP in disguise
        return not _NUMBER.fullmatch(host)
    return host.endswith(LOCAL_SUFFIXES)


def _split(url: str):
    """``(scheme, host, port)``; refuses anything two URL parsers could read differently."""
    text = url if isinstance(url, str) else ""
    bad = "KDX LLM: the server URL must look like http://host:port or http://host:port/v1."
    if not text or "\\" in text or any(ord(c) <= 32 or ord(c) >= 127 for c in text):
        raise ValueError(bad)
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        raise ValueError(bad) from None
    if parts.scheme not in ("http", "https") or not parts.hostname or "@" in parts.netloc:
        raise ValueError(bad)
    if parts.query or parts.fragment:
        raise ValueError(bad)
    return parts.scheme, parts.hostname.lower(), port or (443 if parts.scheme == "https" else 80)


def check_url(url: str) -> None:
    """Raise ``ValueError`` unless this server may be contacted."""
    _scheme, host, _port = _split(url)
    if not _is_local(host) and host not in allowed_hosts():
        raise ValueError(
            f"KDX LLM: the server '{host}' is not on your local network. If you trust it, add it to \"allowed_hosts\" "
            f'in {settings_path()}, for example {{"allowed_hosts": ["{host}"]}}.'
        )


def origin(url: str) -> str:
    """``scheme://host:port`` of a checked URL."""
    check_url(url)
    scheme, host, port = _split(url)
    return f"{scheme}://[{host}]:{port}" if ":" in host else f"{scheme}://{host}:{port}"


def check_key_ref(name: str) -> str:
    """``key:<name>``, or an empty string for "no key". Anything else is refused."""
    name = (name or "").strip()
    if name in ("", LEGACY_KEY_ENV):
        return ""
    if name.startswith("key:"):
        return name
    raise ValueError(
        f"KDX LLM: api_key_env '{name}' is not supported: environment variables are no longer read. "
        "Type the key into api_key and use 🔑 save key on server on the Client node."
    )


def resolve_key(url: str, api_key: str = "", key_env: str = DEFAULT_KEY_ENV) -> str:
    """The key to send to ``url``: the typed one or a saved one (``key:<name>``), else none."""
    from . import key_store

    check_url(url)
    if api_key:
        return api_key
    ref = check_key_ref(key_env)
    return key_store.resolve(ref, url) if ref else ""

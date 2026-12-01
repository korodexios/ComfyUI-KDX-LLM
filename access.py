"""Which servers KDX LLM may contact and which API keys it may send.

A workflow comes with its own URL and key name, so a workflow from someone else must not be able to send
the prompt, an image or a secret of this machine to a server of its choice. ``LLMClient`` checks both here,
for runs and for the editor's buttons.

* Servers: this machine and the local network; anything else only when listed in ``KDX_ALLOWED_HOSTS``.
* Keys from the environment: ``KDX_LLM_API_KEY`` and the names listed in ``KDX_ALLOWED_KEY_ENVS``.
* Saved keys (``key:<name>``, see ``key_store``): only to the server they were saved for.
"""

import ipaddress
import re
from urllib.parse import urlsplit

from .kdx_core.env import env

DEFAULT_KEY_ENV = "KDX_LLM_API_KEY"
#: Name endings that are never public internet names.
LOCAL_SUFFIXES = (".localhost", ".local", ".lan", ".internal", ".home.arpa")
_HOST_NAME = re.compile(r"[a-z0-9_]([a-z0-9_-]*[a-z0-9_])?(\.[a-z0-9_]([a-z0-9_-]*[a-z0-9_])?)*")
_NUMBER = re.compile(r"(0x[0-9a-f]*|[0-9]+)")


def _listed(name: str) -> set[str]:
    return {part.strip() for part in env(name).split(",") if part.strip()}


def allowed_hosts() -> set[str]:
    return {host.lower() for host in _listed("KDX_ALLOWED_HOSTS")}


def allowed_key_envs() -> set[str]:
    return _listed("KDX_ALLOWED_KEY_ENVS") | {DEFAULT_KEY_ENV}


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
    if host not in allowed_hosts() and not _is_local(host):
        raise ValueError(
            f"KDX LLM: the server '{host}' is not on your local network. If you trust it, start ComfyUI with the "
            f"environment variable KDX_ALLOWED_HOSTS={host} (several: separated by commas)."
        )


def origin(url: str) -> str:
    """``scheme://host:port`` of a checked URL."""
    check_url(url)
    scheme, host, port = _split(url)
    return f"{scheme}://[{host}]:{port}" if ":" in host else f"{scheme}://{host}:{port}"


def check_key_env(name: str) -> str:
    """The environment variable a key may be read from (empty = the default one)."""
    name = (name or "").strip() or DEFAULT_KEY_ENV
    if name not in allowed_key_envs():
        raise ValueError(
            f"KDX LLM: api_key_env '{name}' is not allowed. Use KDX_LLM_API_KEY, a saved key (🔑 save key on the "
            "Client node), or start ComfyUI with the variable's name in KDX_ALLOWED_KEY_ENVS."
        )
    return name


def resolve_key(url: str, api_key: str = "", key_env: str = DEFAULT_KEY_ENV) -> str:
    """The key to send to ``url``: the typed one, a saved one (``key:<name>``) or an allowed variable."""
    from . import key_store

    check_url(url)
    if api_key:
        return api_key
    if (key_env or "").strip().startswith(key_store.PREFIX):
        return key_store.resolve(key_env, url)
    return env(check_key_env(key_env))

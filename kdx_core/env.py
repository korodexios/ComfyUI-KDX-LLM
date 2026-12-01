"""The one place where KDX LLM reads environment variables (all of them are optional settings)."""

import os


def env(name: str, default: str = "") -> str:
    """The stripped value of an environment variable."""
    return os.environ.get(name, default).strip()

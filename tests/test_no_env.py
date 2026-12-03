"""The shipped package takes no settings and no keys from environment variables."""
import pathlib
import re

PACK = pathlib.Path(__file__).resolve().parents[1]


def test_package_does_not_read_the_environment():
    sources = [p for p in PACK.rglob("*.py") if not {"tests", "tools_dev", ".venv", "dev"} & set(p.relative_to(PACK).parts)]
    pattern = re.compile(r"\benviron\b|\bgetenv\b|expandvars")
    assert [p.name for p in sources if pattern.search(p.read_text(encoding="utf-8"))] == []

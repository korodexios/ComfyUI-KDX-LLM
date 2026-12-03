"""Persistent named system prompts — one text file per prompt.

Folder: ``<ComfyUI user dir>/kdx_llm/system_prompts/``.

* ``<name>.md`` (or ``<name>.txt``) holds the prompt text exactly as written. Any text and any
  characters are allowed; nothing is parsed, so a prompt cannot break the store or other prompts.
* The file name (without extension) is the profile name shown in the nodes and in KDX Wildcard Studio.
* Optional one-line descriptions live in ``.descriptions.json``. If that file is damaged, only the
  descriptions are lost; the prompts keep working.
* Files are read on every access, so prompts added or edited in a text editor are used at once.
"""

import json
import logging
import os
import re
import threading

DIR_NAME = "system_prompts"
EXTENSIONS = (".md", ".txt")
DESCRIPTIONS = ".descriptions.json"

log = logging.getLogger("KDX-LLM")
_lock = threading.RLock()
_BAD_NAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


# ---------------------------------------------------------------------------- locations


def _user_base():
    try:
        import folder_paths
        return os.path.join(folder_paths.get_user_directory(), "kdx_llm")
    except Exception:
        return os.path.dirname(os.path.abspath(__file__))


def store_dir():
    return os.path.join(_user_base(), DIR_NAME)


def store_path():
    """Kept for callers that show where prompts live; it is now a folder."""
    return store_dir()


# ---------------------------------------------------------------------------- helpers


def safe_name(name):
    """Profile name usable as a file name: no path separators or reserved characters."""
    name = _BAD_NAME_CHARS.sub("_", (name or "").strip()).strip(" .")
    return name


def _files():
    """``{name: path}``; ``.md`` wins over ``.txt``; hidden files are ignored."""
    folder = store_dir()
    found = {}
    try:
        entries = sorted(os.listdir(folder))
    except OSError:
        return found
    for fn in entries:
        if fn.startswith("."):
            continue
        stem, ext = os.path.splitext(fn)
        if ext.lower() not in EXTENSIONS or not stem:
            continue
        path = os.path.join(folder, fn)
        if not os.path.isfile(path):
            continue
        if stem in found and found[stem].lower().endswith(".md"):
            continue
        found[stem] = path
    return found


def _read_text(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        return f.read()


def _write_atomic(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def _descriptions():
    try:
        with open(os.path.join(store_dir(), DESCRIPTIONS), "r", encoding="utf-8") as f:
            data = json.load(f)
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_descriptions(desc):
    try:
        _write_atomic(os.path.join(store_dir(), DESCRIPTIONS),
                      json.dumps(desc, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    except OSError as e:  # descriptions are optional
        log.warning("[KDX LLM] could not write prompt descriptions: %s", e)


# ---------------------------------------------------------------------------- public API (unchanged)


def mtime():
    """Changes when a prompt file is added, removed or edited (cache key for the Chat node)."""
    folder = store_dir()
    stamps = []
    for path in [folder, os.path.join(folder, DESCRIPTIONS), *_files().values()]:
        try:
            stamps.append(os.path.getmtime(path))
        except OSError:
            pass
    return max(stamps) if stamps else 0.0


def names():
    return sorted(_files())


def get(name):
    """``{"prompt", "description"}`` or ``{}`` when the profile does not exist."""
    path = _files().get((name or "").strip())
    if not path:
        return {}
    try:
        text = _read_text(path)
    except OSError:
        return {}
    return {"prompt": text, "description": _descriptions().get(name.strip(), "")}


def save(name, prompt, description=""):
    name = safe_name(name)
    if not name:
        return False
    with _lock:
        try:
            current = _files().get(name)
            path = current or os.path.join(store_dir(), name + ".md")
            _write_atomic(path, prompt or "")
        except OSError as e:
            log.warning("[KDX LLM] could not save system prompt %r: %s", name, e)
            return False
        desc = _descriptions()
        if (description or "") != desc.get(name, ""):
            if description:
                desc[name] = description
            else:
                desc.pop(name, None)
            _write_descriptions(desc)
        return True


def delete(name):
    name = (name or "").strip()
    with _lock:
        if not _files().get(name):
            return False
        try:  # both name.md and name.txt, so a .txt does not reappear after deleting the .md
            for ext in EXTENSIONS:
                path = os.path.join(store_dir(), name + ext)
                if os.path.isfile(path):
                    os.remove(path)
        except OSError:
            return False
        desc = _descriptions()
        if desc.pop(name, None) is not None:
            _write_descriptions(desc)
        return True

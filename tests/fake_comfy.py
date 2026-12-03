"""Stand-in for ComfyUI's ``folder_paths``: the pack keeps its files in ``<user dir>/kdx_llm/``."""
import os
import sys
import types


def use_user_directory(path):
    """Make ``path`` the user directory; returns a function that restores the previous state."""
    previous = sys.modules.get("folder_paths")
    fake = types.ModuleType("folder_paths")
    fake.get_user_directory = lambda: str(path)
    sys.modules["folder_paths"] = fake
    os.makedirs(os.path.join(str(path), "kdx_llm"), exist_ok=True)

    def restore():
        if previous is None:
            sys.modules.pop("folder_paths", None)
        else:
            sys.modules["folder_paths"] = previous

    return restore

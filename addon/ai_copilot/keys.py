# SPDX-License-Identifier: GPL-3.0-or-later
"""API keys: in memory, and only if the user opts in, in a file private to this user."""
import json
import os


def load(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return {k: v for k, v in data.items() if isinstance(v, str)}
    except (OSError, ValueError, AttributeError):
        return {}


def save(path, keys):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        os.chmod(path, 0o600)
        json.dump(keys, handle)


def delete(path):
    try:
        os.remove(path)
    except FileNotFoundError:
        pass

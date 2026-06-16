"""Discovery of SPEC.md scopes within a repository."""

from __future__ import annotations

import os
from pathlib import Path

from .models import SPEC_FILENAME, STATE_FILENAME, Scope

# Directories never considered part of any scope.
DEFAULT_IGNORES = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".tox",
    ".idea",
    ".vscode",
}


def find_scopes(root: str | Path) -> list[Scope]:
    """Find every directory under ``root`` containing a SPEC.md.

    Returns scopes sorted shallowest-first, so the repo-level scope (if any)
    comes before nested, more detailed scopes.
    """
    root = Path(root).resolve()
    scopes: list[Scope] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames if d not in DEFAULT_IGNORES and not d.startswith(".")
        ]
        if SPEC_FILENAME in filenames:
            scopes.append(Scope(Path(dirpath)))
    scopes.sort(key=lambda s: (len(s.directory.parts), str(s.directory)))
    return scopes


def scope_for_path(path: str | Path, root: str | Path) -> Scope | None:
    """The nearest enclosing scope for ``path``, searching up toward ``root``.

    Returns None if no ancestor directory (up to and including root) has a
    SPEC.md.
    """
    root = Path(root).resolve()
    current = Path(path).resolve()
    if current.is_file():
        current = current.parent
    while True:
        if (current / SPEC_FILENAME).is_file():
            return Scope(current)
        if current == root or current.parent == current:
            return None
        current = current.parent


def scope_files(scope: Scope, all_scopes: list[Scope] | None = None) -> list[Path]:
    """All files owned by ``scope``.

    A scope owns its subtree except subtrees belonging to nested scopes
    (those have their own SPEC.md and manage their own state). State files
    and ignored directories are excluded; the scope's own SPEC.md is
    included, since spec edits are exactly the kind of change that should
    trigger reconciliation.
    """
    if all_scopes is None:
        all_scopes = find_scopes(scope.directory)
    nested = {
        s.directory
        for s in all_scopes
        if s.directory != scope.directory
        and scope.directory in s.directory.parents
    }
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(scope.directory):
        d = Path(dirpath)
        dirnames[:] = [
            n
            for n in dirnames
            if n not in DEFAULT_IGNORES
            and not n.startswith(".")
            and (d / n) not in nested
        ]
        for name in filenames:
            if name == STATE_FILENAME or name.startswith("."):
                continue
            files.append(d / name)
    return sorted(files)

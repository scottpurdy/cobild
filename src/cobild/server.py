"""MCP server exposing the CoBILD process and reconciliation operations.

Run with ``cobild-mcp`` (stdio transport). The server gives agents the
process guide (brainstorming → spec → reconcile) and tools wrapping the
core library functions.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .models import Scope
from .process import PROCESS_GUIDE
from .reconcile import (
    apply_reconciliation,
    check_repo,
    check_staleness,
    prepare_reconciliation,
)
from .scopes import find_scopes, scope_for_path
from .state import StateValidationError

mcp = FastMCP(
    "cobild",
    instructions=(
        "CoBILD spec-driven development server. Before implementing anything, "
        "call cobild_process and follow it: brainstorm with the user, capture "
        "the result in SPEC.md, implement, then reconcile the .state.yaml "
        "state documents with the cobild_* tools."
    ),
)


def _scope(directory: str) -> Scope:
    d = Path(directory).resolve()
    scope = Scope(d)
    if not scope.spec_path.is_file():
        nearest = scope_for_path(d, d.anchor)
        hint = f" Nearest enclosing scope: {nearest.directory}." if nearest else ""
        raise ValueError(f"{d} has no SPEC.md, so it is not a CoBILD scope.{hint}")
    return scope


@mcp.tool()
def cobild_process() -> str:
    """The CoBILD process guide. Call this FIRST, before starting any feature
    work, to understand the brainstorming phase, how SPEC.md files are
    organized into scopes, and how to maintain the .state.yaml state
    documents."""
    return PROCESS_GUIDE


@mcp.tool()
def cobild_list_scopes(root: str) -> str:
    """List every CoBILD scope (directory containing a SPEC.md) under root,
    with whether each has a state document yet."""
    scopes = find_scopes(root)
    return json.dumps(
        [
            {
                "directory": str(s.directory),
                "spec": str(s.spec_path),
                "has_state": s.state_path.is_file(),
            }
            for s in scopes
        ],
        indent=2,
    )


@mcp.tool()
def cobild_check_repo(root: str) -> str:
    """Check every scope under root for staleness. Returns, per scope,
    whether its .state.yaml is out of date relative to file changes and the
    spec, with reasons and the changed files. Run this after any edit to
    code or a SPEC.md."""
    return json.dumps([r.to_dict() for r in check_repo(root)], indent=2)


@mcp.tool()
def cobild_check_staleness(directory: str) -> str:
    """Check one scope (a directory with a SPEC.md) for staleness: is its
    .state.yaml older than the most recent file changes, or out of sync with
    SPEC.md content?"""
    return json.dumps(check_staleness(_scope(directory)).to_dict(), indent=2)


@mcp.tool()
def cobild_prepare_reconciliation(directory: str) -> str:
    """Start reconciling a stale scope. Returns the SPEC.md text, the
    previous state document, staleness details, and capped contents for files
    changed since the state document was written. Compare the changed files
    against the spec (reusing previous conclusions for unchanged parts), then
    submit the updated state via cobild_apply_reconciliation."""
    return json.dumps(prepare_reconciliation(_scope(directory)), indent=2)


@mcp.tool()
def cobild_apply_reconciliation(directory: str, state: dict[str, Any]) -> str:
    """Finish reconciling a scope by writing its updated state document.

    `state` must contain:
      summary: str — where the implementation stands relative to the spec.
      components: list of {name, status, spec_section?, files?, notes?}
        with status in implemented|partial|missing|drifted|extra.
      drift: list of {kind, description, paths?} with kind in
        missing|incomplete|divergent|undocumented|stale-spec. Empty when the
        implementation fully matches the spec.

    The spec digest and timestamp are stamped automatically."""
    scope = _scope(directory)
    try:
        path = apply_reconciliation(scope, state)
    except StateValidationError as e:
        return json.dumps({"ok": False, "error": str(e)})
    return json.dumps({"ok": True, "state_path": str(path)})


@mcp.tool()
def cobild_init_scope(directory: str, spec_text: str) -> str:
    """Create a new scope by writing a SPEC.md in the given directory. Use
    this at the end of a brainstorming session to capture the agreed spec
    (or to add a more detailed sub-scope). Fails if a SPEC.md already exists
    there — edit the file directly instead."""
    d = Path(directory).resolve()
    scope = Scope(d)
    if scope.spec_path.is_file():
        return json.dumps(
            {"ok": False, "error": f"{scope.spec_path} already exists; edit it directly"}
        )
    d.mkdir(parents=True, exist_ok=True)
    scope.spec_path.write_text(spec_text)
    return json.dumps({"ok": True, "spec_path": str(scope.spec_path)})


@mcp.prompt()
def brainstorm(topic: str = "") -> str:
    """Kick off a CoBILD brainstorming session for a feature or project."""
    return (
        f"Let's brainstorm{f' about: {topic}' if topic else ''}. Follow the "
        "CoBILD process (call the cobild_process tool if you haven't read it "
        "this session): ask me clarifying questions one topic at a time, "
        "propose alternatives with trade-offs, and do not write any "
        "implementation code yet. When we converge, capture the result in "
        "SPEC.md and confirm it with me before implementing."
    )


def main() -> None:
    """Entry point for the ``cobild-mcp`` console script (stdio transport)."""
    mcp.run()


if __name__ == "__main__":
    main()

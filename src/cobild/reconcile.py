"""Staleness detection and the reconciliation lifecycle.

The mechanical half of reconciliation lives here: deciding *whether* a
scope's state document is out of date and assembling everything an agent
needs to refresh it. The judgment half — reading the changed code against
the spec and deciding what's implemented, missing, or drifted — is done by
the agent, which then hands its conclusions back to :func:`apply_reconciliation`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import Scope, StateDocument
from .scopes import find_scopes, scope_files
from .state import load_state, spec_digest, state_from_dict, write_state

DEFAULT_MAX_FILE_BYTES = 100_000


@dataclass
class StalenessReport:
    """Why (or whether) a scope needs reconciliation."""

    scope_dir: str
    stale: bool
    reasons: list[str] = field(default_factory=list)
    changed_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "scope": self.scope_dir,
            "stale": self.stale,
            "reasons": list(self.reasons),
            "changed_files": list(self.changed_files),
        }


def changed_files_since_state(
    scope: Scope, all_scopes: list[Scope] | None = None
) -> list[Path]:
    """Files in the scope modified after the state file was last written.

    With no state file, every file in the scope counts as changed.
    """
    files = scope_files(scope, all_scopes)
    if not scope.state_path.is_file():
        return files
    state_mtime = scope.state_path.stat().st_mtime
    return [f for f in files if f.stat().st_mtime > state_mtime]


def check_staleness(
    scope: Scope, all_scopes: list[Scope] | None = None
) -> StalenessReport:
    """Determine whether the scope's state document needs reconciliation.

    Stale when the state file is missing, when any owned file (including
    SPEC.md) is newer than the state file, or when the spec content no
    longer matches the digest recorded at the last reconciliation.
    """
    report = StalenessReport(scope_dir=str(scope.directory), stale=False)
    if not scope.spec_path.is_file():
        report.stale = False
        report.reasons.append("no SPEC.md in this directory")
        return report

    if not scope.state_path.is_file():
        report.stale = True
        report.reasons.append("no .state.yaml yet — never reconciled")
        report.changed_files = [str(f) for f in scope_files(scope, all_scopes)]
        return report

    changed = changed_files_since_state(scope, all_scopes)
    if changed:
        report.stale = True
        report.changed_files = [str(f) for f in changed]
        report.reasons.append(
            f"{len(changed)} file(s) modified after .state.yaml was written"
        )

    state = load_state(scope)
    if state is not None and state.spec_digest != spec_digest(scope):
        report.stale = True
        if "SPEC.md changed since last reconciliation" not in report.reasons:
            report.reasons.append("SPEC.md changed since last reconciliation")

    return report


def check_repo(root: str | Path) -> list[StalenessReport]:
    """Staleness reports for every scope in the repo, shallowest first."""
    scopes = find_scopes(root)
    return [check_staleness(s, scopes) for s in scopes]


def _changed_file_context(
    scope: Scope, path: Path, max_file_bytes: int
) -> dict[str, Any]:
    raw = path.read_bytes()
    truncated = len(raw) > max_file_bytes
    content = raw[:max_file_bytes].decode("utf-8", errors="replace")
    return {
        "path": str(path),
        "relative_path": path.relative_to(scope.directory).as_posix(),
        "content": content,
        "truncated": truncated,
    }


def prepare_reconciliation(
    scope: Scope, max_file_bytes: int = DEFAULT_MAX_FILE_BYTES
) -> dict[str, Any]:
    """Bundle everything an agent needs to reconcile a scope.

    Returns the spec text, the previous state (if any), the staleness report,
    and capped content for changed files. The agent compares that context
    against the spec and submits an updated state via
    :func:`apply_reconciliation`.
    """
    report = check_staleness(scope)
    prior = load_state(scope)
    changed_paths = [Path(p) for p in report.changed_files if Path(p).is_file()]
    return {
        "scope": str(scope.directory),
        "spec_path": str(scope.spec_path),
        "spec_text": scope.spec_path.read_text() if scope.spec_path.is_file() else "",
        "previous_state": prior.to_dict() if prior else None,
        "staleness": report.to_dict(),
        "changed_file_contents": [
            _changed_file_context(scope, path, max_file_bytes)
            for path in changed_paths
        ],
    }


def apply_reconciliation(scope: Scope, state: StateDocument | dict[str, Any]) -> Path:
    """Validate the agent-produced state and write it as the scope's .state.yaml.

    Accepts either a StateDocument or a plain mapping (e.g. parsed from an
    MCP tool argument). The spec digest and timestamp are stamped at write
    time, marking the scope reconciled as of now.
    """
    if not scope.spec_path.is_file():
        raise FileNotFoundError(f"no SPEC.md in {scope.directory}")
    if isinstance(state, dict):
        state = state_from_dict(state)
    return write_state(scope, state)

"""Data models for CoBILD state tracking.

The central artifact is the *state document* (``.state.yaml``), an
agent-managed record of how the actual implementation in a scope relates to
its ``SPEC.md``. It plays the role React's virtual DOM plays for the real
DOM: a cheap-to-read intermediate representation that lets the expensive
reconciliation (agent reasoning over code) run only when something changed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

STATE_FILENAME = ".state.yaml"
SPEC_FILENAME = "SPEC.md"
STATE_SCHEMA_VERSION = 1

# Component / drift status values an agent may record.
COMPONENT_STATUSES = ("implemented", "partial", "missing", "drifted", "extra")
DRIFT_KINDS = ("missing", "incomplete", "divergent", "undocumented", "stale-spec")


@dataclass
class Scope:
    """A directory governed by a SPEC.md.

    A repo typically has a top-level scope and may have nested scopes whose
    SPEC.md files go into more detail. A scope covers its subtree *except*
    subtrees owned by nested scopes.
    """

    directory: str | Path

    def __post_init__(self) -> None:
        self.directory = Path(self.directory).resolve()

    @property
    def spec_path(self) -> Path:
        return self.directory / SPEC_FILENAME

    @property
    def state_path(self) -> Path:
        return self.directory / STATE_FILENAME


@dataclass
class Component:
    """One spec-described unit of functionality and its implementation status."""

    name: str
    status: str
    spec_section: str | None = None
    files: list[str] = field(default_factory=list)
    notes: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"name": self.name, "status": self.status}
        if self.spec_section:
            d["spec_section"] = self.spec_section
        if self.files:
            d["files"] = list(self.files)
        if self.notes:
            d["notes"] = self.notes
        return d


@dataclass
class Drift:
    """A specific difference between the spec and the implementation."""

    kind: str
    description: str
    paths: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"kind": self.kind, "description": self.description}
        if self.paths:
            d["paths"] = list(self.paths)
        return d


@dataclass
class StateDocument:
    """Parsed form of a ``.state.yaml`` file."""

    spec_digest: str
    reconciled_at: str
    summary: str = ""
    components: list[Component] = field(default_factory=list)
    drift: list[Drift] = field(default_factory=list)
    version: int = STATE_SCHEMA_VERSION

    @property
    def in_sync(self) -> bool:
        """True when the agent recorded no spec/implementation differences."""
        return not self.drift and all(
            c.status == "implemented" for c in self.components
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "cobild_version": self.version,
            "spec_digest": self.spec_digest,
            "reconciled_at": self.reconciled_at,
            "summary": self.summary,
            "components": [c.to_dict() for c in self.components],
            "drift": [d.to_dict() for d in self.drift],
        }

"""Reading, validating, and writing ``.state.yaml`` documents."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from .models import (
    COMPONENT_STATUSES,
    DRIFT_KINDS,
    STATE_SCHEMA_VERSION,
    Component,
    Drift,
    Scope,
    StateDocument,
)


class StateValidationError(ValueError):
    """Raised when a state document does not conform to the schema."""


def spec_digest(scope: Scope) -> str:
    """sha256 of the scope's SPEC.md content, prefixed for clarity."""
    return "sha256:" + hashlib.sha256(scope.spec_path.read_bytes()).hexdigest()


def load_state(scope: Scope) -> StateDocument | None:
    """Parse the scope's .state.yaml, or None if it doesn't exist yet."""
    if not scope.state_path.is_file():
        return None
    raw = yaml.safe_load(scope.state_path.read_text()) or {}
    return state_from_dict(raw)


def state_from_dict(raw: dict[str, Any]) -> StateDocument:
    """Build and validate a StateDocument from a plain mapping."""
    if not isinstance(raw, dict):
        raise StateValidationError("state document must be a mapping")

    components: list[Component] = []
    for i, c in enumerate(raw.get("components") or []):
        if not isinstance(c, dict) or "name" not in c or "status" not in c:
            raise StateValidationError(
                f"components[{i}] must be a mapping with 'name' and 'status'"
            )
        if c["status"] not in COMPONENT_STATUSES:
            raise StateValidationError(
                f"components[{i}].status must be one of {COMPONENT_STATUSES}, "
                f"got {c['status']!r}"
            )
        components.append(
            Component(
                name=str(c["name"]),
                status=c["status"],
                spec_section=c.get("spec_section"),
                files=[str(f) for f in c.get("files") or []],
                notes=c.get("notes"),
            )
        )

    drift: list[Drift] = []
    for i, d in enumerate(raw.get("drift") or []):
        if not isinstance(d, dict) or "kind" not in d or "description" not in d:
            raise StateValidationError(
                f"drift[{i}] must be a mapping with 'kind' and 'description'"
            )
        if d["kind"] not in DRIFT_KINDS:
            raise StateValidationError(
                f"drift[{i}].kind must be one of {DRIFT_KINDS}, got {d['kind']!r}"
            )
        drift.append(
            Drift(
                kind=d["kind"],
                description=str(d["description"]),
                paths=[str(p) for p in d.get("paths") or []],
            )
        )

    return StateDocument(
        spec_digest=str(raw.get("spec_digest", "")),
        reconciled_at=str(raw.get("reconciled_at", "")),
        summary=str(raw.get("summary", "")),
        components=components,
        drift=drift,
        version=int(raw.get("cobild_version", STATE_SCHEMA_VERSION)),
    )


def write_state(scope: Scope, state: StateDocument) -> Path:
    """Stamp the state with the current spec digest and timestamp, then write it.

    The digest and timestamp are always recomputed at write time so the
    staleness check stays trustworthy regardless of what the agent supplied.
    """
    state.spec_digest = spec_digest(scope)
    state.reconciled_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state.version = STATE_SCHEMA_VERSION
    text = yaml.safe_dump(state.to_dict(), sort_keys=False, allow_unicode=True)
    scope.state_path.write_text(text)
    return scope.state_path

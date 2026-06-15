"""CoBILD — Collaborative Brainstorming and LLM Development.

Spec-driven development with a brainstorming phase and an agent-managed
state document (.state.yaml) that tracks the difference between SPEC.md and
the actual implementation, the way React's virtual DOM tracks the real DOM.
"""

from .models import (
    Component,
    Drift,
    Scope,
    StateDocument,
    SPEC_FILENAME,
    STATE_FILENAME,
)
from .reconcile import (
    StalenessReport,
    apply_reconciliation,
    changed_files_since_state,
    check_repo,
    check_staleness,
    prepare_reconciliation,
)
from .scopes import find_scopes, scope_files, scope_for_path
from .state import (
    StateValidationError,
    load_state,
    spec_digest,
    state_from_dict,
    write_state,
)

__all__ = [
    "SPEC_FILENAME",
    "STATE_FILENAME",
    "Component",
    "Drift",
    "Scope",
    "StalenessReport",
    "StateDocument",
    "StateValidationError",
    "apply_reconciliation",
    "changed_files_since_state",
    "check_repo",
    "check_staleness",
    "find_scopes",
    "load_state",
    "prepare_reconciliation",
    "scope_files",
    "scope_for_path",
    "spec_digest",
    "state_from_dict",
    "write_state",
]

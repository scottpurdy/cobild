"""Tests for the CoBILD core library."""

import os
import time
from pathlib import Path

import pytest

from cobild import (
    Scope,
    StateDocument,
    StateValidationError,
    apply_reconciliation,
    check_repo,
    check_staleness,
    find_scopes,
    load_state,
    prepare_reconciliation,
    scope_files,
    scope_for_path,
    state_from_dict,
)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repo with a top-level scope and a nested, more detailed scope."""
    (tmp_path / "SPEC.md").write_text("# Top spec\nA widget service.\n")
    (tmp_path / "main.py").write_text("print('widget')\n")
    sub = tmp_path / "api"
    sub.mkdir()
    (sub / "SPEC.md").write_text("# API spec\nDetailed API behavior.\n")
    (sub / "routes.py").write_text("ROUTES = []\n")
    (tmp_path / ".git").mkdir()  # should be ignored
    (tmp_path / ".git" / "junk").write_text("x")
    return tmp_path


def bump_mtime(path: Path) -> None:
    """Make a file strictly newer than anything written so far."""
    future = time.time() + 10
    os.utime(path, (future, future))


def minimal_state() -> dict:
    return {
        "summary": "Everything matches.",
        "components": [
            {"name": "widget", "status": "implemented", "files": ["main.py"]}
        ],
        "drift": [],
    }


class TestScopes:
    def test_scope_accepts_string_directory(self, repo: Path):
        scope = Scope(str(repo))
        assert scope.spec_path == repo / "SPEC.md"
        assert scope.state_path == repo / "STATE.yaml"

    def test_find_scopes_shallowest_first(self, repo: Path):
        scopes = find_scopes(repo)
        assert [s.directory for s in scopes] == [repo, repo / "api"]

    def test_scope_for_path_finds_nearest(self, repo: Path):
        assert scope_for_path(repo / "api" / "routes.py", repo).directory == repo / "api"
        assert scope_for_path(repo / "main.py", repo).directory == repo

    def test_scope_for_path_none_outside(self, tmp_path: Path):
        (tmp_path / "f.py").write_text("")
        assert scope_for_path(tmp_path / "f.py", tmp_path) is None

    def test_scope_files_excludes_nested_scopes_and_dotdirs(self, repo: Path):
        (repo / "STATE.yaml").write_text("summary: ignored\n")
        files = scope_files(Scope(repo))
        names = {f.relative_to(repo).as_posix() for f in files}
        assert names == {"SPEC.md", "main.py"}


class TestStaleness:
    def test_unreconciled_scope_is_stale(self, repo: Path):
        report = check_staleness(Scope(repo))
        assert report.stale
        assert "never reconciled" in report.reasons[0]
        assert set(report.changed_files) == {
            str(repo / "SPEC.md"),
            str(repo / "main.py"),
        }

    def test_fresh_after_reconciliation(self, repo: Path):
        scope = Scope(repo)
        apply_reconciliation(scope, minimal_state())
        bump_mtime(scope.state_path)
        assert not check_staleness(scope).stale

    def test_code_change_makes_stale(self, repo: Path):
        scope = Scope(repo)
        apply_reconciliation(scope, minimal_state())
        bump_mtime(repo / "main.py")
        report = check_staleness(scope)
        assert report.stale
        assert report.changed_files == [str(repo / "main.py")]

    def test_spec_content_change_makes_stale_even_with_old_mtime(self, repo: Path):
        scope = Scope(repo)
        apply_reconciliation(scope, minimal_state())
        spec = repo / "SPEC.md"
        spec.write_text("# Top spec\nNow with gadgets.\n")
        os.utime(spec, (0, 0))  # older than STATE.yaml; digest still catches it
        bump_mtime(scope.state_path)
        report = check_staleness(scope)
        assert report.stale
        assert "SPEC.md changed" in " ".join(report.reasons)

    def test_nested_change_does_not_stale_parent(self, repo: Path):
        top, api = Scope(repo), Scope(repo / "api")
        apply_reconciliation(top, minimal_state())
        apply_reconciliation(api, minimal_state())
        bump_mtime(top.state_path)
        bump_mtime(api.state_path)
        os.utime(repo / "api" / "routes.py", (time.time() + 20,) * 2)
        reports = {r.scope_dir: r.stale for r in check_repo(repo)}
        assert reports == {str(repo): False, str(repo / "api"): True}


class TestReconciliation:
    def test_prepare_bundles_context(self, repo: Path):
        bundle = prepare_reconciliation(Scope(repo))
        assert "widget service" in bundle["spec_text"]
        assert bundle["previous_state"] is None
        assert bundle["staleness"]["stale"]
        changed = {
            f["relative_path"]: f["content"] for f in bundle["changed_file_contents"]
        }
        assert changed["main.py"] == "print('widget')\n"
        assert changed["SPEC.md"] == "# Top spec\nA widget service.\n"

    def test_prepare_caps_large_changed_files(self, repo: Path):
        (repo / "main.py").write_text("abcdef")
        bundle = prepare_reconciliation(Scope(repo), max_file_bytes=3)
        main = next(
            f for f in bundle["changed_file_contents"] if f["relative_path"] == "main.py"
        )
        assert main["content"] == "abc"
        assert main["truncated"]

    def test_apply_stamps_digest_and_roundtrips(self, repo: Path):
        scope = Scope(repo)
        path = apply_reconciliation(scope, minimal_state())
        assert path == scope.state_path
        state = load_state(scope)
        assert state.spec_digest.startswith("sha256:")
        assert state.reconciled_at
        assert state.components[0].name == "widget"
        assert state.in_sync

    def test_drift_recorded_and_not_in_sync(self, repo: Path):
        scope = Scope(repo)
        s = minimal_state()
        s["drift"] = [
            {"kind": "missing", "description": "no auth yet", "paths": ["main.py"]}
        ]
        apply_reconciliation(scope, s)
        state = load_state(scope)
        assert not state.in_sync
        assert state.drift[0].kind == "missing"

    def test_apply_requires_spec(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            apply_reconciliation(Scope(tmp_path), minimal_state())

    def test_invalid_status_rejected(self):
        with pytest.raises(StateValidationError):
            state_from_dict(
                {"components": [{"name": "x", "status": "done"}], "drift": []}
            )

    def test_invalid_drift_kind_rejected(self):
        with pytest.raises(StateValidationError):
            state_from_dict(
                {"components": [], "drift": [{"kind": "bad", "description": "x"}]}
            )

    def test_typed_statedocument_accepted(self, repo: Path):
        scope = Scope(repo)
        apply_reconciliation(
            scope, StateDocument(spec_digest="", reconciled_at="", summary="ok")
        )
        assert load_state(scope).summary == "ok"


class TestMCPServer:
    def test_tools_registered(self):
        from cobild import server

        names = {t.name for t in server.mcp._tool_manager.list_tools()}
        assert {
            "cobild_process",
            "cobild_list_scopes",
            "cobild_check_repo",
            "cobild_check_staleness",
            "cobild_prepare_reconciliation",
            "cobild_apply_reconciliation",
            "cobild_init_scope",
        } <= names

    def test_process_guide_mentions_brainstorming(self):
        from cobild.process import PROCESS_GUIDE

        assert "Brainstorm" in PROCESS_GUIDE
        assert "virtual DOM" in PROCESS_GUIDE

    def test_init_scope_and_apply_via_server(self, tmp_path: Path):
        import json

        from cobild import server

        result = json.loads(
            server.cobild_init_scope(str(tmp_path / "svc"), "# Svc spec\n")
        )
        assert result["ok"]
        (tmp_path / "svc" / "impl.py").write_text("pass\n")
        report = json.loads(server.cobild_check_staleness(str(tmp_path / "svc")))
        assert report["stale"]
        applied = json.loads(
            server.cobild_apply_reconciliation(str(tmp_path / "svc"), minimal_state())
        )
        assert applied["ok"]

    def test_apply_invalid_state_returns_error(self, tmp_path: Path):
        import json

        from cobild import server

        (tmp_path / "SPEC.md").write_text("# spec\n")
        result = json.loads(
            server.cobild_apply_reconciliation(
                str(tmp_path),
                {"components": [{"name": "x", "status": "nope"}], "drift": []},
            )
        )
        assert not result["ok"]
        assert "status" in result["error"]

"""The CoBILD process description, served to agents via the MCP server."""

PROCESS_GUIDE = """\
# The CoBILD Process

CoBILD (Collaborative Brainstorming and LLM Development) is spec-driven
development with two additions: a **brainstorming phase** before any
implementation, and an **agent-managed state document** (`.state.yaml`) that
tracks the difference between the spec and the actual implementation —
analogous to React's virtual DOM. The state document makes a declarative
interface (the SPEC.md) efficient to work against: instead of re-reading the
whole codebase to know where it stands relative to the spec, read the state
document and reconcile only when files have changed.

## Phase 1 — Brainstorm (collaborate before you build)

When the user proposes a feature or project, do NOT start implementing.
Enter brainstorming mode:

1. Ask clarifying questions about goals, constraints, users, and edge cases.
2. Propose alternatives and trade-offs; let the user react and refine.
3. Converge on a shared understanding, one topic at a time.
4. Capture the outcome by writing or updating `SPEC.md` — the spec is the
   durable artifact of the brainstorm, written declaratively (what the
   system should be, not a task list).

A repo typically has a top-level `SPEC.md`; subdirectories may have their own
`SPEC.md` going into more detail. Each directory with a SPEC.md is a *scope*
that owns its subtree (minus nested scopes).

Exit this phase only when the user agrees the spec captures the plan.

## Phase 2 — Implement against the spec

Implement what the spec declares. When reality forces a deviation, either
update the spec (with the user) or record the deviation as drift during
reconciliation — never let the spec silently rot.

## Phase 3 — Reconcile (maintain the state document)

After implementing, or whenever the spec or code has changed, reconcile:

1. Call `check_staleness` (or `check_repo`) to see which scopes are stale.
   A scope is stale when files changed after `.state.yaml` was written, when
   SPEC.md's content no longer matches the recorded digest, or when no state
   file exists yet.
2. For each stale scope, call `prepare_reconciliation` to get the spec text,
   the previous state, staleness details, and changed file contents.
3. Compare the changed files against the spec. Reuse the previous state's
   conclusions for parts that didn't change —
   that's the whole point of the state document.
4. Call `apply_reconciliation` with the updated state:
   - `summary`: one paragraph on where the implementation stands.
   - `components`: each spec-described unit with a status —
     `implemented`, `partial`, `missing`, `drifted`, or `extra`
     (exists in code but not in the spec) — plus the files involved.
   - `drift`: concrete spec/implementation differences, each with a kind
     (`missing`, `incomplete`, `divergent`, `undocumented`, `stale-spec`),
     a description, and the relevant paths.
5. Surface any drift to the user: it's either work to do or a spec to amend.

The state document is yours to manage; the user reads it but you write it.
Keep it honest — an optimistic state document is worse than none.
"""

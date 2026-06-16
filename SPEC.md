# CoBILD Specification

CoBILD provides a lightweight way for coding agents to practice
spec-driven development with an explicit brainstorming phase and a durable
implementation state file.

## Goals

- Help agents collaborate with users on a `SPEC.md` before implementation.
- Treat every directory containing `SPEC.md` as an independently reconciled
  scope.
- Maintain a `STATE.yaml` file beside each spec that records the current
  relationship between the spec and implementation.
- Expose the workflow through a stdio MCP server that coding agents can add
  to their normal toolchain.
- Provide a small typed Python API for scope discovery, staleness detection,
  reconciliation bundle preparation, state validation, and state writing.
- Keep the package easy to inspect, test, build, and release as open source
  under the MIT license.

## Scope Model

A scope is any directory with a `SPEC.md`. A scope owns files in its subtree
except for nested directories that also contain `SPEC.md`. Generated caches,
virtual environments, build outputs, VCS metadata, and dot-directories are not
part of a scope.

## State Model

Each scope may have a `STATE.yaml` document with:

- `cobild_version`
- `spec_digest`
- `reconciled_at`
- `summary`
- `components`
- `drift`

Component statuses are `implemented`, `partial`, `missing`, `drifted`, and
`extra`. Drift kinds are `missing`, `incomplete`, `divergent`, `undocumented`,
and `stale-spec`.

The state file is agent-managed, checked into the repository, and intended to
remain easy for humans to read. It should be regenerated when owned files
change after reconciliation or when the spec digest no longer matches.

## Reconciliation

CoBILD determines whether a scope is stale, prepares the spec text, previous
state, staleness details, and changed file contents for the agent, then
validates and writes the agent's updated state. CoBILD handles mechanical
bookkeeping; the agent performs the judgment of comparing implementation to
spec.

## MCP Server

The `cobild-mcp` server exposes tools for:

- reading the process guide
- listing scopes
- checking repo or scope staleness
- preparing reconciliation context
- applying reconciled state
- initializing a new scope

It also exposes a `brainstorm` prompt for starting a collaborative spec
session before implementation.

## Release Expectations

The repository includes a clean README, MIT license, Python packaging metadata,
typed package marker, tests, and ignore rules that keep local caches and build
artifacts out of source control.

# Agent Guidelines

This repository is a **monorepo** containing three main projects:

1. **backend/** – Python toolkit that defines and runs DAG-based pipelines
2. **frontend/** – React + TypeScript UI that interacts with the backend via GraphQL
3. **workbench/** – A separate SPA for visually building workflows

## Where to Look

### Backend
- `backend/src/cli/` – Typer CLI commands. Entry point is `backend/src/__main__.py`.
- `backend/src/core/` – Orchestrator, DAG executor, dependency container, and service management.
- `backend/src/pipelines/` – YAML pipeline definitions.
- `backend/src/plugins/` – Source and transform plugins.
- `backend/docs/` – Detailed documentation (`development.md`, `cli.md`, `hierarchical-breakdown.md`, etc.).

### Frontend
- `frontend/src/` – React components, hooks, and GraphQL queries.
- `frontend/docs/` – Development docs with testing instructions.

### Workbench
- `workbench/src/` – React Flow based workflow builder.
- `workbench/docs/` – PRD and UI spec.

## Testing
- **Backend:** from `backend/` run `pytest` (requires dependencies in `pyproject.toml`).
- **Frontend:** from `frontend/` run `npm run test` for unit tests and `npm run test:e2e` for end-to-end tests.
- **Workbench:** from `workbench/` run `npm run test` if tests exist.

## Additional Notes
- Pipelines are executed via the CLI (`praxis pipeline run <pipeline-id>`). See `backend/docs/cli.md` for flow diagrams and explanations.
- Plugins use Pydantic models for inputs/outputs. See `backend/docs/development.md` and `backend/docs/hierarchical-breakdown.md` for best practices.
- Artifacts from pipeline runs are stored under `backend/artifacts/<task_id>/`.
- The Makefile provides helper targets for installation and development (`make install`, `make dev`, etc.).

Keep commits focused and run the relevant tests before submitting changes.

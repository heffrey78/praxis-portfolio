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

## Repository Rules

- **Global `.cursorrules`** – Located at the repository root. This file defines
  coding style, testing philosophy and general workflow rules. It emphasizes
  simplicity, readable code and comprehensive tests. Apply these guidelines in
  every project directory.

## Documentation Reference

### Root
- `README.md` – Overall project features and usage.
- `.cursorrules` – Global development conventions.

### Backend
- `backend/README.md` – Overview of the backend API and installation steps.
- `backend/docs/agent-directives.md` – Strict agent instructions and operational rules.
- `backend/docs/cli.md` – CLI flow diagrams and explanations.
- `backend/docs/development.md` – Guidelines for extending the backend.
- `backend/docs/hierarchical-breakdown.md` – Conceptual system breakdown.
- `backend/docs/mcp-prd.md` – Product requirements for the MCP server.
- `backend/docs/pipeline_params.md` – Defining and validating pipeline parameters.
- `backend/docs/plugin_connections.md` – How pipeline steps share data.
- `backend/docs/prd.md` – PRD describing the pipeline architecture.
- `backend/docs/task-guidelines.md` – Approach for planning and executing tasks.
- `backend/docs/task-progress.md` – Log of work completed or planned.
- `backend/docs/testing.md` – Testing practices for Python, FastAPI and asyncio.
- `backend/docs/useful-prompts.md` – Example prompts and helper tips.
- `backend/.cursor/rules/` – Backend-specific `.cursorrules` with in-depth developer guidance. Start with `praxis-architecture-overview.mdc` for a broad architectural map.
- `backend/src/mcp/README.md` – Running the MCP server and connecting clients.
- `backend/src/pipelines/README.md` – General pipeline development guide.
- `backend/src/pipelines/conditional_ticket_routing_README.md` – Example conditional routing pipeline.
- `backend/src/pipelines/url_processor.md` – Pipeline extracting and summarizing URLs.
- `backend/src/plugins/transform/vector_store/README.md` – Milvus vector store plugin usage.

### Frontend
- `frontend/README.md` – Vite + React setup and test commands.
- `frontend/docs/development.md` – Project structure and dev tips.
- `frontend/docs/Testing.md` – Test organization and conventions.
- `frontend/docs/MSW.md` – Using Mock Service Worker for network mocking.
- `frontend/docs/quiz.md` – How quiz functionality is structured.

### Workbench
- `workbench/README.md` – Overview of the visual workflow builder.
- `workbench/docs/prd.md` – Product requirements for the workbench SPA.
- `workbench/docs/ui-spec.md` – UI specification and design notes.

Refer to the documentation in each directory when modifying or adding features
in that area. Always consult `.cursorrules` for style and workflow guidance.

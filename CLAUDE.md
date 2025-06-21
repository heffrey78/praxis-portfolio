# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 📋 CRITICAL: CODING STANDARDS

**You MUST read and follow `backend/docs/CODING_STANDARDS.md` for:**
- ✅ All functions must have type annotations
- ✅ Ruff linting rules (import organization, code simplification)  
- ✅ No `# type: ignore` comments allowed
- ✅ No accessing protected members (e.g., `obj._private`)
- ✅ No print statements in core code
- ✅ Testing patterns and naming conventions

**Run these checks before ANY code changes:**
```bash
cd backend && pdm run ruff check src tests --fix
cd backend && pdm run ruff format src tests
cd backend && pdm run mypy src
cd backend && pdm run pyright
```

## Commands

### Backend (Python)
```bash
# Install dependencies
cd backend && pdm install

# Run development server
cd backend && pdm run dev

# Run MCP server
cd backend && pdm run mcp-dev

# Run CLI
cd backend && pdm run praxis

# Run tests
cd backend && pytest                              # All tests
cd backend && pytest -vv -s                      # Verbose with stdout
cd backend && pytest --cov=. --cov-report=term-missing  # With coverage
cd backend && pytest tests/test_specific.py      # Specific test file
cd backend && pytest -k "test_name"              # Specific test by name
cd backend && pytest -m unit                     # Only unit tests

# Linting and type checking
cd backend && pdm run ruff check src tests       # Linting
cd backend && pdm run pyright                    # Type checking
```

### Frontend (React + TypeScript)
```bash
# Install dependencies
cd frontend && npm install

# Run development server
cd frontend && npm run dev

# Run tests
cd frontend && npm run test                      # Unit tests
cd frontend && npm run test:e2e                  # E2E tests with Playwright
cd frontend && npm run test -- --coverage       # With coverage

# Build and lint
cd frontend && npm run build
cd frontend && npm run lint
cd frontend && npm run lint:fix
cd frontend && npm run typecheck
```

### Workbench (Visual Workflow Builder)
```bash
# Install dependencies
cd workbench && npm install

# Run development server
cd workbench && npm run dev

# Run tests and lint
cd workbench && npm run test
cd workbench && npm run lint
cd workbench && npm run lint:fix
cd workbench && npm run typecheck
```

### Docker
```bash
make docker-build    # Build all images
make docker-up       # Start all services
make docker-down     # Stop all services
```

## Architecture Overview

This is a monorepo with three main projects:

1. **Backend** - Python toolkit for DAG-based pipeline execution
   - FastAPI + GraphQL API server
   - Typer CLI for command-line operations
   - Plugin-based architecture for extensibility
   - MCP server for agent interactions

2. **Frontend** - React UI for pipeline execution and results
   - GraphQL with Apollo Client
   - Tailwind CSS for styling
   - Zustand for state management
   - MSW for API mocking in tests

3. **Workbench** - Visual workflow builder SPA
   - React Flow for node-based editing
   - Drag-and-drop pipeline creation
   - Real-time validation

### Key Backend Components

**Pipeline Execution Flow:**
```
CLI → PipelineExecutor → PipelineOrchestrator → DAGExecutor
                                                    ↓
                          ← ← ← ← ← ← ← ←  Plugin Execution
```

**Core Services:**
- `DAGExecutor` - Manages pipeline execution as directed acyclic graphs
- `PluginInputResolver` - Prepares inputs for plugins
- `PluginInvoker` - Executes plugins with proper context
- `PluginOutputHandler` - Processes and stores plugin outputs
- `DependencyContainer` - Manages service injection (TaskManager, ArtifactManager)

**Plugin System:**
- Modern plugins use Pydantic models for input/output definition
- Plugins inherit from `PluginBase` with declarative interfaces
- Automatic discovery via reflection
- Type-based connection resolution between pipeline steps

### Testing Strategy

**Backend Testing:**
- Unit tests follow AAA (Arrange-Act-Assert) pattern
- Integration tests verify component interactions
- E2E tests validate full pipeline execution
- Use `pytest.mark` for test categorization (unit, integration, api, e2e)
- Mock external dependencies with appropriate fixtures

**Frontend Testing:**
- Vitest for unit tests with 80% coverage threshold
- Testing Library for component testing (prefer semantic queries)
- Playwright for E2E testing
- MSW for API mocking

### Development Patterns

**Python (Backend):**
- Async/await throughout for concurrent execution
- Pydantic for data validation and serialization
- Dependency injection via constructors
- Domain types as frozen dataclasses for configs
- Structured logging with contextual information

**TypeScript (Frontend/Workbench):**
- Functional components with hooks
- Interfaces over types for extensibility
- Separation of concerns (presentational vs container)
- Custom hooks for data fetching and state management
- Avoid enums; use maps for better type safety

### Key Conventions

1. **Error Handling**: Always provide meaningful error messages and handle edge cases
2. **Naming**: Use descriptive names; directories use lowercase-with-dashes
3. **Testing**: Write tests for all new functionality; test edge cases
4. **Artifacts**: Pipeline outputs stored in `backend/artifacts/<task_id>/`
5. **Configuration**: YAML for pipeline definitions; Pydantic for validation

### Plugin Development

To create a new plugin:

1. Create package in `backend/src/plugins/<category>/<plugin_name>/`
2. Define `types.py` with internal dataclasses
3. Define `models.py` with Pydantic models for interface
4. Implement `plugin.py` inheriting from `PluginBase`
5. Add unit tests following AAA pattern
6. Test in isolation with: `praxis plugin run <plugin_name> --param input=value`

### Useful CLI Commands

```bash
# Run a pipeline
praxis pipeline run <pipeline_name> --param key=value

# Test a plugin in isolation
praxis plugin run <plugin_name> --param input=@file.txt

# View task history
praxis task_history list
praxis task_history show <task_id>

# Generate dynamic pipelines interactively
praxis dynamic --interactive
```

### Important Files

- `.cursorrules` - Global coding standards emphasizing simplicity
- `backend/docs/CODING_STANDARDS.md` - **MANDATORY: Type checking, linting rules, and code quality standards**
- `backend/docs/hierarchical-breakdown.md` - Comprehensive system architecture
- `backend/docs/development.md` - Backend development guide
- `backend/docs/testing.md` - Testing best practices
- `frontend/docs/development.md` - Frontend development guide
- `workbench/docs/prd.md` - Workbench product requirements
- `CLAUDE-CODE-PRAXIS-PRIMER.md` - Claude Code integration guide for leveraging Praxis via MCP

## Claude Code Integration

For Claude Code users: See `CLAUDE-CODE-PRAXIS-PRIMER.md` for comprehensive guidance on leveraging Praxis's powerful content processing capabilities through the MCP server. The MCP server at `http://127.0.0.1:8081/mcp` provides tools for pipeline execution, plugin management, and task monitoring that can dramatically enhance Claude Code's content analysis capabilities.

Key MCP capabilities include:
- YouTube video analysis and transcription
- PDF processing and document analysis  
- Web scraping and content extraction
- Audio transcription and analysis
- Structured data extraction with custom schemas
- Git workflow automation
- Vector storage and retrieval

Start the MCP server with: `cd backend && pdm run mcp-dev`

Remember: Keep it simple, test thoroughly, and follow existing patterns in the codebase.
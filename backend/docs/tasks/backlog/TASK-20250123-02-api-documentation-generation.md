# TASK-20250123-02 - API Documentation Generation
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-23
Updated: 2025-01-23

## User Story
As an API consumer
I want automatically generated API documentation
So that I always have accurate, up-to-date API references

## Acceptance Criteria
- [ ] Python docstrings are extracted and formatted
- [ ] Type annotations are included in documentation
- [ ] FastAPI/GraphQL endpoints are auto-documented
- [ ] Pydantic models are documented with examples
- [ ] REST API endpoints show request/response examples
- [ ] GraphQL schema is fully documented
- [ ] CLI commands are documented from Typer definitions
- [ ] Documentation includes runnable examples
- [ ] Deprecated APIs are clearly marked
- [ ] Breaking changes are highlighted

## Gherkin Scenarios
```gherkin
Feature: API Documentation Generation

Scenario: Generate Python API Documentation
  Given a Python module with docstrings and type hints
  When the documentation generator runs
  Then HTML documentation is created with all functions, classes, and methods
  And type information is preserved and displayed
  And examples from docstrings are syntax highlighted

Scenario: Generate REST API Documentation
  Given FastAPI routes with Pydantic models
  When the API documentation generator runs
  Then OpenAPI spec is generated
  And interactive API explorer is available
  And request/response examples are shown

Scenario: Generate CLI Documentation
  Given Typer CLI commands with help text
  When the CLI documentation generator runs
  Then command reference is created
  And all options and arguments are documented
  And usage examples are provided
```

## Testing & Validation Steps
- Unit test requirements:
  - Test docstring extraction
  - Test type annotation parsing
  - Test example code validation
  - Test deprecation warnings
- Integration test scenarios:
  - Full API docs build without errors
  - All endpoints are documented
  - Examples execute successfully
  - Cross-references work correctly
- Manual testing checklist:
  - [ ] API explorer works for all endpoints
  - [ ] Code examples are copyable
  - [ ] Search finds API methods
  - [ ] Navigation between modules works
- Performance criteria:
  - Documentation builds incrementally
  - Only changed modules are rebuilt
  - Full rebuild under 2 minutes

## Behavioral Contract
### Inputs
- Python source files with docstrings
- Type annotations
- FastAPI route definitions
- Pydantic model definitions
- Typer CLI definitions
- GraphQL schema files

### Outputs
- HTML API reference pages
- OpenAPI/Swagger spec
- GraphQL schema documentation
- CLI command reference
- Searchable API index
- Example code snippets

### Integration Points
- MkDocs documentation site
- Python AST parser
- FastAPI app introspection
- GraphQL schema introspection
- Typer app introspection

## Technical Implementation Details
### Tools and Libraries
```python
# requirements.txt additions
mkdocstrings[python]>=0.24
mkdocs-autorefs>=0.5
griffe>=0.38  # Python API extraction
```

### Documentation Extraction Pipeline
1. **Python API Extraction**:
   ```python
   # scripts/extract_api_docs.py
   - Parse Python modules using griffe
   - Extract docstrings, signatures, type hints
   - Generate markdown with mkdocstrings format
   - Handle cross-references and imports
   ```

2. **FastAPI Documentation**:
   ```python
   # scripts/extract_fastapi_docs.py
   - Import FastAPI app
   - Extract routes and models
   - Generate OpenAPI spec
   - Create markdown pages per endpoint
   - Include curl examples
   ```

3. **GraphQL Documentation**:
   ```python
   # scripts/extract_graphql_docs.py
   - Parse GraphQL schema
   - Extract types, queries, mutations
   - Generate documentation with examples
   - Create interactive GraphQL explorer page
   ```

4. **CLI Documentation**:
   ```python
   # scripts/extract_cli_docs.py
   - Import Typer app
   - Extract commands and options
   - Generate command reference
   - Include usage examples
   ```

### MkDocs Configuration
```yaml
# mkdocs.yml additions
plugins:
  - mkdocstrings:
      handlers:
        python:
          options:
            show_source: true
            show_root_heading: true
            show_category_heading: true
            merge_init_into_class: true
            docstring_style: google
  - autorefs
  - gen-files:
      scripts:
        - scripts/generate_api_reference.py
```

### Automation Integration
```python
# pdm scripts addition
[tool.pdm.scripts]
docs-api = "python scripts/extract_all_api_docs.py"
docs-build = {composite = ["docs-api", "mkdocs build"]}
```

## Parent/Sub Tasks
- Parent Task: TASK-20250123-01 (Documentation Infrastructure)
- Sub Tasks: None
- Dependencies: 
  - Documentation infrastructure must be set up
  - Source code must have docstrings

## Cross-Task Validation
- Generated API docs must integrate into main site navigation
- API examples must be validated by quality checks (task 05)
- Plugin documentation (task 03) must link to relevant APIs
- Must support versioned documentation for breaking changes

## Example Output
```markdown
# API Reference

## Core Modules

### praxis.core.dag_executor

#### class DAGExecutor

Executes pipeline DAGs with dependency resolution.

**Parameters:**
- `task_manager` (TaskManager): Manages task lifecycle
- `config` (DAGConfig): DAG configuration

**Methods:**

##### execute(dag: DAG) -> ExecutionResult
Execute a DAG with topological ordering.

**Example:**
```python
executor = DAGExecutor(task_manager)
result = await executor.execute(dag)
```
```

## Notes
- Focus on developer experience with runnable examples
- Ensure all public APIs are documented
- Private methods should be excluded by default
- Consider versioning strategy for API changes
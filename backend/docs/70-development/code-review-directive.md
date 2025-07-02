# Code Review Directive

> "The goal of a code review is **risk reduction**: catch defects, ensure maintainability, and protect architectural integrity—**not** stylistic nit-picking."

This guideline synthesizes the project's `tasks-directive.md`, `development.md`, and `testing.md` into a concise prescription for reviewing **LLM-generated** (or human) code changes.

---

## 1. Review Philosophy

1. **Safety First** – Prioritize correctness, security, and data integrity above all else.
2. **Architectural Cohesion** – Uphold the established layering, dependency-injection patterns, and plugin architecture.
3. **Maintainability Over Cleverness** – Prefer clear, conventional code to opaque brilliance.
4. **Incremental Improvement** – Each PR should leave the codebase *better* (tests, docs, structure) even if only marginally.
5. **Empathy** – Assume positive intent; feedback must be actionable and specific.

---

## 2. High-Level Checklist

| Category | Key Questions |
|----------|---------------|
| **Correctness** | • Do tests cover the change paths and edge cases? <br/>• Are retry / error paths handled? <br/>• Any silent failures or swallowed exceptions? |
| **Readability** | • Is the code easily understood without intimate knowledge of the author's thought process? <br/>• Are names descriptive and consistent with project conventions? |
| **Architecture** | • Does it respect the DependencyContainer / PluginBase patterns? <br/>• Any new global state or tight coupling introduced? |
| **Security** | • Any injection, path traversal, or unsafe eval risks? <br/>• Is sensitive data redacted from logs? |
| **Performance & Concurrency** | • Could async / threading choices cause deadlocks or race conditions? <br/>• Any unbounded loops or blocking calls inside async contexts? |
| **Testing** | • Do new/changed tests follow AAA and remain isolated? <br/>• Does coverage meaningfully assert behavior, not implementation details? |
| **Docs** | • Is public surface area documented? <br/>• Are complex decisions explained in comments or ADRs? |
| **CI / Tooling** | • Does it pass `ruff`, `pyright`, and `pytest` via **PDM**? <br/>• Any forbidden patterns (e.g., `# type: ignore`, direct `pytest.skip` in prod code)? |

---

## 3. Detailed Review Steps

1. **Context Sweep (2-3 min)**
   - Read the PR description & linked task ticket.
   - Skim diff to grasp scope. Watch for **large, unfocused** changes (ask for split).

2. **Compile & Test (automated CI)**
   - Ensure `pdm run pytest -vv -s` and `pdm run pre-commit run --hook-stage manual --all-files` are green.

3. **Code Inspection**
   1. **API / Contract Changes**
      - Are interfaces versioned or documented? Are breaking changes justified and migratable?
   2. **Business Logic**
      - Verify algorithms; look for off-by-one errors, rounding, boundary conditions.
   3. **Error Handling**
      - Catch specific exceptions; avoid bare `except`. Re-raise with context.
   4. **Side Effects & State**
      - Avoid mutating shared context unintentionally. Ensure `PipelineContext` updates are explicit.
   5. **Logging**
      - Use structured, leveled logging; no `print()`.
   6. **Type Safety**
      - Full type hints; **NO** `# type: ignore`. Prefer `typing.Protocol` for abstractions.
   7. **Third-Party Dependencies**
      - Justify new packages; pin versions in `pyproject.toml`.

4. **Testing Pass**
   - Confirm *happy path* and *edge/error* tests exist.
   - Review fixture scopes and mocking strategy; avoid over-mocking.

5. **Documentation Pass**
   - Review README, module docstrings, and in-line comments for clarity.
   - Ensure new public functions/classes have docstrings describing inputs, outputs, and exceptions.

6. **Security & Compliance Pass**
   - Static queries for secrets, credentials, or hard-coded tokens.
   - Validate user input sanitation, especially around eval‐like functionality (`ConditionParser`).

7. **Final Sanity Checks**
   - Run the system (CLI or minimal reproduction) if feasible.
   - Approve or request fixes with **actionable** feedback.

---

## 4. Prohibited / Red-Flag Patterns

* `# type: ignore` comments.
* Accessing `_protected` attributes externally without necessity.
* Adding TODOs without linked task IDs.
* Catch-all `except Exception` without re-raising.
* New global mutable state or singletons.
* Blocking I/O in `async` functions.
* Excessive abstraction wrappers offering no benefit (YAGNI violation).

---

## 5. Severity Levels & Actions

| Severity | Example | Required Action |
|----------|---------|-----------------|
| **Critical** | Data loss, security vulnerability, test failures | **Block** merge until fixed |
| **Major** | Architectural drift, untested logic, missing docs | Request changes; may gate merge |
| **Minor** | Style nits, small refactors, comment typos | Nitpick; non-blocking |

---

## 6. Reviewer Etiquette

- **Be Specific** – Quote code lines, suggest alternatives.
- **Prioritize** – Address critical issues first; batch minor nits.
- **Educate** – Explain *why* something is problematic; link docs.
- **Acknowledge Positives** – Highlight well-structured, clean contributions.

---

## 7. Continuous Improvement Loop

1. **Metrics** – Track defect escape rate, PR cycle time, and code coverage trends.
2. **Retrospective** – Monthly review of major PRs to refine this directive.
3. **Training** – Share best-practice examples and anti-patterns with contributors.

---

## 8. Quick-Reference (Copy-Paste)

```text
⬜ Builds & tests pass (`pdm run …`)
⬜ Code is readable & DRY
⬜ Follows architecture & dependency rules
⬜ Proper error handling & logging
⬜ Adequate tests (AAA, edge cases)
⬜ No security / performance red flags
⬜ Docs & comments updated
```

> **Remember:** A merged PR is a *permanent* part of the codebase legacy. Review with the future maintainers—and the next LLM assistant—in mind. 
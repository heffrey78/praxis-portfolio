<h1 align="center">
  Praxis 🚀 – Composable AI pipeline platform
</h1>

<p align="center">
  <img alt="E2E Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/playwright.yml/badge.svg">
  <img alt="Unit Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/unit-tests.yml/badge.svg">
  <img alt="Backend Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/backend-tests.yml/badge.svg">
</p>

> **Praxis** is an open source toolkit for composing deterministic AI and data workflows from small, reusable building blocks. Plugins act like Lego bricks that you snap into pipelines or agents, letting you mix and match models, data stores and third-party services without lock‑in.

Check out our Docs [Backend Docs](backend/docs)

---

> **Plugins**: Build your own plugins or use the ones in the [plugins](backend/src/plugins) directory. Plugins are small, composable units that you can use to build pipelines or agents. Plugins have five main components: input, output, config, artifacts, pipeline context. 

> **Pipelines**: Pipelines are sequences of plugins that you can run locally, from the command line, or remotely via a REST API. Build your own pipelines via YAML files or edit them in the [workbench](workbench/README.md). Pipelines are descrete units of work that you can run independently or as part of a larger pipeline. Pipelines can also be used as plugins in other pipelines.

> **Agents**: Agents can be run independely or as plugins in a pipeline. Agents can be configured visually via the workbench and plugins can be added as agent tools. (In progress)

<img width="1475" alt="Image" src="https://github.com/user-attachments/assets/91b62c4c-7019-4570-899f-046ac04b4f6e" />

> **Execute your pipelines or plugins**: Run your pipelines or plugins via:

  - CLI $ `pdm run praxis pipeline` (Pass in the params directly or interactively)
  - "Praxis Code" executor (similar to claude code) $`pdm run praxis`
  - REST (http://localhost:8080/docs)
  - GraphQL(http://localhost:8080/graphql)
  - MCP server (http://127.0.0.1:8081/mcp) - connect with SSE using $ `npx @modelcontextprotocol/inspector`
  - Slack - we have a full slash command and webhook integration


Example of using interactive mode with "Praxis Code", you can use -p to pass in your prompt directly to use it inline with other unix commands.
<img width="1475" alt="Image" src="https://github.com/user-attachments/assets/999f151e-942f-43f0-be9b-6cca980a70ec" />


Example of using our webhook gateway from Slack.
<img width="1475" alt="Image" src="https://private-user-images.githubusercontent.com/1117989/445856394-61250c4f-ef8e-4d8f-8d81-2a03e126c502.png?jwt=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJnaXRodWIuY29tIiwiYXVkIjoicmF3LmdpdGh1YnVzZXJjb250ZW50LmNvbSIsImtleSI6ImtleTUiLCJleHAiOjE3NDc3OTM3OTAsIm5iZiI6MTc0Nzc5MzQ5MCwicGF0aCI6Ii8xMTE3OTg5LzQ0NTg1NjM5NC02MTI1MGM0Zi1lZjhlLTRkOGYtOGQ4MS0yYTAzZTEyNmM1MDIucG5nP1gtQW16LUFsZ29yaXRobT1BV1M0LUhNQUMtU0hBMjU2JlgtQW16LUNyZWRlbnRpYWw9QUtJQVZDT0RZTFNBNTNQUUs0WkElMkYyMDI1MDUyMSUyRnVzLWVhc3QtMSUyRnMzJTJGYXdzNF9yZXF1ZXN0JlgtQW16LURhdGU9MjAyNTA1MjFUMDIxMTMwWiZYLUFtei1FeHBpcmVzPTMwMCZYLUFtei1TaWduYXR1cmU9ZTNlYmE1NmNlM2VhOTkxZWRiZjY5MWExY2Q0ZTI3YTJlYjljOTRlN2JlNTM2NDUyODNiMDdiZGQ3Y2I5M2Y4ZCZYLUFtei1TaWduZWRIZWFkZXJzPWhvc3QifQ.WARLo9gh2LLxv7OaCRUsKUEpltsOwXyEh56jUTUfh6A" />

---
## Quick start

* Recommend setting your OPENAI_API_KEY environment variable first

```bash
git clone https://github.com/praxis-ai-toolkit/praxis && cd praxis
docker compose up --build -d
```


---

## Repo layout

```text
backend/   – FastAPI service and pipeline engine
frontend/  – React/Next.js interface
workbench/ – Visual workflow builder and E2E tests
docs-app/  – Documentation site
```

See each project for more details:
- [backend](backend/README.md)
- [frontend](frontend/README.md)
- [workbench](workbench/README.md)
- [docs-app](docs-app/README.md)

---

## Why Praxis?

Praxis provides the building blocks for deterministic AI workflows. Every plugin
is a small, composable primitive that you combine into pipelines or future
agents. Swap models, data stores or third-party services by editing YAML, not
code. Use Praxis when you need repeatable automation that can be executed from
the command line, GraphQL, REST or your own UIs.

---

## Core features

* Atomic plugins – each step is a small, reusable unit
* Pipeline engine – parallel execution with error recovery
* Multiple interfaces – CLI, GraphQL, REST and code-first
* Model & vendor agnostic – integrate any LLM or database
* Artifact tracking – reproducible runs with full history
* Extensible – create custom plugins or agents without core changes



---

## Architecture

A high-level overview of components and data flow lives in [`backend/docs/hierarchical-breakdown.md`](backend/docs/hierarchical-breakdown.md).

---

## Usage snippets

| Task                      | Command                                          |
| ------------------------- | ------------------------------------------------ |
| Run a local video pipeline| `praxis pipeline run local_video_transcribe.yaml` |
| Summarise a web URL       | `praxis pipeline run url_processor.yaml`          |

---

## Webhook gateway

Expose pipelines via `/api/webhooks/{source}`. Set any required tokens in a `.env` file:
```
SLACK_BOT_TOKEN=
GITHUB_TOKEN=
SENDGRID_TOKEN=
OPENAI_API_KEY=
```

Run locally:

```bash
uvicorn src.main:app --reload
ngrok http 8000
```

Point the external service at the printed ngrok URL.

---
## Contributing

1. Fork this repo and branch from `main`.
2. Run `scripts/dev_setup.sh` to install tooling and pre-commit hooks.
3. Follow [conventional commits](https://www.conventionalcommits.org/) for commit messages.
4. Ensure `make test` stays green.

We welcome issues and pull requests!

---

## License

Praxis is released under the [GPLv3](LICENSE).

> © 2025 Praxis contributors

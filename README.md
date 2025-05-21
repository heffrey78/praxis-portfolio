<h1 align="center">
  Praxis 🚀 – Composable AI pipeline platform
</h1>

<p align="center">
  <img alt="E2E Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/playwright.yml/badge.svg">
  <img alt="Unit Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/unit-tests.yml/badge.svg">
  <img alt="Backend Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/backend-tests.yml/badge.svg">
</p>

> **Praxis** is an open source toolkit for composing deterministic AI and data workflows from small, reusable building blocks. Plugins act like Lego bricks that you snap into pipelines or agents, letting you mix and match models, data stores and third-party services without lock‑in.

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

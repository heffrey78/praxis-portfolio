<h1 align="center">
  Praxis 🚀 – Composable AI pipeline platform
</h1>

<p align="center">
  <img alt="E2E Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/playwright.yml/badge.svg">
  <img alt="Unit Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/unit-tests.yml/badge.svg">
  <img alt="Backend Tests" src="https://github.com/praxis-ai-toolkit/praxis/actions/workflows/backend-tests.yml/badge.svg">
</p>

> **Praxis** is an open source toolkit for composing deterministic AI and data workflows from small, reusable building blocks. Plugins act like Lego bricks that you snap into pipelines or agents. Our core plugins allow you to do a ton and building your own is a breeze .

Check out our Docs [Backend Docs](backend/docs)

---

> **Plugins**: Build your own plugins or use the ones in the [plugins](backend/src/plugins) directory. Plugins are small, composable units that you can use to build pipelines or attach to agents. Plugins have five basic components: input, output, config, artifacts, pipeline context. [Developing plugins](backend/docs/development.md)

> **Pipelines**: Pipelines are sequences of plugins that you can run locally, from the command line, or remotely via a REST API. Build your own pipelines via YAML files or edit them in the [workbench](workbench/README.md). Pipelines are descrete units of work that you can run independently or as part of a larger pipeline. Pipelines can also be used as plugins in other pipelines. [Pipeline Examples](backend/docs/pipeline_params.md)

> **Agents**: Agents can be run independely or as plugins in a pipeline. Agents can be configured visually via the workbench and plugins can be added as agent tools. (In progress)

<img width="1475" alt="Image" src="[[https://github.com/user-attachments/assets/91b62c4c-7019-4570-899f-046ac04b4f6e](https://private-user-images.githubusercontent.com/1117989/447644441-ea428153-433a-44e7-80e0-c712d53b8ba9.png?jwt=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJnaXRodWIuY29tIiwiYXVkIjoicmF3LmdpdGh1YnVzZXJjb250ZW50LmNvbSIsImtleSI6ImtleTUiLCJleHAiOjE3NDgyNzkwODksIm5iZiI6MTc0ODI3ODc4OSwicGF0aCI6Ii8xMTE3OTg5LzQ0NzY0NDQ0MS1lYTQyODE1My00MzNhLTQ0ZTctODBlMC1jNzEyZDUzYjhiYTkucG5nP1gtQW16LUFsZ29yaXRobT1BV1M0LUhNQUMtU0hBMjU2JlgtQW16LUNyZWRlbnRpYWw9QUtJQVZDT0RZTFNBNTNQUUs0WkElMkYyMDI1MDUyNiUyRnVzLWVhc3QtMSUyRnMzJTJGYXdzNF9yZXF1ZXN0JlgtQW16LURhdGU9MjAyNTA1MjZUMTY1OTQ5WiZYLUFtei1FeHBpcmVzPTMwMCZYLUFtei1TaWduYXR1cmU9Y2NjZmQ1ZDRkNjJiMTMwMTFmMDExZjQ5MGJiNDQ0ZDU3NWJmMTdhOTQyYTgyOGU4MTdiODdhODE4NWY1NGNmYyZYLUFtei1TaWduZWRIZWFkZXJzPWhvc3QifQ.s0JMlKa5hNm846qFFraCzEAovqBt8cIe8yCEYkS9_So)](https://private-user-images.githubusercontent.com/1117989/447644441-ea428153-433a-44e7-80e0-c712d53b8ba9.png?jwt=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJnaXRodWIuY29tIiwiYXVkIjoicmF3LmdpdGh1YnVzZXJjb250ZW50LmNvbSIsImtleSI6ImtleTUiLCJleHAiOjE3NDgyNzkwODksIm5iZiI6MTc0ODI3ODc4OSwicGF0aCI6Ii8xMTE3OTg5LzQ0NzY0NDQ0MS1lYTQyODE1My00MzNhLTQ0ZTctODBlMC1jNzEyZDUzYjhiYTkucG5nP1gtQW16LUFsZ29yaXRobT1BV1M0LUhNQUMtU0hBMjU2JlgtQW16LUNyZWRlbnRpYWw9QUtJQVZDT0RZTFNBNTNQUUs0WkElMkYyMDI1MDUyNiUyRnVzLWVhc3QtMSUyRnMzJTJGYXdzNF9yZXF1ZXN0JlgtQW16LURhdGU9MjAyNTA1MjZUMTY1OTQ5WiZYLUFtei1FeHBpcmVzPTMwMCZYLUFtei1TaWduYXR1cmU9Y2NjZmQ1ZDRkNjJiMTMwMTFmMDExZjQ5MGJiNDQ0ZDU3NWJmMTdhOTQyYTgyOGU4MTdiODdhODE4NWY1NGNmYyZYLUFtei1TaWduZWRIZWFkZXJzPWhvc3QifQ.s0JMlKa5hNm846qFFraCzEAovqBt8cIe8yCEYkS9_So)" />

> **Execute your pipelines or plugins**: Run your pipelines or plugins via:

  - CLI $ `pdm run praxis pipeline` (Pass in the params directly or interactively)
  - "Praxis Code" executor (similar to claude code) $`pdm run praxis`
  - REST (http://localhost:8080/docs)
  - GraphQL(http://localhost:8080/graphql)
  - MCP server (http://127.0.0.1:8081/mcp) - connect with SSE using $ `npx @modelcontextprotocol/inspector`
  - Slack - we have a full slash command and webhook integration [Slack Commands](backend/docs/praxis-slack-commands-plan.md)

"Praxis Code" (`pdm run praxis`) is a lot like Anthropic's Claude code, you can use `-p` to pass in your prompt directly. In this way "Praxis Code" can be integrated as ny unix utility. 

<img width="1475" alt="Image" src="https://github.com/user-attachments/assets/999f151e-942f-43f0-be9b-6cca980a70ec" />

Example of using our webhook gateway from Slack.
<img width="1475" alt="Image" src="https://private-user-images.githubusercontent.com/1117989/445856394-61250c4f-ef8e-4d8f-8d81-2a03e126c502.png?jwt=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJnaXRodWIuY29tIiwiYXVkIjoicmF3LmdpdGh1YnVzZXJjb250ZW50LmNvbSIsImtleSI6ImtleTUiLCJleHAiOjE3NDc3OTM3OTAsIm5iZiI6MTc0Nzc5MzQ5MCwicGF0aCI6Ii8xMTE3OTg5LzQ0NTg1NjM5NC02MTI1MGM0Zi1lZjhlLTRkOGYtOGQ4MS0yYTAzZTEyNmM1MDIucG5nP1gtQW16LUFsZ29yaXRobT1BV1M0LUhNQUMtU0hBMjU2JlgtQW16LUNyZWRlbnRpYWw9QUtJQVZDT0RZTFNBNTNQUUs0WkElMkYyMDI1MDUyMSUyRnVzLWVhc3QtMSUyRnMzJTJGYXdzNF9yZXF1ZXN0JlgtQW16LURhdGU9MjAyNTA1MjFUMDIxMTMwWiZYLUFtei1FeHBpcmVzPTMwMCZYLUFtei1TaWduYXR1cmU9ZTNlYmE1NmNlM2VhOTkxZWRiZjY5MWExY2Q0ZTI3YTJlYjljOTRlN2JlNTM2NDUyODNiMDdiZGQ3Y2I5M2Y4ZCZYLUFtei1TaWduZWRIZWFkZXJzPWhvc3QifQ.WARLo9gh2LLxv7OaCRUsKUEpltsOwXyEh56jUTUfh6A" />

---
## Quick start

```bash
git clone https://github.com/praxis-ai-toolkit/praxis && cd praxis
```

**Python Virtual Env on Host**

prerequisites:

- pdm
- python >=3.11
- NPM

```
$ cd backend && pdm install
```

* You should now be able to run **cli commands** via $ `pdm run praxis --help`

## Cli Pipeline execution

| Task                       | Command                                           |
| -------------------------- | ------------------------------------------------- |
| Run a local video pipeline | `praxis pipeline run local_video_transcribe.yaml` |
| Summarise a web URL        | `praxis pipeline run url_processor.yaml`          |

* [Full list of plugins and pipelines available](backend/README.md)



Get the **backend server** up and running (optional, required for the workbench or frontend to run) 

```
$ pdm run dev
```

* The swagger docs should now be available: http://localhost:8080/docs
* The graphql server should now be accessible : http://localhost:8080/graphql



Get the **MCP server** up and running

```
# in a new terminal
$ pdm run mcp-dev
```

* You can browse the MCP server using the mcp inspector in a new terminal run $ `npx @modelcontextprotocol/inspector`



Get the **workbench** up and running

```
# in a new terminal
$ cd ../workbench
$ npm install && npm run dev
```

* You should now be able to run "Praxis Code" **cli commands** via $ `pdm run praxis` or via non-interactive mode $ `pdm run praxis -p "[your prompt here]"`



Get the **frontend** up and running

```
# in a new terminal
$ cd ../frontend
$ npm install && npm run dev
```



**Docker Compose**

```
$ docker compose up -d
```

* You should be able to use all of the urls above to view the different servers.




---

## Repo layout

```text
backend/   – Praxis pipeline & plugin engine, MCP Server
frontend/  – Demonstrating custom UI for a specific pipeline
workbench/ – Visual pipeline/workflow builder
```

See each projects readme for more details:
- [backend](backend/README.md)
- [frontend](frontend/README.md)
- [workbench](workbench/README.md)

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
* Multiple interfaces – CLI, GraphQL, REST and code-first, Slack via webhooks
* Model & vendor agnostic – integrate any LLM or database
* Artifact tracking – reproducible runs with full history
* Extensible – create custom plugins or agents without core changes



---

## Architecture

A high-level overview of components and data flow lives in [`backend/docs/hierarchical-breakdown.md`](backend/docs/hierarchical-breakdown.md).


---

## Slack Webhook gateway Setup (backend)

Expose pipelines via `/api/webhooks/{source}`. Set any required tokens in the backend `.env` file:
```
SLACK_BOT_TOKEN=
OPENAI_API_KEY=
```

Tunnel locally:

```bash
ngrok http 8080
```

Use the [example manifest](backend/slack-manifest.example.yaml) and create a custom slack app, ensure you update the placeholder webhook urls with the url ngrok provides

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

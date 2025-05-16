# Praxis AI Toolkit

![E2E Tests](https://github.com/praxis-ai-toolkit/praxis/actions/workflows/playwright.yml/badge.svg)
![Unit Tests](https://github.com/praxis-ai-toolkit/praxis/actions/workflows/unit-tests.yml/badge.svg)
![Backend Tests](https://github.com/praxis-ai-toolkit/praxis/avct/actions/workflows/backend-tests.yml/badge.svg)

Composable workflows 

## Features

- Everything is a composable universal primitive
    - Plugins are primitives
    - Pipelines (soon)
    - Agents  (soon)
- It’s a unix command line utility
- Claude code alternative - very early days
- Creates deterministic path to implement non deterministic workflows

- Execute pipelines, plugins, (agents) via:
    - Command line pipelines passing params
    - Claude Code via NLP
    - Graphql
    - Rest
    - Custom UIs (Youtube Full Analysis)
    - MCP server


## Installation

[TODO]

## Development

[TODO]


### Docker

use Docker Compose:

```bash
# Build and start services
docker compose up --build

# Run in detached mode
docker compose up -d

# View logs
docker compose logs -f

# Stop services
docker compose down
```

## Environment Setup

Create a `.env` file in the project root:

```bash
OPENAI_API_KEY=your_api_key_here
```

## Usage

[TODO]

## Requirements

[TODO]

## Dependencies

[TODO]

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the LICENSE file for details.


## Future Enhancements

[TODO]


## Quick Start with Docker Compose

### Prerequisites
- Docker and Docker Compose installed
- OpenAI API key

### 1. Environment Setup
Create a `.env` file in the project root:

```bash
OPENAI_API_KEY=your_api_key_here
```

### 2. Build and Run

First time build (will take several minutes)
```bash
make docker-build
make run-backend
```

Start the services
```bash
docker compose up
```
Or run in detached mode
```bash
docker compose up -d
```

The services will be available at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8888


View logs from all services
```bash
docker compose logs -f
```

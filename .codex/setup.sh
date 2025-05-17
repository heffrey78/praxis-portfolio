#!/usr/bin/env bash
set -euo pipefail

# ‼️  ensure any “--user” scripts in ~/.local/bin are visible
export PATH="$HOME/.local/bin:$PATH"

echo "🔧 installing backend deps from requirements.txt"
# fastest install path in the Codex image
uv pip install --system --quiet -r backend/requirements.txt   # uv is pre-installed [oai_citation:0‡Astral Docs](https://docs.astral.sh/uv/pip/compatibility/)

echo "🔧 installing frontend deps"
cd frontend && pnpm install --frozen-lockfile
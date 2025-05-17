#!/usr/bin/env bash
set -euo pipefail

# ‼️ ensure the directory holding uv-installed CLIs is visible
export PATH="$HOME/.local/bin:$PATH"

# Install PDM once per container
if ! command -v pdm &>/dev/null; then
  echo "🏗  installing PDM …"
  uv pip install --system --quiet "pdm>=2.11"
fi

echo "🔧 installing backend deps"
cd packages/backend && pdm install --prod

echo "🔧 installing frontend deps"
cd ../frontend && pnpm install --frozen-lockfile
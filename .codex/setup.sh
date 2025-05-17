#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"

echo "🔧 backend deps (pyproject)"
uv pip install --system -q -r backend/pyproject.toml        # or "...[dev]"

echo "🔧 frontend deps"
cd frontend && npm ci --prefer-offline --no-audit --progress=false && npx playwright install
#!/usr/bin/env bash
set -euo pipefail

# 1️⃣  make sure ~/.local/bin is searched
export PATH="$HOME/.local/bin:$PATH"

# 2️⃣  bootstrap PDM only if missing
if ! command -v pdm >/dev/null 2>&1; then
  echo "🏗  installing PDM …"
  uv pip install --system --quiet "pdm>=2.11"
  hash -r                      # 3️⃣  clear Bash’s command cache
fi

echo "🔧 installing backend deps"
cd backend && pdm install

echo "🔧 installing frontend deps"
cd ../frontend && pnpm install --frozen-lockfile
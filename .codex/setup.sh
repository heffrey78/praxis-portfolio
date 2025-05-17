#!/usr/bin/env bash
set -euo pipefail

# Install backend dependencies
echo "🔧 installing backend deps"
cd backend && pdm install --prod
cd ..

# Install frontend dependencies
echo "🔧 installing frontend deps"
cd frontend && pnpm install --frozen-lockfile
cd ..

# Install workbench dependencies
echo "🔧 installing workbench deps"
cd workbench && pnpm install --frozen-lockfile
cd ..


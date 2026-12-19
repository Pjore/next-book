#!/bin/bash
set -uo pipefail

WORKSPACE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$WORKSPACE_DIR" || exit
export PATH="$HOME/.local/bin:$PATH"

echo "Installing agent skills from apm.lock.yaml..."
apm install || echo "WARNING: apm install failed; run it manually before starting agent sessions (non-fatal)."

echo "Development startup complete."

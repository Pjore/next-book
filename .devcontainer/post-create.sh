#!/bin/bash
set -euo pipefail

WORKSPACE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$WORKSPACE_DIR"

echo "Fixing dependency volume ownership..."
sudo -n chown -R node:node "$WORKSPACE_DIR/node_modules" /pnpm/store

echo "Installing devcontainer browser tooling..."
npm install -g agent-browser@0.45.0 playwright@1.65.2
agent-browser --version
playwright install --with-deps --no-shell chromium
CHROMIUM_PATH="$(NODE_PATH="$(npm root -g)" node -p "require('playwright').chromium.executablePath()")"
mkdir -p "$HOME/.agent-browser"
node - "$CHROMIUM_PATH" "$HOME/.agent-browser/config.json" <<'NODE'
const fs = require('node:fs');
const [executablePath, filename] = process.argv.slice(2);
const config = fs.existsSync(filename) ? JSON.parse(fs.readFileSync(filename, 'utf8')) : {};
fs.writeFileSync(filename, JSON.stringify({ ...config, executablePath }) + '\n');
NODE
printf 'export AGENT_BROWSER_EXECUTABLE_PATH=%q\n' "$CHROMIUM_PATH" > "$HOME/.agent-browser/env.sh"
PROFILE_SOURCE="source \"\$HOME/.agent-browser/env.sh\""
for PROFILE in "$HOME/.bashrc" "$HOME/.zshrc"; do
	if ! grep -qxF "$PROFILE_SOURCE" "$PROFILE" 2>/dev/null; then
		echo "$PROFILE_SOURCE" >> "$PROFILE"
	fi
done

exec bash "$WORKSPACE_DIR/.dev/setup.sh"

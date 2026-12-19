#!/bin/bash
set -euo pipefail

WORKSPACE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$WORKSPACE_DIR"
export PATH="$HOME/.local/bin:$PATH"

echo "Installing system tools..."
if ! command -v rg >/dev/null 2>&1; then
	if ! (sudo -n apt-get update && sudo -n apt-get install -y --no-install-recommends ripgrep); then
		echo "WARNING: ripgrep installation failed; continuing without rg." >&2
	fi
fi

if [[ ! -f .env && -f .env.example ]]; then
	cp .env.example .env
fi

echo "Setting up git safe directories..."
if ! git config --global --get-all safe.directory | grep -Fx "$WORKSPACE_DIR" >/dev/null; then
	git config --global --add safe.directory "$WORKSPACE_DIR"
fi

echo "Configuring Git identity from GitHub..."
if ! git config --get user.name > /dev/null || ! git config --get user.email > /dev/null; then
	if GITHUB_IDENTITY="$(gh api user --jq '[.name // .login, .email // ((.id | tostring) + "+" + .login + "@users.noreply.github.com")] | @tsv' 2>/dev/null)"; then
		IFS=$'\t' read -r GITHUB_NAME GITHUB_EMAIL <<< "$GITHUB_IDENTITY"
		if ! git config --get user.name > /dev/null; then
			git config --local user.name "$GITHUB_NAME"
		fi
		if ! git config --get user.email > /dev/null; then
			git config --local user.email "$GITHUB_EMAIL"
		fi
	else
		echo "GitHub identity unavailable; authenticate gh, then run bash .dev/setup.sh to retry."
	fi
fi

echo "Configuring GitHub CLI as the Git credential helper..."
if gh auth status --hostname github.com >/dev/null 2>&1; then
	gh auth setup-git --hostname github.com
else
	echo "GitHub CLI is not authenticated; after running 'gh auth login', run 'gh auth setup-git --hostname github.com'."
fi

echo "Installing APM..."
if command -v apm >/dev/null 2>&1; then
	apm self-update || echo "WARNING: apm self-update failed; continuing with $(apm --version)." >&2
else
	curl -sSL https://aka.ms/apm-unix | sh
fi

if [[ -f package.json ]]; then
	if ! command -v pnpm >/dev/null 2>&1; then
		corepack enable --install-directory "$HOME/.local/bin" pnpm
	fi

	if [[ -d /pnpm/store && -w /pnpm/store ]]; then
		PNPM_STORE_DIR="/pnpm/store"
	else
		PNPM_STORE_DIR="${PNPM_STORE_DIR:-$HOME/.local/share/pnpm/store}"
	fi
	mkdir -p "$PNPM_STORE_DIR"
	pnpm config set store-dir "$PNPM_STORE_DIR"

	echo "Installing dependencies..."
	if [[ -f pnpm-lock.yaml ]]; then
		pnpm install --frozen-lockfile
	else
		pnpm install
	fi
fi

echo "Development setup complete."

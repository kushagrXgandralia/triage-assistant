#!/usr/bin/env bash
# Build the app, start the fake S3 and load the sample data. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"

fail() { echo "ERROR: $1" >&2; exit 1; }

command -v docker >/dev/null || fail "Docker is not installed"
docker info >/dev/null 2>&1 || fail "Docker is not running. Start Docker Desktop and try again"
[ -f ../.env ] || fail "There is no .env file. Run: cp .env.example .env   then add your Claude API key"
grep -qE '^ANTHROPIC_API_KEY=.+' ../.env || echo "WARNING: ANTHROPIC_API_KEY is empty in .env, so 'run' will not work"

mkdir -p ../runs
docker compose build --quiet triage
# Recreated each time, so the fake S3 always matches the files in data/.
docker compose up --detach --wait --force-recreate --renew-anon-volumes localstack

echo
echo "Ready. Try:"
echo "  ./local-deployment/triage.sh list"
echo "  ./local-deployment/triage.sh run 02_likely_regression"

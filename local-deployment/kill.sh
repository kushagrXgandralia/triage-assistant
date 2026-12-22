#!/usr/bin/env bash
# Stop and remove everything deploy.sh created. Your saved runs in runs/ are kept.
set -euo pipefail
cd "$(dirname "$0")"
docker compose down --volumes --rmi local --remove-orphans

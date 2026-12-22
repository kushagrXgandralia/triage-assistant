#!/usr/bin/env bash
# Run one app command in Docker, such as: ./local-deployment/triage.sh list
set -euo pipefail
tty=(); [ -t 0 ] && [ -t 1 ] || tty=(--no-TTY)
exec docker compose --progress quiet --file "$(dirname "$0")/docker-compose.yml" run --rm ${tty[@]+"${tty[@]}"} triage "$@"

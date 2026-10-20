#!/usr/bin/env bash
# ======================================================================
# (Re)start the website's development server (Vite, web-base44) on this
# machine without Docker, detached from the terminal, logging to web.log.
# Started at boot from cron (see README); it forwards /rec-api to the API.
# ======================================================================
set -euo pipefail

cd "$(dirname "$0")/.."

# Cron's PATH has no nvm: use the newest Node installed with nvm, if any.
for bin in "$HOME"/.nvm/versions/node/*/bin; do
    [[ -x "$bin/node" ]] && node_bin=$bin
done
[[ -n "${node_bin:-}" ]] && PATH="$node_bin:$PATH"

# The brackets keep pkill from matching this script's own command line.
pkill -f "[n]ode_modules/.bin/vite" || true
sleep 1

cd web-base44
setsid nohup npm run dev -- --host 127.0.0.1 --port 5173 > ../web.log 2>&1 < /dev/null &
echo "Website starting on http://localhost:5173 (log: web.log)."

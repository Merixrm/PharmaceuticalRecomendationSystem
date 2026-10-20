#!/usr/bin/env bash
# ======================================================================
# (Re)start the API on this machine without Docker, detached from the
# terminal, logging to api.log. For REFRESH_RESTART_COMMAND in .env when the
# API is not run with Docker Compose:
#   REFRESH_RESTART_COMMAND=scripts/start_api.sh
# The model is rebuilt in the background; /rec-api/health reports "ready"
# after a few minutes.
# ======================================================================
set -euo pipefail

cd "$(dirname "$0")/.."

# The brackets keep pkill from matching this script's own command line.
pkill -f "[u]vicorn api:app" || true
for _ in $(seq 1 30); do
    pgrep -f "[u]vicorn api:app" >/dev/null || break
    sleep 1
done

python=myenv/bin/python
[[ -x "$python" ]] || python=python3
MPLBACKEND=Agg setsid nohup "$python" -m uvicorn api:app --host 127.0.0.1 --port 8000 \
    > api.log 2>&1 < /dev/null &
echo "API starting (log: api.log)."

#!/usr/bin/env bash
# ======================================================================
# Refresh the data from the sales database and restart the API.
#
# Meant to run unattended (cron), for example every night:
#   30 3 * * * cd /path/to/project && scripts/refresh_data.sh >> refresh.log 2>&1
#
# 1. Opens the SSH tunnel to the database when DB_SSH_TUNNEL is set in .env
#    and the database port is not open yet (key-based login: cron can't
#    type a password), and closes it again at the end.
# 2. Runs the incremental export (src/db_export.py --incremental): read-only
#    queries; only the last EXPORT_OVERLAP_DAYS of sales and orders are read
#    again. It also regroups the products and rewrites the review list.
#    With REFRESH_EXPORT_COMMAND set (on a Docker server:
#    "docker compose run --rm refresh"), that command runs the export instead
#    of the local Python.
# 3. Restarts the API with REFRESH_RESTART_COMMAND from .env (default
#    "docker compose restart api"), so the model is rebuilt on the new data.
#
# Only one run at a time: a second run while one is busy exits at once.
# ======================================================================
set -euo pipefail

cd "$(dirname "$0")/.."

# Read a KEY=value setting: an environment variable of that name wins, then
# .env (read as text, never run as shell code), then the default.
setting() {
    local value
    value=$(grep -E "^$1=" .env 2>/dev/null | tail -n 1 | cut -d= -f2-) || true
    value=${value%\"}; value=${value#\"}; value=${value%\'}; value=${value#\'}
    printf '%s' "${!1:-${value:-$2}}"
}

log() { printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"; }

# Is something listening on host:port?
port_open() { (exec 3<>"/dev/tcp/$1/$2") 2>/dev/null; }

# A fresh clone has no Data/ yet: the first export creates its files in it.
mkdir -p Data
exec 9>"Data/.refresh.lock"
if ! flock -n 9; then
    log "Another refresh is still running; skipping this one."
    exit 0
fi

db_host=$(setting DB_HOST 127.0.0.1)
db_port=$(setting DB_PORT 6033)
tunnel=$(setting DB_SSH_TUNNEL "")
restart=$(setting REFRESH_RESTART_COMMAND "docker compose restart api")
export_command=$(setting REFRESH_EXPORT_COMMAND "")
python=$(setting REFRESH_PYTHON "")
if [[ -z "$python" ]]; then
    if [[ -x myenv/bin/python ]]; then python=myenv/bin/python; else python=python3; fi
fi

tunnel_pid=""
cleanup() {
    if [[ -n "$tunnel_pid" ]]; then
        kill "$tunnel_pid" 2>/dev/null || true
        log "Closed the SSH tunnel."
    fi
}
trap cleanup EXIT

if ! port_open "$db_host" "$db_port"; then
    if [[ -z "$tunnel" ]]; then
        log "ERROR: the database port $db_host:$db_port is not open and DB_SSH_TUNNEL is not set in .env."
        exit 1
    fi
    log "Opening the SSH tunnel ..."
    # shellcheck disable=SC2086  # DB_SSH_TUNNEL holds several ssh arguments.
    ssh -N -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 $tunnel &
    tunnel_pid=$!
    for _ in $(seq 1 30); do
        port_open "$db_host" "$db_port" && break
        if ! kill -0 "$tunnel_pid" 2>/dev/null; then
            tunnel_pid=""
            log "ERROR: the SSH tunnel could not be opened (is key-based login set up?)."
            exit 1
        fi
        sleep 1
    done
    port_open "$db_host" "$db_port" || { log "ERROR: the SSH tunnel did not open in 30 s."; exit 1; }
fi

log "Exporting the data (read-only) ..."
if [[ -n "$export_command" ]]; then
    bash -c "$export_command"
else
    "$python" src/db_export.py --incremental
    "$python" src/db_export.py --review
fi

log "Restarting the API: $restart"
bash -c "$restart"
log "Done. The website shows the new data once the API has rebuilt the model (about 13 minutes)."

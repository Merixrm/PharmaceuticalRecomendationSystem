#!/usr/bin/env bash
# ======================================================================
# Rebuild the model on the current data of the sales database.
#
# DATA_SOURCE (.env) says where the API reads its data when it builds the
# model: "database" (default) straight from the database, "csv" from the CSV
# files in Data/. This script restarts the API so that it reads current data.
# Meant to run unattended (cron), for example every night:
#   30 3 * * * cd /path/to/project && scripts/refresh_data.sh >> refresh.log 2>&1
#
# 1. Opens the SSH tunnel to the database when DB_SSH_TUNNEL is set in .env
#    and the database port is not open yet (key-based login: cron can't
#    type a password).
# 2. With DATA_SOURCE=csv only: writes the CSV files from the database
#    (src/database.py --save-csv, read-only queries; with REFRESH_EXPORT_COMMAND
#    set, e.g. "docker compose run --rm refresh" on a Docker server, that
#    command instead of REFRESH_PYTHON).
# 3. Writes Data/.rebuild and restarts the API with REFRESH_RESTART_COMMAND
#    from .env (default "docker compose restart api"). Any other start loads
#    the saved model in seconds (src/local_store.py); with Data/.rebuild the
#    API reads fresh data, saves it in Data/local_store.sqlite, retrains and
#    saves the model. If the database can't be reached, it keeps serving the
#    saved model and tries again at its next start.
# 4. Waits until REFRESH_HEALTH_URL reports the model "ready" (or "error"),
#    at most REFRESH_WAIT_MINUTES, so that a tunnel opened in step 1 stays
#    open while the API reads; then closes that tunnel again.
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

# Data/ holds the lock (and the API's feedback log).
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
data_source=$(setting DATA_SOURCE database | tr '[:upper:]' '[:lower:]')
export_command=$(setting REFRESH_EXPORT_COMMAND "")
python=$(setting REFRESH_PYTHON "")
if [[ -z "$python" ]]; then
    if [[ -x myenv/bin/python ]]; then python=myenv/bin/python; else python=python3; fi
fi
health_url=$(setting REFRESH_HEALTH_URL "http://127.0.0.1:8000/rec-api/health")
wait_minutes=$(setting REFRESH_WAIT_MINUTES 40)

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
    ssh -N -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 $tunnel 9>&- &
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

case "$data_source" in
    database) ;;
    csv)
        log "Writing the CSV files from the database (read-only) ..."
        if [[ -n "$export_command" ]]; then
            bash -c "$export_command"
        else
            "$python" src/database.py --save-csv --review
        fi
        ;;
    *) log "ERROR: DATA_SOURCE must be database or csv, not '$data_source'."; exit 1 ;;
esac

touch Data/.rebuild
log "Restarting the API ($data_source, rebuild requested): $restart"
# 9>&-: the restarted API outlives this script and must not inherit the
# lock, or every later refresh (cron's too) would be skipped.
bash -c "$restart" 9>&-

# The model's status ("loading", "ready" or "error"), or "down" while the API
# does not answer yet.
status() {
    curl -fsS --max-time 5 "$health_url" 2>/dev/null \
        | sed -n 's/.*"status" *: *"\([a-z]*\)".*/\1/p' | grep . || echo down
}

log "Waiting for the API to read the database and rebuild the model ($health_url) ..."
deadline=$(( $(date +%s) + wait_minutes * 60 ))
while :; do
    state=$(status)
    case "$state" in
        ready)
            # "built": retrained on fresh data; "saved": the database was not
            # reachable and the API serves the previous model.
            model=$(curl -fsS --max-time 10 "${health_url%/health}/meta" 2>/dev/null \
                | sed -n 's/.*"model" *: *"\([a-z]*\)".*/\1/p')
            if [[ "$model" == built ]]; then
                log "Done: the model was rebuilt on the current data."; exit 0
            fi
            log "WARNING: the API serves the previously saved model (the rebuild failed; see its log)."
            exit 1 ;;
        error) log "ERROR: the API reports an error; see its log and $health_url."; exit 1 ;;
    esac
    if (( $(date +%s) >= deadline )); then
        log "ERROR: the model was not ready after $wait_minutes minutes (status: $state)."
        exit 1
    fi
    sleep 20
done

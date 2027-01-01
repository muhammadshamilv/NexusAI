#!/usr/bin/env bash
# One command to run NexusAI on your Mac.
#
#   bash nexus.sh start     start everything (Docker, Django, the web page, the AI worker)
#   bash nexus.sh stop      stop everything
#   bash nexus.sh restart   stop, then start (use it after changing server code)
#   bash nexus.sh status    show what is running
#   bash nexus.sh logs      show the last lines of each log
#
# It only starts the same four things you used to start in separate windows.
# Process ids and logs live in the git-ignored folder .run/
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN="$ROOT/.run"
LOGS="$RUN/logs"
mkdir -p "$LOGS"
cd "$ROOT" || exit 1

say() { printf '%s\n' "$*"; }

alive() { [ -f "$RUN/$1.pid" ] && kill -0 "$(cat "$RUN/$1.pid")" 2>/dev/null; }

port_busy() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

# A program started by `uv run` or `npm run` has children, so stop the whole family.
kill_tree() {
  local pid=$1 signal=$2 child
  for child in $(pgrep -P "$pid" 2>/dev/null); do kill_tree "$child" "$signal"; done
  kill "-$signal" "$pid" 2>/dev/null || true
}

stop_one() {
  local name=$1
  if ! alive "$name"; then rm -f "$RUN/$name.pid"; say "  $name: was not running"; return; fi
  local pid
  pid=$(cat "$RUN/$name.pid")
  kill_tree "$pid" TERM
  for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
  if kill -0 "$pid" 2>/dev/null; then kill_tree "$pid" KILL; fi
  rm -f "$RUN/$name.pid"
  say "  $name: stopped"
}

start_one() {
  local name=$1 dir=$2
  shift 2
  if alive "$name"; then say "  $name: already running"; return; fi
  ( cd "$dir" || exit 1; nohup "$@" >"$LOGS/$name.log" 2>&1 </dev/null & echo $! >"$RUN/$name.pid" )
  say "  $name: started"
}

wait_for() { # wait_for "what" seconds command...
  local what=$1 seconds=$2
  shift 2
  for _ in $(seq 1 "$seconds"); do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  say "  $what did not show up in $seconds seconds."
  return 1
}

worker_ready() { grep -q "ready\." "$LOGS/worker.log" 2>/dev/null; }

do_start() {
  say "Starting NexusAI..."
  if ! docker info >/dev/null 2>&1; then
    say "Docker is not running. Open the Docker app, wait until it says it is running, then try again."
    exit 1
  fi
  # If you still have the old Terminal windows open, they hold these doors. Close them first.
  if ! alive django && port_busy 8000; then say "Port 8000 is already in use. Press Ctrl+C in your old Django window, then try again."; exit 1; fi
  if ! alive vite && port_busy 5173; then say "Port 5173 is already in use. Press Ctrl+C in your old web page window, then try again."; exit 1; fi
  if ! alive worker && pgrep -f "celery -A nexus worker" >/dev/null 2>&1; then
    say "An AI worker is already running in an old window. Press Ctrl+C there, then try again."; exit 1
  fi

  say "Docker (database, Redis, web door):"
  docker compose up -d >"$LOGS/docker.log" 2>&1 || { say "  Docker could not start. See .run/logs/docker.log"; exit 1; }
  wait_for "The database" 40 docker compose exec -T db pg_isready -U nexus -d nexus || exit 1

  say "Updating the database (migrate):"
  if ! uv run --project server python server/src/manage.py migrate --noinput >"$LOGS/migrate.log" 2>&1; then
    say "  migrate failed:"; tail -n 8 "$LOGS/migrate.log"; exit 1
  fi
  say "  done"

  say "Programs:"
  start_one django "$ROOT" uv run --project server python server/src/manage.py runserver 8000
  start_one vite "$ROOT/client" npm run dev
  start_one worker "$ROOT/server/src" uv run --project ../ --group worker celery -A nexus worker --concurrency=1 -l INFO

  wait_for "Django" 60 curl -fs http://localhost:8000/api/health || exit 1
  wait_for "The web page" 60 curl -fs http://localhost:8080 || exit 1
  say "The AI worker is loading its models (this can take a minute)..."
  # The worker is slower to say "ready" than the other programs. Not seeing the word is not a failure.
  if ! wait_for "The AI worker ready line" "${NEXUS_WORKER_WAIT:-90}" worker_ready; then
    if alive worker; then say "  The worker is running, so you can go ahead. If a reading stays on Waiting, run: bash nexus.sh logs"; else say "  The worker stopped. Run: bash nexus.sh logs"; exit 1; fi
  fi

  say ""
  say "NexusAI is ready: http://localhost:8080"
  say "When you are done: bash nexus.sh stop"
  command -v open >/dev/null 2>&1 && open http://localhost:8080 || true
}

do_stop() {
  say "Stopping NexusAI..."
  if alive worker && grep -q "Task .* received" "$LOGS/worker.log" 2>/dev/null; then
    say "  (If a video was still being read, press Read again on it later.)"
  fi
  stop_one worker
  stop_one vite
  stop_one django
  say "Docker:"
  docker compose stop >"$LOGS/docker.log" 2>&1 && say "  stopped" || say "  Docker was not running"
  say "Everything is stopped."
}

do_status() {
  for name in django vite worker; do
    if alive "$name"; then say "  $name: running"; else say "  $name: stopped"; fi
  done
  if curl -fs http://localhost:8000/api/health >/dev/null 2>&1; then say "  server health: ok"; else say "  server health: not answering"; fi
  if curl -fs http://localhost:8080 >/dev/null 2>&1; then say "  web page: http://localhost:8080 (open)"; else say "  web page: not answering"; fi
}

do_logs() {
  for name in django vite worker migrate docker; do
    say "===== $name ====="
    tail -n 15 "$LOGS/$name.log" 2>/dev/null || say "(no log yet)"
  done
}

case "${1:-}" in
  start) do_start ;;
  stop) do_stop ;;
  restart) do_stop; do_start ;;
  status) do_status ;;
  logs) do_logs ;;
  *) say "Use one of: start, stop, restart, status, logs"; exit 1 ;;
esac

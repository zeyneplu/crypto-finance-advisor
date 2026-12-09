#!/usr/bin/env bash
# One command to run the whole app locally:
#   ./scripts/dev.sh              # live CoinGecko prices
#   ./scripts/dev.sh --fixtures   # offline, synthetic prices
# Sets up .venv and frontend/node_modules on first run, then starts the Flask
# API on :5000 and the Vite dev server on :5173. Ctrl-C stops both.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "${1:-}" in
  --fixtures) export MARKET_DATA_MODE=fixtures ;;
  "") ;;
  *) echo "usage: $0 [--fixtures]" >&2; exit 64 ;;
esac

for port in 5000 5173; do
  if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
    echo "Port $port is already in use. Stop whatever is running there first." >&2
    exit 1
  fi
done

if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "Creating Python virtualenv in .venv ..."
  python3 -m venv "$ROOT/.venv"
fi
"$ROOT/.venv/bin/pip" install -q -r "$ROOT/backend/requirements.txt"

if [ ! -d "$ROOT/frontend/node_modules" ]; then
  echo "Installing frontend dependencies ..."
  (cd "$ROOT/frontend" && npm ci --no-audit --no-fund)
fi

(cd "$ROOT/backend" && exec "$ROOT/.venv/bin/flask" --app wsgi run --port 5000) &
API=$!
(cd "$ROOT/frontend" && exec node node_modules/vite/bin/vite.js --port 5173 --strictPort) &
WEB=$!

stop() {
  trap - INT TERM EXIT
  kill "$API" "$WEB" 2>/dev/null || true
  wait "$API" "$WEB" 2>/dev/null || true
}
trap stop INT TERM EXIT

echo
echo "API:      http://localhost:5000/api/health   (market data: ${MARKET_DATA_MODE:-live})"
echo "Frontend: http://localhost:5173"
echo "Press Ctrl-C to stop both."
# Exit (and stop the other one) as soon as either server stops.
wait -n "$API" "$WEB"

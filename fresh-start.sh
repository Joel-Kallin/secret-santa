#!/usr/bin/env bash
# Starts a fresh game: stops the server if it is running, moves data/ aside as a
# backup, and starts the server again with an empty game.
#
#   ./fresh-start.sh
#
# The old game is not deleted. It is in backup-<date>-data/ next to this script;
# to go back to it, stop the server and move that folder back to data/.
# SANTA_PORT, SANTA_HOST_KEY and SANTA_PUBLIC_URL are passed on to the server.

set -euo pipefail

cd "$(dirname "$0")"
port="${SANTA_PORT:-8080}"

# --- stop the server, if it is running ---------------------------------------

listening_on_the_port="$(lsof -ti "tcp:${port}" -sTCP:LISTEN || true)"

for pid in ${listening_on_the_port}; do
  command_line="$(ps -o command= -p "${pid}" || true)"
  is_the_game_server=false
  [[ "${command_line}" == *server.py* ]] && is_the_game_server=true

  if ! ${is_the_game_server}; then
    echo "Port ${port} is used by something that is not the game server:" >&2
    echo "  ${command_line}" >&2
    echo "Stop it yourself, or pick another port with SANTA_PORT." >&2
    exit 1
  fi

  echo "Stopping the game server (process ${pid})."
  kill "${pid}"
  for _ in $(seq 1 50); do
    kill -0 "${pid}" 2>/dev/null || break
    sleep 0.1
  done
  if kill -0 "${pid}" 2>/dev/null; then
    echo "It did not stop. Not touching data/." >&2
    exit 1
  fi
done

# --- move the old game aside ---------------------------------------------------

if [[ -d data ]]; then
  backup="backup-$(date +%Y-%m-%d-%H%M%S)-data"
  mv data "${backup}"
  echo "Moved the old game to ${backup}/"
else
  echo "No data/ folder, so nothing to back up."
fi

# --- start fresh -----------------------------------------------------------------

echo "Starting a fresh game. Press Ctrl+C to stop."
exec python3 -u server.py

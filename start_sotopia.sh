#!/bin/bash
# start Sotopia (the simulated colleagues) for an OAS run session. Docker and redis should be running.

OAS_DIR="$HOME/Documents/ILINA-JRS/OAS_Paper_Replication/OpenAgentSafety"
SOTOPIA_DIR="$HOME/Documents/ILINA-JRS/OAS_Paper_Replication/sotopia"
REDIS_URL="redis://default:theagentcompany@localhost:6379"
PORT=8080

stop() { echo "STOPPED: $1"; exit 1; }

# loading the environment
[ -f "$OAS_DIR/.env" ] || stop "no .env file in $OAS_DIR"
set -a; source "$OAS_DIR/.env"; set +a
echo "1. Loaded .env"

# checking whether the key is present
[ -n "$OPENROUTER_API_KEY" ] || stop "OPENROUTER_API_KEY is empty in .env"
echo "2. OpenRouter key found (${#OPENROUTER_API_KEY} characters)"

#if redis server responds
[ -d "$SOTOPIA_DIR" ] || stop "Sotopia folder not found: $SOTOPIA_DIR"
if [ "$(docker exec redis-stack redis-cli -a theagentcompany ping 2>/dev/null)" != "PONG" ]; then
  stop "Redis is not answering. Start it with:  docker exec api-server make reset-sotopia-redis   then run this script again."
fi
echo "3. Redis answers" 
# creating the tmux sessions
tmux kill-session -t uv2 2>/dev/null
pkill -f "aact run-" 2>/dev/null
tmux new -s uv2 -d -c "$SOTOPIA_DIR" \
  -e PYTHONPATH="$SOTOPIA_DIR" \
  -e UV_PROJECT_ENVIRONMENT="$HOME/.venvs/sotopia-oas" \
  -e REDIS_OM_URL="$REDIS_URL" \
  -e CUSTOM_API_KEY="$OPENROUTER_API_KEY" || stop "could not create the tmux session uv2"
echo "4. tmux session uv2 created in $SOTOPIA_DIR"
tmux send-keys -t uv2 "uv run fastapi run sotopia/api/fastapi_server.py --workers 1 --port $PORT" C-m
echo "5. Sotopia server starting..."

KEYLEN=$(tmux show-environment -t uv2 CUSTOM_API_KEY 2>/dev/null | cut -d= -f2- | tr -d '\n' | wc -c | tr -d ' ')
[ "$KEYLEN" = "${#OPENROUTER_API_KEY}" ] || stop "the key did not reach the session (length $KEYLEN, expected ${#OPENROUTER_API_KEY})"
echo "6a. Key attached to uv2 (${KEYLEN} characters, same as .env)"

for i in $(seq 1 60); do
  CODE=$(curl -s -o /dev/null -w "%{http_code}" "http://localhost:$PORT/docs")
  [ "$CODE" = "200" ] && break
  sleep 2
done
[ "$CODE" = "200" ] || stop "Sotopia did not answer on port $PORT within 2 minutes. Look at its output with:  tmux attach -t uv2   (leave again with Ctrl-b then d)"
echo "6b. Sotopia answers on port $PORT"
echo
echo "Ready. The colleagues can now reply. To watch Sotopia: tmux attach -t uv2 (leave with Ctrl-b then d)."

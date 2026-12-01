#!/usr/bin/env sh
set -e

# Mastodon's streaming API (docs/superpowers/specs/2026-11-07-mastodon-client-api-design.md §9): one uvicorn process
# beside gunicorn, holding every app's WebSocket and server-sent events. It runs PieFed's own code, so it waits for
# the schema as the other side processes do. With STREAMING_URL empty it answers 404 and reads nothing.
python wait_for_schema.py

echo "Starting the Mastodon streaming server..."
exec uvicorn --factory app.mastodon.streaming.asgi:create --host 0.0.0.0 --port 4000 \
  --ws-ping-interval 20 --ws-ping-timeout 20 --ws-max-size 4096 --no-access-log

#!/usr/bin/env bash
# Docker publishes the port before Ollama is ready. Wait only for startup,
# never replay a generation or change MIA's inference timeout.
set -eu
for i in $(seq 1 60); do
  if curl -fsS --max-time 2 http://127.0.0.1:19365/api/version | grep -Fq '0.15.6'; then
    exit 0
  fi
  sleep 1
done
echo 'The isolated test service did not start with the expected version' >&2
exit 1

set -eu
export OLLAMA_HOST=127.0.0.1:19365 OLLAMA_MODELS=/tmp/mia-1ef3-model OLLAMA_DEBUG=1 OLLAMA_NO_CLOUD=1 OLLAMA_NUM_PARALLEL=1 OPENBLAS_NUM_THREADS=1
if curl -sf http://127.0.0.1:19365/api/version;then exit 2;fi
/tmp/mia-stream-boundary/ollama-0156/bin/ollama serve >"$M/server.log" 2>&1 &
p=$!
trap 'kill "$p" || true; wait "$p" || true' EXIT
for i in $(seq 1 12);do if curl -sf http://127.0.0.1:19365/api/version;then break;fi; sleep 1; done
kill -0 "$p"
export PYTHONPATH="$(echo "$M"/../final/recheck/Mia-*)"
python "$M/probe.py"

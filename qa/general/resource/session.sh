#!/usr/bin/env bash
set -euo pipefail

test "$GITHUB_ACTIONS" = true
test "$RUNNER_ENVIRONMENT" = github-hosted
test "$(id -u)" -ne 0
if pgrep -x 'ollama|llama-server' >/dev/null; then exit 1; fi
# The manager creates a fresh service. The workload runs as the runner user,
# with only loopback networking and no inherited Actions access tokens.
sudo systemd-run --wait --pipe --collect --quiet --service-type=exec \
  --uid="$(id -un)" --working-directory="$RUNNER_TEMP/frozen" \
  -p NoNewPrivileges=yes -p PrivateNetwork=yes -p RuntimeMaxSec=300 \
  -p CPUAccounting=yes -p CPUQuota=400% -p AllowedCPUs=0-3 \
  -p MemoryAccounting=yes -p MemoryMax=8G -p MemorySwapMax=0 \
  /usr/bin/env -i PATH="$PATH" LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" LANG=C.UTF-8 \
  HOME="$RUNNER_TEMP" TMPDIR="$RUNNER_TEMP" APP_CHECKPOINT="$APP_CHECKPOINT" \
  HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
  GITHUB_ACTIONS=true GITHUB_RUN_ID="$GITHUB_RUN_ID" GITHUB_SHA="$GITHUB_SHA" \
  /usr/bin/xvfb-run -a "$(command -v python)" -IB \
  "$GITHUB_WORKSPACE/qa/general/resource/study.py" "$RUNNER_TEMP" "$@"
if pgrep -x 'ollama|llama-server' >/dev/null; then exit 1; fi

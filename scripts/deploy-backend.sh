#!/usr/bin/env bash
# On-host deployment, invoked manually after CI; preserve the previous image for rollback.
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: deploy-backend.sh IMMUTABLE_IMAGE ENV_FILE' >&2; exit 1; }
image="$1"
container="${DEPLOY_CONTAINER:-chatbox-backend}"
data_volume="${DEPLOY_DATA_VOLUME:-chatbox-data}"
model_volume="${DEPLOY_MODEL_VOLUME:-chatbox-models}"
# Loopback only: the host nginx terminates HTTPS and is the single public entry.
bind="${DEPLOY_BIND:-127.0.0.1:8000:8000}"
# Keep a runaway upload from taking the host down; the remainder spills into swap.
memory="${DEPLOY_MEMORY:-700m}"
memory_swap="${DEPLOY_MEMORY_SWAP:-1700m}"
wait_seconds="${DEPLOY_WAIT_SECONDS:-180}"
[[ "$wait_seconds" =~ ^[0-9]+$ ]] || { echo 'Invalid readiness timeout.' >&2; exit 1; }
env_file="$2"
[[ -f "$env_file" ]] || { echo 'Missing environment file.' >&2; exit 1; }
# Only this application's container is replaced. Never remove the data volume.
previous=''
if docker container inspect "$container" >/dev/null 2>&1; then
  previous="$(docker inspect --format '{{.Image}}' "$container")"
fi
docker volume create "$data_volume" >/dev/null
docker volume create "$model_volume" >/dev/null
run_image() {
  docker run -d --restart unless-stopped --name "$container" \
    --env-file "$env_file" -e DATA_DIR=/data -e HF_HOME=/cache/huggingface \
    -e FORWARDED_ALLOW_IPS="${DEPLOY_PROXY_IPS:-172.16.0.0/12}" \
    --memory "$memory" --memory-swap "$memory_swap" \
    --log-opt max-size=10m --log-opt max-file=3 \
    -v "$data_volume:/data" -v "$model_volume:/cache/huggingface" -p "$bind" "$1" >/dev/null
}
ready() {
  for ((i=0;i<wait_seconds;i++)); do
    if [[ "$(docker inspect --format '{{.State.Health.Status}}' "$container" 2>/dev/null)" == healthy ]]; then return 0; fi
    sleep 1
  done
  return 1
}
# Require a locally built immutable image before interrupting the old container.
target="$(docker image inspect --format '{{.Id}}' "$image")"
if [[ -n "$previous" ]]; then
  docker tag "$previous" "$container:previous"
  docker stop "$container" >/dev/null
  docker rm "$container" >/dev/null
fi
if run_image "$target" && ready; then
  echo "Deployment healthy: $image"
else
  echo 'Readiness failed; restoring previous image.' >&2
  docker rm -f "$container" >/dev/null 2>&1 || true
  if [[ -n "$previous" ]]; then
    run_image "$previous"
    ready || { echo 'Rollback also failed; inspect container logs and restore data backup if needed.' >&2; exit 1; }
  fi
  exit 1
fi

#!/usr/bin/env bash
# Restore to a NEW volume; never overwrite the live volume automatically.
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: scripts/restore.sh ARCHIVE NEW_VOLUME' >&2; exit 1; }
archive="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
volume="$2"
[[ "$volume" =~ ^askmydocs-restore-[a-zA-Z0-9_-]+$ ]] || { echo 'Volume must start with askmydocs-restore-' >&2; exit 1; }
if docker volume inspect "$volume" >/dev/null 2>&1; then echo 'Refusing to overwrite an existing volume.' >&2; exit 1; fi
[[ -f "$archive.sha256" ]] || { echo 'Missing checksum file.' >&2; exit 1; }
if command -v shasum >/dev/null; then (cd "$(dirname "$archive")" && shasum -a 256 -c "$(basename "$archive").sha256");
else (cd "$(dirname "$archive")" && sha256sum -c "$(basename "$archive").sha256"); fi
cd "$(dirname "$0")/.."
image="${BACKEND_IMAGE:-askmydocs-backend:latest}"
docker image inspect "$image" >/dev/null
docker volume create "$volume" >/dev/null
docker run --rm --user 0 --entrypoint python -v "$volume:/restore" -v "$archive:/backup.tar.gz:ro" "$image" -c \
 'import tarfile,os; archive=tarfile.open("/backup.tar.gz"); archive.extractall("/restore",filter="data"); os.chown("/restore",10001,10001); [(os.chown(root,10001,10001),[os.chown(os.path.join(root,name),10001,10001) for name in dirs+files]) for root,dirs,files in os.walk("/restore")]; print("Restored snapshot under /restore/data")'
echo "Snapshot restored to $volume (data subdirectory). Inspect it before switching services; see docs/operations.md."

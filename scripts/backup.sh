#!/usr/bin/env bash
# Offline snapshot: stop all writes before archiving SQLite and Chroma together.
set -euo pipefail
cd "$(dirname "$0")/.."
backup_dir="${1:-backups}"
mkdir -p "$backup_dir"
backup_dir="$(cd "$backup_dir" && pwd)"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
archive="data-$stamp.tar.gz"
[[ ! -e "$backup_dir/$archive" ]] || { echo 'Backup already exists.' >&2; exit 1; }
running="$(docker compose ps --status running -q backend)"
restart_backend() { [[ -z "$running" ]] || docker compose start backend >/dev/null; }
trap restart_backend EXIT
[[ -z "$running" ]] || docker compose stop backend >/dev/null
docker compose run --rm --no-deps -T --user 0 --entrypoint python -v "$backup_dir:/backup" backend -c \
 'import sys,tarfile; from pathlib import Path; target=Path("/backup")/sys.argv[1]; archive=tarfile.open(target,"w:gz"); archive.add("/data",arcname="data"); archive.close()' "$archive"
# The archive contains private session data. Keep it outside Git and restrict access.
chmod 600 "$backup_dir/$archive"
if command -v shasum >/dev/null; then (cd "$backup_dir" && shasum -a 256 "$archive" > "$archive.sha256");
else (cd "$backup_dir" && sha256sum "$archive" > "$archive.sha256"); fi
echo "Created $backup_dir/$archive"

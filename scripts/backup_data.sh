#!/bin/sh
set -eu

APP_DIR="${APP_DIR:-/opt/ai-card-mvp}"
DATA_DIR="${DATA_DIR:-$APP_DIR/data}"
BACKUP_DIR="${BACKUP_DIR:-$APP_DIR/backups}"
STAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$BACKUP_DIR"

if [ ! -f "$DATA_DIR/db.json" ]; then
  echo "No db.json found at $DATA_DIR/db.json"
  exit 0
fi

cp "$DATA_DIR/db.json" "$BACKUP_DIR/db-$STAMP.json"
echo "Backup written to $BACKUP_DIR/db-$STAMP.json"

#!/usr/bin/env bash
# Run on your own machine:  prototype/deploy/send.sh USER@SERVER_IP
# Copies what the portal needs to the server. Never copies .env files, virtual environments,
# or backups, and never deletes the server's own .env or backups.
set -euo pipefail
host="${1:?usage: send.sh USER@SERVER_IP}"
here="$(cd "$(dirname "$0")/.." && pwd)"
ssh "$host" 'mkdir -p ~/portal/prototype'
for folder in workflow model ontology rules contract assessment checks deploy; do
  rsync -az --delete \
    --exclude '.env' --exclude '.venv' --exclude '__pycache__' --exclude '*.pyc' \
    --exclude 'backups' --exclude 'dump.sql' \
    "$here/$folder/" "$host:portal/prototype/$folder/"
done
echo "Sent. On the server:  cd ~/portal/prototype/deploy"

#!/usr/bin/env bash
# Run once on the server, in this folder:  ./setup.sh SERVER_IP
# Writes .env with random secrets. Keep that file: the database is set up with these
# passwords, and a new .env would not match it.
set -euo pipefail
cd "$(dirname "$0")"
ip="${1:?usage: ./setup.sh SERVER_IP}"
if [ -e .env ]; then
  echo ".env already exists. Leave it alone unless you are starting again from nothing." >&2
  exit 1
fi
rand() { openssl rand -hex 24; }
umask 077
cat > .env <<ENV
SERVER_IP=$ip
OWNER_DB_PASSWORD=$(rand)
APP_DB_PASSWORD=$(rand)
SECRET_KEY=$(rand)
ENV
mkdir -p backups
echo "Wrote .env. Next: ./portal.sh up"

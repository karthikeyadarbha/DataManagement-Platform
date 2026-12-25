#!/usr/bin/env bash
# Run on your own machine, with the local portal running:  prototype/deploy/move-data.sh USER@SERVER_IP
# Copies the local portal's database (items, approvals, comments, check results) to the server,
# replacing what is there. The made-up users come across too, and are locked on the server.
set -euo pipefail
host="${1:?usage: move-data.sh USER@SERVER_IP}"
dump="$(mktemp)"
trap 'rm -f "$dump"' EXIT
docker exec portal-db-1 pg_dump -U workflow_owner -d workflow --clean --if-exists --no-owner --no-acl > "$dump"
echo "Dumped $(wc -c < "$dump" | tr -d ' ') bytes. Restoring on $host (this replaces the server's data)."
ssh "$host" 'cd ~/portal/prototype/deploy && ./portal.sh restore' < "$dump"

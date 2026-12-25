#!/usr/bin/env bash
# Run on the server, in this folder. One place for everything you do to the portal.
#
#   ./portal.sh up                         build and start (also after a new ./send.sh)
#   ./portal.sh status | logs | stop
#   ./portal.sh sync                       load new or reworded rules and terms as DRAFTS (after ./send.sh)
#   ./portal.sh users add NAME ROLE [OWNER]   ROLE: viewer, steward or approver;
#                                              an approver needs OWNER, e.g. "Head of Commercial Lending"
#   ./portal.sh users list
#   ./portal.sh users lock-demo            stop the made-up users (steward, approver-...) signing in
#   ./portal.sh backup                     dump the database now into backups/
#   ./portal.sh restore < dump.sql         replace the database with a dump (move-data.sh does this)
set -euo pipefail
cd "$(dirname "$0")"
[ -e .env ] || { echo "No .env here. Run ./setup.sh SERVER_IP first." >&2; exit 1; }
dc() { docker compose "${PROJECT_FLAG[@]}" "$@"; }
PROJECT_FLAG=()
[ -n "${PORTAL_PROJECT:-}" ] && PROJECT_FLAG=(-p "$PORTAL_PROJECT")   # only for testing on one machine
sql() { dc exec -T db psql -U workflow_owner -d workflow -v ON_ERROR_STOP=1 "$@"; }

case "${1:-}" in
  up)      dc up -d --build ;;
  status)  dc ps ;;
  logs)    dc logs --tail 100 -f "${2:-web}" ;;
  sync)    dc run --rm -T init python manage.py sync ;;
  stop)    dc stop ;;   # never "down -v": that would erase the database
  users)
    case "${2:-}" in
      add)
        [ $# -ge 4 ] || { echo "usage: ./portal.sh users add NAME ROLE [OWNER]" >&2; exit 1; }
        args=(add-user "$3" --role "$4"); [ -n "${5:-}" ] && args+=(--owner "$5")
        dc run --rm init python manage.py "${args[@]}" ;;
      list)
        sql -c "SELECT username, role, owner_role, (password_hash LIKE 'pbkdf2\$1\$%') AS locked FROM users WHERE role <> 'drafter' ORDER BY role, username" ;;
      lock-demo) dc run --rm -T init python manage.py lock-demo-users ;;
      *) echo "usage: ./portal.sh users add|list|lock-demo" >&2; exit 1 ;;
    esac ;;
  backup)
    f="backups/workflow-$(date +%Y%m%d-%H%M%S)-manual.sql"
    dc exec -T db pg_dump -U workflow_owner -d workflow > "$f.part" && mv "$f.part" "$f" && echo "wrote $f" ;;
  restore)
    [ -t 0 ] && { echo "Give it the dump:  ./portal.sh restore < dump.sql" >&2; exit 1; }
    dc up -d db
    dc stop web >/dev/null 2>&1 || true
    sql < /dev/stdin >/dev/null
    dc run --rm -T init python manage.py init      # grants for the app user, after the restore
    dc run --rm -T init python manage.py lock-demo-users
    dc up -d --build
    echo "Restored. The made-up users are locked: add your own with ./portal.sh users add." ;;
  *) sed -n 2,13p "$0"; exit 1 ;;
esac

#!/bin/sh
# Run any `astro dev` command for this project: ./astro.sh start | stop | restart | logs ...
# Sets PROTOTYPE_DIR (the prototype folder on this Mac) for docker-compose.override.yml,
# and starts on the fixed port in .astro/config.yaml (8088) rather than a random one.
cd "$(dirname "$0")" || exit 1
PROTOTYPE_DIR="$(cd .. && pwd)"
export PROTOTYPE_DIR
case "$1" in
  start) exec astro dev "$@" --no-proxy --no-browser ;;
  *) exec astro dev "$@" ;;
esac

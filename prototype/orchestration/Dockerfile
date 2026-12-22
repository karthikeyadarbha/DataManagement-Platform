FROM astrocrpublic.azurecr.io/runtime:3.4-2

# The rules change flow runs refresh.py, which backs up and loads the portal with
# `docker compose`. Only the Docker command line is needed here; the daemon is Docker
# Desktop's, reached through the socket that docker-compose.override.yml mounts.
USER root
RUN set -e; arch="$(uname -m)"; \
    curl -fsSL "https://download.docker.com/linux/static/stable/${arch}/docker-27.3.1.tgz" \
      | tar xz -C /usr/local/bin --strip-components=1 docker/docker; \
    mkdir -p /usr/local/lib/docker/cli-plugins; \
    curl -fsSL -o /usr/local/lib/docker/cli-plugins/docker-compose \
      "https://github.com/docker/compose/releases/download/v2.29.7/docker-compose-linux-${arch}"; \
    chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
USER astro

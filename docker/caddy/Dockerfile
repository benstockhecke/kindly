FROM caddy:2.11.9-alpine
# The Caddyfiles are baked into the image: with a remote Docker context, bind
# mounts would refer to the remote host, not to this repository.
# Caddyfile: development; Caddyfile.release: staging and production (ADR-0072).
COPY Caddyfile Caddyfile.release maintenance.caddy /etc/caddy/
# The maintenance volume (ADR-0146): written by web (user kindly, uid 10001), read here. Whichever container
# mounts the new, empty volume first gives it this folder's owner.
RUN mkdir -p /srv/maintenance && chown 10001 /srv/maintenance

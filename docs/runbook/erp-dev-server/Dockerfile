# syntax=docker/dockerfile:1
# ClickNBalance (InovixLabs/erpnext, branch develop) on Frappe develop.
# Follows frappe_docker images/layered/Containerfile; differs in two ways:
#  - Frappe is pinned to FRAPPE_COMMIT (bump it when the fork is synced with upstream ERPNext)
#  - the app layer rebuilds whenever InovixLabs/erpnext develop moves (the ADD line)

FROM frappe/build:develop AS builder

ARG FRAPPE_COMMIT=53b4eee6f8fe47d4ab9cbc5e840e1c2ac3057ed6
ARG APP_REPO=https://github.com/InovixLabs/erpnext
ARG APP_BRANCH=develop

USER frappe

RUN git init -q /tmp/frappe && cd /tmp/frappe \
  && git remote add origin https://github.com/frappe/frappe \
  && git fetch -q --depth 1 origin ${FRAPPE_COMMIT} \
  && git checkout -q -b develop FETCH_HEAD \
  && cd /home/frappe \
  && bench init \
    --frappe-branch=develop \
    --frappe-path=/tmp/frappe \
    --no-procfile \
    --no-backups \
    --skip-redis-config-generation \
    --verbose \
    /home/frappe/frappe-bench \
  && rm -rf /tmp/frappe

# Cache key only: this layer changes when the branch head changes, so the next RUN reruns.
ADD ${APP_REPO}.git#${APP_BRANCH} /tmp/app-ref

RUN cd /home/frappe/frappe-bench \
  && bench get-app --branch=${APP_BRANCH} --resolve-deps erpnext ${APP_REPO} \
  && printf '{"frappe":"%s","erpnext":"%s"}\n' "${FRAPPE_COMMIT}" "$(git -C apps/erpnext rev-parse --verify HEAD)" > app-revisions.json \
  && echo "{}" > sites/common_site_config.json \
  && find apps -mindepth 1 -path "*/.git" | xargs rm -fr \
  && chmod -R g=u /home/frappe/frappe-bench

FROM frappe/base:develop AS backend

USER frappe

COPY --from=builder --chown=frappe:0 /home/frappe/frappe-bench /home/frappe/frappe-bench

WORKDIR /home/frappe/frappe-bench

# Built assets live in the image, not in the sites volume, so a new image brings new assets.
RUN chmod g=u /home/frappe/frappe-bench \
  && cp -r /home/frappe/frappe-bench/sites/assets /home/frappe/frappe-bench/assets \
  && rm -rf /home/frappe/frappe-bench/sites/assets

VOLUME [ "/home/frappe/frappe-bench/sites", "/home/frappe/frappe-bench/logs" ]

USER root

COPY --chmod=755 <<'SH' /usr/local/bin/entrypoint.sh
#!/bin/bash
set -e
umask 0002
ASSETS_PATH="/home/frappe/frappe-bench/sites/assets"
BAKED_PATH="/home/frappe/frappe-bench/assets"
rm -rf "$ASSETS_PATH"
mkdir -p "$(dirname "$ASSETS_PATH")"
ln -s "$BAKED_PATH" "$ASSETS_PATH"
exec "$@"
SH

COPY --chmod=755 <<'SH' /usr/local/bin/start.sh
#!/bin/bash
set -e
exec /home/frappe/frappe-bench/env/bin/gunicorn \
  --chdir=/home/frappe/frappe-bench/sites \
  --bind=0.0.0.0:8000 \
  --threads="${GUNICORN_THREADS:-4}" \
  --workers="${GUNICORN_WORKERS:-2}" \
  --worker-class=gthread \
  --worker-tmp-dir=/dev/shm \
  --timeout="${GUNICORN_TIMEOUT:-120}" \
  --preload \
  frappe.app:application
SH

# runtime dir of the Flow daemon; a named volume mounted here inherits this owner
RUN install -d -o frappe -m 700 /home/frappe/frappe-bench/flow-server

USER frappe
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["start.sh"]

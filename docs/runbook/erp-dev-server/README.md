# Runbook: ClickNBalance ERP dev server

The dev deployment of this repo (ClickNBalance, a rebrand of ERPNext) at **https://erp.inovixlabs.com**.
Last updated 2026-12-12.

This repo is public. Nothing here is a secret: passwords and tokens live only in Dokploy, and server
access details (SSH user, Dokploy address) are kept out on purpose. Ask the team for them.

## At a glance

| What | Where |
| --- | --- |
| Site | `https://erp.inovixlabs.com` (Frappe site name `erp.inovixlabs.com`) |
| Code | `InovixLabs/erpnext`, branch `develop`, on Frappe `develop` pinned to one commit |
| Host | The Inovix Labs Dokploy server (Docker, Traefik, Let's Encrypt), shared with other projects |
| Dokploy | Project **ClickNBalance ERP** → environment **dev** → compose service **erp** (app name `clicknbalance-erp-zshduv`) |
| DNS | A record `erp` → the server, at Namecheap (`inovixlabs.com`) |
| Deploy files | Dokploy: the compose file and a file mount `Dockerfile`. Copies here: [`docker-compose.yml`](docker-compose.yml), [`Dockerfile`](Dockerfile) |
| Image | `clicknbalance-erp:dev`, built on the server at deploy time (about 7 GB) |
| Email | Send-only relay `mail-relay:587` on the same server, sender `notifications@mail.inovixlabs.com` |
| AI assistant (Flow) | `flow-server` service; model provider and model are set in the app |

The project is separate from the older Dokploy project "ClickNBalance" (a different app with Postgres).
Nothing in this stack touches it, and nothing here should.

## How it is built

The `Dockerfile` follows frappe_docker's `images/layered/Containerfile`:

1. **Builder** (`frappe/build:develop`): clones Frappe at `FRAPPE_COMMIT`, runs `bench init`, then
   `bench get-app` for this repo's `develop`. The `ADD <repo>.git#develop` line is only a cache key:
   when `develop` moves, the app layer rebuilds; when it doesn't, the build is cached.
2. **Runtime** (`frappe/base:develop`): copies the bench, moves built assets out of `sites/` into the
   image (the entrypoint symlinks them back), and runs gunicorn by default.
3. It pre-creates `<bench>/flow-server`, owned by `frappe`, for the Flow daemon's socket (see below).
   The image has no `frappe` group, so use `install -d -o frappe`, not `-g frappe`.

`app-revisions.json` in the bench records the Frappe and app commits an image was built from.

## Services

All containers are named `clicknbalance-erp-zshduv-<service>-1`.

| Service | Runs | Notes |
| --- | --- | --- |
| `db` | MariaDB 11.8 | Volume `db-data`. Root password: `DB_ROOT_PASSWORD` |
| `redis-cache`, `redis-queue` | Redis 7 | `redis-queue` keeps data in `redis-queue-data` |
| `configurator` | One-shot, every deploy | Builds the image; writes the bench-wide `common_site_config.json` |
| `site` | One-shot, every deploy | First deploy: `bench new-site` + install erpnext. Afterwards: `bench migrate` |
| `erp-backend` | gunicorn :8000 | 2 workers × 4 threads |
| `erp-websocket` | Node socket.io :9000 | |
| `queue-short`, `queue-long` | `bench worker` | Background jobs |
| `scheduler` | `bench schedule` | |
| `flow-server` | `bench flow-server serve` | The AI assistant daemon; socket on volume `flow-run` |
| `erp-frontend` | nginx :8080 | Static files, proxies to backend/websocket. Traefik routes the domain here |

Every service has memory and CPU limits, because the server runs other projects' production apps.
Only `erp-frontend` joins `dokploy-network`; services that join it carry an `erp-` prefix so their
DNS names can't clash with other projects.

Volumes: `db-data`, `redis-queue-data`, `sites` (site config, uploaded files, backups), `logs`,
`flow-run` (the Flow socket only).

## Configuration

**Dokploy Environment tab** (values only there):

- `SITE_NAME` = `erp.inovixlabs.com`
- `DB_ROOT_PASSWORD`: MariaDB root password
- `ADMIN_PASSWORD`: the `Administrator` password set when the site was created. Only used at site
  creation; changing it later in the app (or here) does not sync either way.

**Bench config written by `configurator`** on every deploy (`bench set-config -g …`):

| Key | Value | Why |
| --- | --- | --- |
| `db_host`, `db_port` | `db`, `3306` | |
| `redis_cache`, `redis_queue`, `redis_socketio` | the two Redis services | |
| `socketio_port` | `9000` | |
| `chromium_path` | `/usr/lib/chromium/chromium-headless-shell` | PDF printing |
| `mail_server`, `mail_port` | `mail-relay`, `587` | Outgoing email via the relay |
| `auto_email_id`, `email_sender_name` | `notifications@mail.inovixlabs.com`, `ClickNBalance` | Sender |
| `always_use_account_email_id_as_sender` | `1` | The relay only accepts `@mail.inovixlabs.com` senders |
| `disable_mail_smtp_authentication` | `1` | The relay has no login; only containers on its networks can reach it |
| `flow_server_manager` | `supervisor` | The `flow-server` service owns the daemon; no other process starts one |
| `flow_server_url` | `http://erp-backend:8000` | Where the daemon sends its callbacks |

Site-level settings (`sites/erp.inovixlabs.com/site_config.json`) include `flow_server_secret`,
generated when Flow provisioned the site.

## Deploying

**Automatic:** a GitHub push webhook on `InovixLabs/erpnext` calls Dokploy's deploy URL for this
compose service. Dokploy does not filter branches for this kind of source, so **a push to any branch
redeploys**. If `develop` didn't change, the build is cached and the deploy only reruns `configurator`
and `site` (migrate) and restarts the app containers.

**Manual:** Dokploy → ClickNBalance ERP → dev → erp → **Deploy**.

**What a deploy does:** build image → `configurator` → `site` (migrate) → recreate the app containers.
The site is down for a few seconds while containers restart (a request right after can 404 or 502;
retry). A cached deploy takes about a minute. A full rebuild (new `develop` commits, a bumped
`FRAPPE_COMMIT`, or a cleared build cache) takes about 20 minutes, mostly `bench get-app` and the
asset build.

**Deploy logs:** Dokploy's Deployments tab, or on the server `/etc/dokploy/logs/clicknbalance-erp-zshduv/`.
A deploy only finished well if the log ends with `Docker Compose Deployed: ✅` and the `site` container
exited with code 0.

### Changing the Dockerfile or compose file

1. Edit in Dokploy: the compose file under the service's compose editor, the Dockerfile under
   **Advanced → Mounts** (file mount `Dockerfile`, written to `../files/` at deploy time).
2. Deploy.
3. Update the copies in this folder so they match.

Watch out for YAML folded blocks (`>`): more-indented continuation lines keep their newlines, so a
multi-line shell command splits into separate commands. Keep long commands on one line.

### Bumping Frappe

Frappe is pinned by `ARG FRAPPE_COMMIT` in the Dockerfile. When this fork is synced with upstream
ERPNext `develop`, set it to a Frappe `develop` commit from the same time and deploy. Expect a full
rebuild.

## Day-to-day tasks

Run these on the server (`docker exec` into a bench container; `erp-backend` is the usual choice).

```bash
B=clicknbalance-erp-zshduv-erp-backend-1
S=erp.inovixlabs.com

docker exec $B bench --site $S list-apps            # installed apps and versions
docker exec $B cat /home/frappe/frappe-bench/app-revisions.json   # commits in this image
docker exec -it $B bench --site $S console          # Python console on the site
docker exec $B bench --site $S migrate              # what the site job runs each deploy
docker exec $B bench --site $S set-admin-password   # prompts for a new Administrator password
docker exec $B bench --site $S backup --with-files  # lands in sites/$S/private/backups (sites volume)
docker exec $B bench flow-server status             # is the AI daemon reachable?
docker logs --tail 100 clicknbalance-erp-zshduv-erp-backend-1
```

Restart one service without a full deploy: `docker restart clicknbalance-erp-zshduv-<service>-1`.
Containers recreated by the next deploy pick up Dokploy's configuration again, so lasting changes
belong in Dokploy, not in `docker` commands.

### Signing in

User `Administrator`, password from Dokploy's `ADMIN_PASSWORD` (unless it was changed in the app).
The "email me a link" sign-in only works for users that exist with that email address; create users
first.

## Email

Outgoing mail goes to the send-only relay in Dokploy project **Mail** (service `relay`, Postfix with
DKIM). The relay joins this stack's network (`clicknbalance-erp-zshduv_default`) so `mail-relay:587`
resolves here.

- Sender domain `mail.inovixlabs.com`; DNS at Namecheap: A `mail`, TXT `mail` (SPF), TXT
  `mail._domainkey.mail` (DKIM, selector `mail`). Company mailboxes stay on Zoho and are unaffected.
- Tested 2026-12-10: Gmail delivered to the inbox with DKIM, SPF and DMARC all passing.
- Replies to `notifications@mail.inovixlabs.com` bounce: there is no mailbox.
- Open item: the server IP's reverse DNS is still the host's default name; set it to
  `mail.inovixlabs.com` in the VPS provider's panel for better delivery (especially Outlook).

Check the queue: `docker exec mail-relay-ealbr4-mail-relay-1 mailq`. Delivery log:
`docker logs mail-relay-ealbr4-mail-relay-1 | grep status=`.

## AI assistant (Flow)

The assistant panel in Desk is two parts: the Frappe app, and a separate daemon (the **flow server**)
that runs the model calls and tools. Frappe reaches the daemon over a unix socket,
`<bench>/flow-server/flow.sock`, and the daemon calls back to Frappe over HTTP.

In this stack:

- `flow-server` runs `bench flow-server serve` with `FLOW_SERVER_MANAGER=supervisor`, which also
  records `flow_server_manager=supervisor` so no other process (for example `bench migrate`) tries to
  start its own daemon.
- Every bench service mounts the `flow-run` volume at `<bench>/flow-server`, so all of them see the
  socket.
- `flow_server_url=http://erp-backend:8000` points the daemon's callbacks at the backend container
  instead of the default `127.0.0.1:8000`, which inside the daemon's container would be itself.
- Session data lives in the `sites` volume (`sites/flow-server/` and `sites/<site>/private/flow/`).
- The model provider (Anthropic) and model (Claude Opus 5.5) were added in the app; the API key is
  stored in the site, not in Dokploy.

Check it: `docker exec clicknbalance-erp-zshduv-erp-backend-1 bench flow-server status` should say
`flow server running on …/flow.sock · sites: erp.inovixlabs.com`. Daemon log:
`docker exec clicknbalance-erp-zshduv-erp-backend-1 tail /home/frappe/frappe-bench/logs/flow-server.log`.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Assistant panel: `flow server unreachable: ConnectError: [Errno 2] No such file or directory`; `frappe.flow.api.create_session` returns `FlowServerDown` | The daemon isn't running, so the socket file doesn't exist | Check `docker ps` for `flow-server` and `bench flow-server status`; read the `flow-server` container log and `logs/flow-server.log`; `docker restart clicknbalance-erp-zshduv-flow-server-1` |
| Assistant starts but never answers | Callbacks can't reach Frappe, or the provider key is wrong | Check `flow_server_url` in `common_site_config.json`; check the provider in the app's model settings |
| Deploy: `site` job exits 2 with `Error: Missing argument 'SITE'` | A shell command in a YAML `>` block was split over indented lines | Put the command on one line |
| Build: `install: invalid group 'frappe'` | The runtime image has no `frappe` group | `install -d -o frappe …` without `-g` |
| A cached deploy suddenly takes ~20 min | `develop` moved, `FRAPPE_COMMIT` changed, or the server's build cache was cleared | Nothing to fix; wait it out |
| 404/502 right after a deploy | Containers are still starting | Retry after a few seconds |
| "Please check your email" but no email arrives | No user with that email exists | Sign in as `Administrator` with a password, create the user |
| `erp.inovixlabs.com` doesn't resolve on one machine | Some resolvers lag on new records | Test from the server or with `curl --resolve erp.inovixlabs.com:443:<server IP>` |

## Change log

- **2026-12-10**: First deployment. The first deploy's `site` job failed on the YAML folding issue
  above and created nothing; fixed and redeployed. Push webhook added. Outgoing email wired to the
  new mail relay.
- **2026-12-12**: The assistant panel failed with "flow server unreachable". The daemon had only ever
  run once, inside the one-shot `site` container during site creation, and stopped with it. Added the
  `flow-server` service, the shared `flow-run` volume, the `<bench>/flow-server` directory in the
  image, and the `flow_server_manager` / `flow_server_url` settings. Verified in the browser: the
  panel answered a question with Claude Opus 5.5.

## Known gaps

- No scheduled backups. Take one with `bench backup --with-files` before risky changes; it stays on
  the server (in the `sites` volume), so copy it off if it matters.
- The webhook redeploys on pushes to any branch.
- Developer mode is off.
- The server IP's reverse DNS isn't set for email.

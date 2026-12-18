# PgBouncer for Unraid

[PgBouncer](https://www.pgbouncer.org/) is a lightweight connection pooler for PostgreSQL. Apps connect to PgBouncer instead of PostgreSQL. PgBouncer keeps a small pool of real server connections and shares them, so many containers can use one database server without running out of `max_connections`.

This template runs the community image [`edoburu/pgbouncer`](https://hub.docker.com/r/edoburu/pgbouncer) ([source](https://github.com/edoburu/docker-pgbouncer)). PgBouncer has no official Docker image. The template uses the `latest` tag. To stay on one version, change the Repository field to a version tag such as `edoburu/pgbouncer:v1.26.1-p0`.

## Why a native Unraid template

Containers started by Unraid's Docker tab follow its **start order and wait times**. Containers started by Compose, Dockge or Portainer don't. A pooler that starts before PostgreSQL logs login failures until it retries. Apps that start before the pooler fail their first database connection. Running PgBouncer as a native app lets you put it in the right place in the chain.

Full variable reference (optional or required, ignored or used with your own `pgbouncer.ini`, and the `pgbouncer.ini` equivalent of each): [pgbouncer-variables.md](pgbouncer-variables.md).

## Quick start (variables)

1. Install the template and leave **Config** empty.
2. Set:
   - `DB_HOST`: your PostgreSQL container name, if both are on the same custom Docker network, or its IP.
   - `DB_USER` / `DB_PASSWORD`: the PostgreSQL user and password.
   - `DB_NAME`: leave empty to pass through every database.
3. Point your apps at `pgbouncer:6432` (same custom network) or `<unraid-ip>:6432`, with the same user, password and database name.

The config is generated from the variables when the container is created. Unraid's Apply recreates it, so variable changes take effect on Apply (a plain restart keeps the old config).

## Advanced (your own pgbouncer.ini)

Set **Config** to a folder, for example `/mnt/cache/appdata/pgbouncer`, that contains:

- `pgbouncer.ini`: your full config. It must contain:
  - `listen_port = 6432`, because the container port and the healthcheck are fixed at 6432. Change only the host port in the template.
  - `user = postgres`. The container starts as root (see [Tailscale](#tailscale)), and PgBouncer refuses to run as root unless `user` tells it which user to switch to.
- `userlist.txt`: users and passwords or SCRAM secrets. You can skip it if you use `auth_user` and `auth_query`.

When `pgbouncer.ini` exists, the pooling variables are ignored. If `DB_USER` and `DB_PASSWORD` are set, they are still appended to `userlist.txt` when that user is missing.

The container starts as root, and PgBouncer then switches to user `postgres` (UID 70), not Unraid's `nobody` (99). A config reload (`RELOAD` or `SIGHUP`) runs as `postgres` and reads the files through the "others" permission bits. Unraid's usual `nobody:users` with `666` files and a `777` folder works. `600` files do not. If the folder has no `pgbouncer.ini`, the first start generates one from the variables and keeps it. Delete it to regenerate.

## Start order (important)

In the Docker tab:

1. Unlock the start order (padlock icon) and drag **pgbouncer** directly below your **PostgreSQL** container.
2. Set a **wait** of about 10 seconds on the PostgreSQL row, so PostgreSQL is accepting connections before PgBouncer starts.
3. Put every app that connects through PgBouncer below it, and turn autostart on for all of them.

## Healthcheck

The template adds a Docker healthcheck: a TCP check (`nc -z 127.0.0.1 6432`). It reports whether PgBouncer is listening, not whether PostgreSQL is. It doesn't log in, so it creates no log noise. A `pg_isready` check against the console database logs `pooler error: not allowed` every 30 seconds unless its user is in `admin_users` or `stats_users`. Watch PostgreSQL separately.

## Stop signal

The template sets `--stop-signal=SIGINT`. Docker's default `SIGTERM` makes PgBouncer (1.23+) wait until **every client disconnects**. Apps such as the *arr apps and n8n hold connections open, so a stop or Apply hangs until Unraid's stop timeout (180 s by default) kills it, and the database is unreachable meanwhile. With `SIGINT`, PgBouncer waits only for running transactions to finish, then exits.

## Tailscale

Unraid 7 can put a container on your tailnet: **Use Tailscale** in the container's settings. Use it to reach PgBouncer from other tailnet devices, or to let PgBouncer reach a PostgreSQL server on another machine of your tailnet.

The template is set up for it:

- `--user=root` in Extra Parameters. Unraid's Tailscale hook must run as root to install Tailscale inside the container. The image's default user is `postgres`, so without this the hook stops with "No root privileges" and starts the container without Tailscale. PgBouncer itself still switches to `postgres` through `user = postgres` in `pgbouncer.ini`.
- **Tailscale State Directory** (under Tailscale's advanced settings) is preset to `/etc/pgbouncer/.tailscale_state`. The image has no `/config` or `/data` folder, so without it the hook doesn't know where to keep its state and waits forever without starting PgBouncer. With it, the state lives in your Config folder, and the container keeps its tailnet identity when Unraid recreates it.

To set it up:

1. Turn on **Use Tailscale**, set a **Tailscale Hostname** (e.g. `pgbouncer`), and Apply.
2. Open the container log, and open the login link it prints to add the container to your tailnet. PgBouncer starts only after Tailscale is online, so the container shows as unhealthy until then.
3. Leave **Tailscale Userspace Networking** off (Unraid's default). PgBouncer can then connect to other tailnet machines. With it on, tailnet devices can still reach PgBouncer, but PgBouncer can't reach a database over the tailnet.
4. For a remote database, set `DB_HOST` to the server's Tailscale IP or MagicDNS name. If `pgbouncer.ini` already exists in your Config folder, it isn't regenerated: edit its `[databases]` line, or delete the file and Apply so it's generated again from the variables.

Unraid's help notes that with userspace networking off, LAN systems without Tailscale may not reach the container. Check that your apps still connect after enabling it.

If you installed the template before this change, add `--user=root` to the start of **Extra Parameters**, and set **Tailscale State Directory** to `/etc/pgbouncer/.tailscale_state`. If you use your own `pgbouncer.ini`, add `user = postgres` to its `[pgbouncer]` section first.

## Pool mode

- `session` (default): safe for every app.
- `transaction`: much better pooling, but apps must not keep session state across transactions (`SET`, `LISTEN`/`NOTIFY`, advisory locks, some prepared-statement uses). Many apps (*arr, n8n, Authelia) work in transaction mode. Test yours.

## Security notes

- Unraid stores template values, including `DB_PASSWORD`, in plain text on the flash drive. For more than one user, prefer `userlist.txt` or `auth_user` with `auth_query`, using a `SECURITY DEFINER` function.
- Don't expose port 6432 to the internet.

## Troubleshooting

- **`server login has been failing`**: PostgreSQL wasn't ready or rejected the login. Check the start order and wait time, and the credentials.
- **Container exits at start with "You must set DB_HOST env"**: you are in variable mode without `DB_HOST`.
- **`FATAL PgBouncer should not run as root`**: your own `pgbouncer.ini` has no `user = postgres` line. Add it to the `[pgbouncer]` section.
- **Tailscale log says "No root privileges"**: Extra Parameters has no `--user=root`. See [Tailscale](#tailscale).
- **Tailscale log says "Couldn't detect persistent Docker directory"** and PgBouncer never starts: **Tailscale State Directory** is empty. See [Tailscale](#tailscale).
- **Permission denied on pgbouncer.ini**: the files must be readable by others, e.g. `chmod 644` (or Unraid's default `666`).

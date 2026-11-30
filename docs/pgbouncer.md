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

- `pgbouncer.ini`: your full config. It must use `listen_port = 6432`, because the container port and the healthcheck are fixed at 6432. Change only the host port in the template.
- `userlist.txt`: users and passwords or SCRAM secrets. You can skip it if you use `auth_user` and `auth_query`.

When `pgbouncer.ini` exists, the pooling variables are ignored. If `DB_USER` and `DB_PASSWORD` are set, they are still appended to `userlist.txt` when that user is missing.

The container runs as user `postgres` (UID 70), not Unraid's `nobody` (99). It reads the files through the "others" permission bits. Unraid's usual `nobody:users` with `666` files and a `777` folder works. `600` files do not. If the folder has no `pgbouncer.ini`, the first start generates one from the variables and keeps it. Delete it to regenerate.

## Start order (important)

In the Docker tab:

1. Unlock the start order (padlock icon) and drag **pgbouncer** directly below your **PostgreSQL** container.
2. Set a **wait** of about 10 seconds on the PostgreSQL row, so PostgreSQL is accepting connections before PgBouncer starts.
3. Put every app that connects through PgBouncer below it, and turn autostart on for all of them.

## Healthcheck

The template adds a Docker healthcheck: a TCP check (`nc -z 127.0.0.1 6432`). It reports whether PgBouncer is listening, not whether PostgreSQL is. It doesn't log in, so it creates no log noise. A `pg_isready` check against the console database logs `pooler error: not allowed` every 30 seconds unless its user is in `admin_users` or `stats_users`. Watch PostgreSQL separately.

## Stop signal

The template sets `--stop-signal=SIGINT`. Docker's default `SIGTERM` makes PgBouncer (1.23+) wait until **every client disconnects**. Apps such as the *arr apps and n8n hold connections open, so a stop or Apply hangs until Unraid's stop timeout (180 s by default) kills it, and the database is unreachable meanwhile. With `SIGINT`, PgBouncer waits only for running transactions to finish, then exits.

## Pool mode

- `session` (default): safe for every app.
- `transaction`: much better pooling, but apps must not keep session state across transactions (`SET`, `LISTEN`/`NOTIFY`, advisory locks, some prepared-statement uses). Many apps (*arr, n8n, Authelia) work in transaction mode. Test yours.

## Security notes

- Unraid stores template values, including `DB_PASSWORD`, in plain text on the flash drive. For more than one user, prefer `userlist.txt` or `auth_user` with `auth_query`, using a `SECURITY DEFINER` function.
- Don't expose port 6432 to the internet.

## Troubleshooting

- **`server login has been failing`**: PostgreSQL wasn't ready or rejected the login. Check the start order and wait time, and the credentials.
- **Container exits at start with "You must set DB_HOST env"**: you are in variable mode without `DB_HOST`.
- **`ERROR evdns_base_new failed`, then the container exits (code 139)**: PgBouncer runs as UID 70 and can't read the container's `/etc/resolv.conf`.
  - **Why:** Docker creates that file in its data directory. If the directory has restrictive ACLs, the file ends up `0640` and unreadable to non-root users. A common cause is permissions edited from Windows over SMB on the `system` share. Check with `ls -l /var/lib/docker/containers/<id>/resolv.conf` and `getfacl /var/lib/docker/containers`.
  - **Workaround (file mode):** put a readable `resolv.conf` (`nameserver 127.0.0.11` and `options ndots:0` on a custom network) in your config directory, and add `resolv_conf = /etc/pgbouncer/resolv.conf` under `[pgbouncer]` in `pgbouncer.ini`.
  - **Proper fix:** remove the restrictive ACLs from the Docker data directory.
- **Permission denied on pgbouncer.ini**: the files must be readable by others, e.g. `chmod 644` (or Unraid's default `666`).

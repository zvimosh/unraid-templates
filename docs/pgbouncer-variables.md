# PgBouncer template: variable reference

This maps every variable the image accepts to its `pgbouncer.ini` setting. For each one it says whether it's optional and what happens when you mount your own `pgbouncer.ini`. It's based on the image's [`entrypoint.sh`](https://github.com/edoburu/docker-pgbouncer/blob/master/entrypoint.sh) (edoburu/pgbouncer, PgBouncer 1.26.x). For what each setting does, see the [PgBouncer configuration docs](https://www.pgbouncer.org/config.html).

## How the image uses variables

- **No `pgbouncer.ini` in `/etc/pgbouncer` (variable mode):** at startup the entrypoint writes `pgbouncer.ini` from the variables.
  - A variable that is unset or empty is left out, so PgBouncer's own default applies. The exception is the few marked *image default* below, which are always written.
  - The file is written once per container. Unraid's **Apply** recreates the container, so variable changes take effect on Apply, not on a plain restart.
- **Your own `pgbouncer.ini` mounted (file mode):** config generation is skipped completely. Every variable is **ignored**, except the userlist ones marked **Used** below.
- **Always used:** if `DB_USER` and `DB_PASSWORD` are both set and that user isn't already in `userlist.txt`, the entrypoint appends it. With `AUTH_TYPE` `plain` or `scram-sha-256` the password is stored as-is; otherwise it's stored as an md5 hash. This happens in file mode too.

## Template fields

| Variable / field | In template | Optional | Default if unset | `pgbouncer.ini` equivalent | With your own `pgbouncer.ini` |
|---|---|---|---|---|---|
| Port (host port) | Yes, always shown | Required | `6432` | n/a (Docker port mapping) | Used |
| Config (`/etc/pgbouncer`) | Yes, always shown | Optional | not mounted | n/a. This folder is where `pgbouncer.ini` and `userlist.txt` live | Selects file mode |
| `DB_HOST` | Yes, always shown | **Required in variable mode** (startup fails with "You must set DB_HOST env") | none | `[databases]` → `<DB_NAME> = host=<DB_HOST> …` | Ignored |
| `DB_PORT` | Yes, always shown | Optional | `5432` | `[databases]` → `port=` | Ignored |
| `DB_USER` | Yes, always shown | Optional | `postgres` (as the database entry's `auth_user`) | `[databases]` → `auth_user=`; also a `userlist.txt` line | **Used** for the `userlist.txt` append only |
| `DB_PASSWORD` | Yes, always shown (masked) | Optional | none | `userlist.txt` line (no ini key) | **Used** for the `userlist.txt` append only |
| `DB_NAME` | Yes, always shown | Optional | `*` (all databases) | `[databases]` → entry name (`<DB_NAME> = …`) | Ignored |
| `AUTH_TYPE` | Yes, dropdown | Optional | `md5` (image); template default `scram-sha-256` | `[pgbouncer]` → `auth_type` | Ignored for config; **used** to choose how the `userlist.txt` password is stored |
| `POOL_MODE` | Yes, dropdown | Optional | PgBouncer default `session` | `pool_mode` | Ignored |
| `MAX_CLIENT_CONN` | Yes, advanced | Optional | PgBouncer default `100`; template `200` | `max_client_conn` | Ignored |
| `DEFAULT_POOL_SIZE` | Yes, advanced | Optional | PgBouncer default `20` | `default_pool_size` | Ignored |
| `MIN_POOL_SIZE` | Yes, advanced | Optional | PgBouncer default `0` | `min_pool_size` | Ignored |
| `RESERVE_POOL_SIZE` | Yes, advanced | Optional | PgBouncer default `0` | `reserve_pool_size` | Ignored |
| `MAX_DB_CONNECTIONS` | Yes, advanced | Optional | PgBouncer default `0` (unlimited) | `max_db_connections` | Ignored |
| `ADMIN_USERS` | Yes, advanced | Optional | `postgres` (*image default, always written*) | `admin_users` | Ignored |
| `STATS_USERS` | Yes, advanced | Optional | none | `stats_users` | Ignored |
| `AUTH_USER` | Yes, advanced | Optional | none | `auth_user` | Ignored |
| `AUTH_QUERY` | Yes, advanced | Optional | PgBouncer built-in query | `auth_query` | Ignored |
| `LISTEN_PORT` | Yes, advanced | Required, keep `6432` | `6432` (image default `5432`) | `listen_port` | Ignored. **Your ini must set `listen_port = 6432`**, because the healthcheck and container port expect 6432 |

## Set by the template in Extra Parameters

| Setting | Value | `pgbouncer.ini` equivalent | With your own `pgbouncer.ini` |
|---|---|---|---|
| `--user=root` | Container starts as root | n/a. PgBouncer then switches to the ini's `user` | Used. **Your ini must set `user = postgres`**, or PgBouncer exits with "should not run as root". Needed for Unraid's Tailscale hook |
| `--stop-signal=SIGINT` | Docker stop signal | n/a | Used. A "safe shutdown" that waits for running transactions, not for every client to disconnect |
| `--health-cmd='nc -z 127.0.0.1 6432'` | TCP healthcheck | n/a | Used |

## Set by the template for Tailscale

| Setting | Value | Notes |
|---|---|---|
| Tailscale State Directory (`<TailscaleStateDir>`) | `/etc/pgbouncer/.tailscale_state` | Used only when **Use Tailscale** is on. Passed as `TAILSCALE_STATE_DIR` to Unraid's Tailscale hook, which keeps the container's tailnet identity there |

## Always written by the image in variable mode

| Setting | Value | Override |
|---|---|---|
| `listen_addr` | `0.0.0.0` | `LISTEN_ADDR` |
| `unix_socket_dir` | empty (no Unix socket) | `UNIX_SOCKET_DIR` |
| `user` | `postgres` | none |
| `auth_file` | `/etc/pgbouncer/userlist.txt` | `AUTH_FILE` |
| `ignore_startup_parameters` | `extra_float_digits` | `IGNORE_STARTUP_PARAMETERS` |
| `admin_users` | `postgres` | `ADMIN_USERS` |

## Other supported variables (not in the template)

Add these with **Add another Path, Port, Variable…** in Unraid. All are optional. In variable mode they map one-to-one to the lowercase `pgbouncer.ini` key in `[pgbouncer]`; with your own `pgbouncer.ini` they are ignored, except where noted.

| Group | Variables → `pgbouncer.ini` key |
|---|---|
| Connection source | `DATABASE_URL` (`postgres://user:pass@host:port/db`, fills `DB_*`), `DATABASE_URLS` (comma-separated list, one `[databases]` entry each; takes precedence over `DATABASE_URL`). Both also feed the `userlist.txt` append, so they are **used** in file mode too |
| Listen | `LISTEN_ADDR` → `listen_addr`, `UNIX_SOCKET_DIR` → `unix_socket_dir` |
| Auth | `AUTH_FILE` → `auth_file` (in file mode, still **used** as the path for the userlist append), `AUTH_HBA_FILE` → `auth_hba_file`, `AUTH_DBNAME` → `auth_dbname` |
| Pooling | `POOL_SIZE` → `pool_size`, `RESERVE_POOL_TIMEOUT` → `reserve_pool_timeout`, `MAX_USER_CONNECTIONS` → `max_user_connections`, `SERVER_ROUND_ROBIN` → `server_round_robin`, `MAX_PREPARED_STATEMENTS` → `max_prepared_statements` |
| Client behaviour | `IGNORE_STARTUP_PARAMETERS` → `ignore_startup_parameters`, `DISABLE_PQEXEC` → `disable_pqexec`, `APPLICATION_NAME_ADD_HOST` → `application_name_add_host`, `TIMEZONE` → `timezone`, `CLIENT_ENCODING` → `client_encoding` (written into the `[databases]` section) |
| Logging | `LOG_CONNECTIONS` → `log_connections`, `LOG_DISCONNECTIONS` → `log_disconnections`, `LOG_POOLER_ERRORS` → `log_pooler_errors`, `LOG_STATS` → `log_stats`, `STATS_PERIOD` → `stats_period`, `VERBOSE` → `verbose`, `LOGFILE` → `logfile` |
| Server checks and timeouts | `SERVER_RESET_QUERY` → `server_reset_query`, `SERVER_RESET_QUERY_ALWAYS` → `server_reset_query_always`, `SERVER_CHECK_DELAY` → `server_check_delay`, `SERVER_CHECK_QUERY` → `server_check_query`, `SERVER_LIFETIME` → `server_lifetime`, `SERVER_IDLE_TIMEOUT` → `server_idle_timeout`, `SERVER_CONNECT_TIMEOUT` → `server_connect_timeout`, `SERVER_LOGIN_RETRY` → `server_login_retry`, `CLIENT_LOGIN_TIMEOUT` → `client_login_timeout`, `AUTODB_IDLE_TIMEOUT` → `autodb_idle_timeout`, `DNS_MAX_TTL` → `dns_max_ttl`, `DNS_NXDOMAIN_TTL` → `dns_nxdomain_ttl` |
| Client TLS | `CLIENT_TLS_SSLMODE`, `CLIENT_TLS_KEY_FILE`, `CLIENT_TLS_CERT_FILE`, `CLIENT_TLS_CA_FILE`, `CLIENT_TLS_PROTOCOLS`, `CLIENT_TLS_CIPHERS`, `CLIENT_TLS_ECDHCURVE`, `CLIENT_TLS_DHEPARAMS` → same name in lowercase |
| Server TLS | `SERVER_TLS_SSLMODE`, `SERVER_TLS_CA_FILE`, `SERVER_TLS_KEY_FILE`, `SERVER_TLS_CERT_FILE`, `SERVER_TLS_PROTOCOLS`, `SERVER_TLS_CIPHERS` → same name in lowercase |
| Dangerous timeouts and limits | `QUERY_TIMEOUT` → `query_timeout`, `QUERY_WAIT_TIMEOUT` → `query_wait_timeout`, `CLIENT_IDLE_TIMEOUT` → `client_idle_timeout`, `IDLE_TRANSACTION_TIMEOUT` → `idle_transaction_timeout`, `SUSPEND_TIMEOUT` → `suspend_timeout` |
| Network and buffers | `PKT_BUF` → `pkt_buf`, `MAX_PACKET_SIZE` → `max_packet_size`, `LISTEN_BACKLOG` → `listen_backlog`, `SBUF_LOOPCNT` → `sbuf_loopcnt`, `TCP_DEFER_ACCEPT` → `tcp_defer_accept`, `TCP_KEEPALIVE` → `tcp_keepalive`, `TCP_KEEPCNT` → `tcp_keepcnt`, `TCP_KEEPIDLE` → `tcp_keepidle`, `TCP_KEEPINTVL` → `tcp_keepintvl`, `TCP_USER_TIMEOUT` → `tcp_user_timeout` |

## Settings with no variable

Some `pgbouncer.ini` settings have no environment variable in this image. Examples: per-database options such as `pool_size=` or `reserve_pool_size=` on individual `[databases]` lines, `resolv_conf`, `[users]` sections and `peer_id`. For those, use your own `pgbouncer.ini` (file mode).

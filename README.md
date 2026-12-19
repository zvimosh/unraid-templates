# Unraid templates by zvimosh

Docker templates for [Unraid](https://unraid.net/) Community Applications.

| App | Template | Docs | Image |
|---|---|---|---|
| PgBouncer | [templates/pgbouncer.xml](templates/pgbouncer.xml) | [docs/pgbouncer.md](docs/pgbouncer.md), [variables](docs/pgbouncer-variables.md) | [`edoburu/pgbouncer`](https://hub.docker.com/r/edoburu/pgbouncer) |

## Install before it is in Community Applications

1. Download the template into Unraid's user templates folder (from the Unraid terminal):
   ```sh
   wget -O /boot/config/plugins/dockerMan/templates-user/my-pgbouncer.xml \
     https://raw.githubusercontent.com/zvimosh/unraid-templates/main/templates/pgbouncer.xml
   ```
2. Docker tab → **Add Container** → pick **pgbouncer** under *User templates*.

## Layout

- `templates/`: one XML per app (Unraid dockerMan format, `Container version="2"`)
- `images/`: app icons (PNG)
- `docs/`: per-app readme, linked from each template's `ReadMe`
- `ca_profile.xml`: maintainer profile for Community Applications
- `tools/validate_template.py`: local checks before publishing

## Support

Open an [issue](https://github.com/zvimosh/unraid-templates/issues/new/choose) and pick the form that fits. Every new issue gets an automatic first reply, usually an AI answer drawn from the docs in this repository, and the maintainer follows up. Issues are public: leave out passwords, keys, domains and IP addresses.

Issues where you were asked for more information close after 21 days without a reply. Comment any time to keep one open. Closed issues lock after 30 days without activity; for a similar problem, open a new issue and link the old one.

## License

[MIT](LICENSE) for the templates and docs. Each app and image keeps its own license.

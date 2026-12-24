# Mealie Manager

A self-hosted companion web app for a Mealie v2 instance. It builds meal plans from your Mealie
library (fewest distinct ingredients, leftovers, a hard no-repeat window), optionally finds real
web recipes through an LLM's web-search tool (Mealie validates and imports them after you approve),
and saves the plan and a shopping list back to Mealie. It never invents recipes. One admin
password, no user accounts, one container, one SQLite file.

## Requirements

- Docker with Compose, or Python 3.12 and [uv](https://docs.astral.sh/uv/) for development.
- A Mealie v2 instance and an API token for it.

## Environment variables

| Variable | Required | Meaning |
|---|---|---|
| `MEALIE_MANAGER_SECRET_KEY` | yes | Random string of 32+ characters. Encrypts stored API keys. The app refuses to start without it. |
| `MEALIE_MANAGER_DATA_DIR` | no | Directory for the SQLite file. `/data` in the image. |

Everything else (Mealie URL, API keys, planning settings) is set in the app and stored in SQLite.

## Running with Docker Compose

Copy `.env.example` to `.env`, then set `MEALIE_MANAGER_SECRET_KEY` in it to a random string of
32+ characters (`python -c "import secrets; print(secrets.token_urlsafe(48))"`). `.env` is
git-ignored.

```
cp .env.example .env
docker compose up -d --build
```

Mealie is at http://localhost:9925 and Mealie Manager at http://localhost:6325. Open Mealie Manager,
set the admin password, then enter `http://mealie:9000` as the Mealie URL (the address inside the
compose network) and an API token created in Mealie.

Image only:

```
docker build -t mealie-manager .
docker run -d -p 6325:6325 -v manager-data:/data \
  -e MEALIE_MANAGER_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" \
  mealie-manager
curl http://localhost:6325/healthz
```

### Bind mounts

The container runs as uid 10001, so a host directory mounted at `/data` must be writable by that
user. A named volume needs nothing.

```
mkdir -p ./manager-data
sudo chown 10001:10001 ./manager-data
docker run -d -p 6325:6325 -v "$PWD/manager-data:/data" \
  -e MEALIE_MANAGER_SECRET_KEY="<your key>" \
  mealie-manager
```

## Deploying

There are three ways to run Mealie Manager: pull the published image yourself, use the Docker host
script, or install it in a Proxmox VE LXC with one command. Only the Docker host script needs a
checkout of this repository.

### Published image

Images are published to `ghcr.io/robearlam/mealie-manager` only by a release (see Releases below),
not by merges to `main`. The tags are:

- `X.Y.Z` and `X.Y`: that release, tagged `vX.Y.Z`.
- `latest`: the newest release.
- `sha-<commit>`: older images from before releases. Releases do not add new ones.

```
docker pull ghcr.io/robearlam/mealie-manager:latest
```

### Docker host

`deploy/docker/deploy.sh` creates or upgrades the container on a host with `docker` (and `curl`,
for the health check on `/healthz`).

```
deploy/docker/deploy.sh [--image IMAGE] [--build] [--name NAME] [--port PORT]
                        [--volume VOLUME] [--env-file FILE] [--tz TZ] [--dry-run] [--help]
```

The defaults are the image `ghcr.io/robearlam/mealie-manager:latest`, the container name
`mealie-manager`, host port `6325` (mapped to the container's 6325), the named volume
`mealie-manager-data`, and the env file `./mealie-manager.env`. A `--volume` that is an absolute
host path is made writable for uid 10001 (with `sudo` when you are not root). `--build` builds this
checkout and tags it `mealie-manager:local` instead of pulling. `--dry-run` prints the commands and
runs none.

The default port was 8000 before this change; pass `--port 8000` to keep the old address.

First run, on port 8080 with data in `/srv/mealie-manager`:

```
deploy/docker/deploy.sh --port 8080 --volume /srv/mealie-manager
```

To upgrade, run the script again with the same options. It pulls the image, removes the old
container and starts a new one on the same data:

```
deploy/docker/deploy.sh --port 8080 --volume /srv/mealie-manager
```

The secret key lives in the env file. If `mealie-manager.env` does not exist, the script creates it
(mode 0600) with a new `MEALIE_MANAGER_SECRET_KEY` and `TZ`, and never prints the key. An existing
file is never changed. The default path is relative to the current folder, so a run from another
folder creates a new key, and the API keys already stored can no longer be read. Run it from the
same folder each time, or pass `--env-file` with an absolute path, and back the file up with the
data.

### Proxmox VE LXC

Paste this into the Proxmox VE host's shell, as root:

```
bash -c "$(curl -fsSL https://raw.githubusercontent.com/robearlam/mealie-manager/main/ct/mealie-manager.sh)"
```

It asks the Proxmox community scripts' usual questions (default or advanced settings), creates a
container, installs the latest release in it without Docker, and ends by printing the app's URL,
`http://<container-ip>:6325`.

The default container is unprivileged Debian 13 (amd64) with 2 CPU cores, 2048 MB of memory and a
6 GB disk, hostname `mealie-manager`, using DHCP. Advanced settings change these, including a static
IP.

Open the URL and set the admin password straight away: until it is set, whoever opens the app first
chooses it. The app serves plain HTTP, so put an HTTPS reverse proxy in front of it for anything
beyond your home network.

For the Mealie URL, enter Mealie's own network address, for example `http://192.168.1.40:9000`.
`http://mealie:9000` only works inside Docker Compose.

The community scripts may offer to send install statistics to their own project. Mealie Manager
itself sends none.

The program is in `/opt/mealie-manager` and runs as the `mealie-manager` systemd service. The data
is in `/var/lib/mealie-manager`, and the secret key and time zone are in `/etc/mealie-manager/env`.

To update to the latest release, run this inside the container:

```
update
```

The `update` command changes nothing if you already have the latest release. Otherwise it stops the
service, copies the database to `/var/lib/mealie-manager/mealie-manager.db.backup` (only the latest
copy is kept) and installs the new release. If that release does not build or start, the previous
version and database are put back. The env file is never changed. If an update is interrupted, the
next `update` first restores the previous version and database, so anything entered since the
interruption is lost.

To back up, use Proxmox's own container backup, or copy `/etc/mealie-manager/env` together with
`/var/lib/mealie-manager` (stop the service first with `systemctl stop mealie-manager`, then start
it again). The key is needed to read the stored API keys.

## Releases

A release is a git tag `vX.Y.Z`, and the app's version comes from that tag. Nothing commits a
version number. Choose `minor` for features, `patch` for fixes and `major` for breaking changes.

To make a release, open the repository's Actions tab, choose Release, then Run workflow, and pick
the `bump` (the default is `minor`). Tick `dry_run` first if you want to check: it works out the
version and builds the image but pushes and tags nothing, and the run summary says
`Dry run: would release vX.Y.Z.` The workflow runs from `main` only, and it is refused unless the
`validate` and `docker` CI checks passed on that commit. A real run pushes the image, tags the
commit `vX.Y.Z` and creates a GitHub Release with generated notes.

For the first release, with no tags yet, `bump: minor` makes `v0.1.0`. Until then `latest` is the
stale increment 11 image.

A release publishes these tags:

- `X.Y.Z`: that exact version.
- `X.Y`: the newest patch of that minor version.
- `latest`: the newest release.

To pin a version, pass its tag to the Docker host script:

```
deploy/docker/deploy.sh --image ghcr.io/robearlam/mealie-manager:0.2.0
```

To see which version is running, read the page footer, which says "Mealie Manager" and the version,
or ask `/healthz`, which replies with `{"status": "ok", "version": "<version>"}`:

```
curl http://localhost:6325/healthz
```

## Allow-listed sites

A recipe suggested from a site on your allow list is imported into Mealie while the plan is being
generated, before you save the plan, and is placed in its slot when the no-repeat rule allows. If
you abandon or regenerate the plan, those imported recipes stay in Mealie; they are not rolled
back.

## Backup

All state is in the `/data` volume (`manager-data` in compose). Back that up together with the
secret key; the key is needed to read the stored API keys.

## Running the tests

```
uv sync --locked
uv run --locked playwright install chromium
factory/validate all
```

Contract tests run against a real Mealie and are skipped unless `MEALIE_TEST_URL` is set, for
example `MEALIE_TEST_URL=http://localhost:9925` with the compose Mealie. They log in as Mealie's
default admin and clean up what they create. CI sets `MEALIE_TEST_REQUIRED=1` so they cannot skip.

## Smoke tests

Smoke tests call the real LLM providers to confirm the default models and web-search tool shapes
still work. They make real, billed API calls (small ones), are run by hand, and never run in CI
or in `factory/validate all`.

```
ANTHROPIC_API_KEY=... OPENAI_API_KEY=... GEMINI_API_KEY=... uv run pytest -m smoke
```

A provider whose variable (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `GEMINI_API_KEY`) is unset is
skipped. A failure may mean a default model was retired or a tool shape changed: update the
constant in `src/mealie_manager/config.py` (and `tests/unit/test_llm_registry.py`) rather than
assuming an adapter bug.

`tests/smoke/test_plan_run.py` runs Make plan against a real Mealie and expects at least one web
suggestion. It also needs `MEALIE_SMOKE_URL` and `MEALIE_SMOKE_API_KEY`, and skips without them.
It makes billed calls, including classification of your Mealie library, and writes nothing to
Mealie.

```
MEALIE_SMOKE_URL=... MEALIE_SMOKE_API_KEY=... OPENAI_API_KEY=... uv run pytest tests/smoke/test_plan_run.py -m smoke
```

# Docker deployment

[Local quick start](../README.md#run-locally) · [Deployment diagrams](delivery.md) · [Operator runbook](runbook.md)

## Release images on GHCR

Registry publishing is opt-in. Create a **repository variable** named `GHCR_ENABLED` with value `true` under Settings → Secrets and variables → Actions → Variables. Set it before merging into DEV or manually run **Deploy - DEV** on `release_dev` afterwards. Leave it unset to keep the local build and preview path. PR checks always use the local build path.

The [release script](../checks/registry.py) uses the runner's short-lived GitHub token. Only DEV requests package write access. SIT, STG and PROD request read access. No personal token is required in repository secrets. If a package already exists, check that it grants this repository Actions access. Check package visibility before sharing any links.

1. DEV builds three Linux images from the checked-out source and runs [verification](verification.md) on them. Only after all tests pass does it push the images. The database image contains PostgreSQL and the pgvector extension. Database rows live in a separate volume.
2. Look in the DEV workflow summary for the three digest references. For this repository the package names are `ghcr.io/myngui/ai-hr-assistant-frontend`, `ghcr.io/myngui/ai-hr-assistant-backend` and `ghcr.io/myngui/ai-hr-assistant-db`.
3. Promote via the [release branches](development-workflow.md). Each lookup uses `tree-<git-tree-id>` because a merge commit can change the commit ID while preserving source contents. Run `git rev-parse 'HEAD^{tree}'` to inspect a checkout. A change to any tracked file changes the lookup key.
4. SIT, STG and manually confirmed PROD resolve all three tags, pull by SHA-256 digest and test without rebuilding. Compare the three summary digests with the successful DEV run before advancing. The publishing jobs do not connect to a server.

If GHCR reports a bare `denied` after layer progress, DEV retries only that image after 10 seconds and then 30 seconds. It reuses the verified local image. An immediate denial or a third failure stops publication. Check the job's package permissions and the package's Actions access before rerunning. A package can exist without the expected tag.

Tags are mutable. Repeating DEV for the same tree can replace its tags. Finish a successful DEV run before promoting and repeat downstream verification if any digest changes. Keep the digest references for rollback and retain the referenced package versions.

If matching images are missing, verification stops. Check package access and compare the release tree with DEV. For a hotfix or conflict resolution that produces a new tree, first publish that exact tree through DEV. If DEV already contains unrelated work, keep the emergency release on hold until a separate reviewed hotfix build is available. Do not substitute a newer DEV image.

## Release manifests

Keep `GHCR_ENABLED=true` to verify registry images and publish manifests. The following optional repository variables default to enabled. Set one to `false` to pause publication for that environment. Verification continues, including DEV image pushes. Pausing publication leaves existing releases available.

| Branch | Trigger | Publication switch | Release asset |
| --- | --- | --- | --- |
| release_dev | Push or manual | PUBLISH_DEV_MANIFEST | dev-manifest.json |
| release_sit | Push or manual | PUBLISH_SIT_MANIFEST | sit-manifest.json |
| release_stg | Push or manual | PUBLISH_STG_MANIFEST | stg-manifest.json |
| release_prod | Manual with `DEPLOY-PROD` | PUBLISH_PROD_MANIFEST | prod-manifest.json |

Each successful publisher creates a separate GitHub Release tagged `<environment>-<run-id>-<attempt>`. DEV, SIT and STG are prereleases. Only PROD updates Latest. Each publishing job has repository contents write permission, runs without checking out the repository and checks the current branch tip before publishing. The verification job exports the tested digests directly.

Open the publishing job summary for the exact download URL. Match the environment, repository, commit and image references against the verification summary. When promoting unchanged source, compare the tree ID and all three image digests across releases. Commit IDs may differ. Schema 1 records the run ID and attempt of verification. A retry of only the publisher can have a later attempt number. Treat all metadata as public.

The Desktop [release agent](../checks/deploy_agent.py) validates the publisher workflow and image references. Optional DEV, SIT and STG timers update changed applications and leave the database image pinned. PROD requires an explicit prepare and switch. The ordinary backend command applies migrations at startup. The blue-green template overrides it and the controller checks schema compatibility before starting the candidate.

## Desktop release checks

Copy the reviewed [agent](../checks/deploy_agent.py) to the host. It needs Python 3.12+ and no external Python packages. Run it manually from any directory.

```bash
python3 deploy_agent.py --list
python3 deploy_agent.py --env prod
python3 deploy_agent.py --env prod --pull
```

The first command checks the GitHub metadata, JSON asset checksum, image names, digests and corresponding successful workflow attempt for each environment. It searches up to 500 public releases. The checksum detects a mismatch with GitHub metadata. It does not independently authenticate the publisher.

The second command compares image references on running containers in Compose project `aihr-prod`. Other environments use `aihr-dev`, `aihr-sit` and `aihr-stg`. Without an environment the agent checks all four. CURRENT means the reference matches, not that the service is healthy. NOT RUNNING also appears for environments that have never been deployed.

The optional third command requires an explicit environment and caches missing images by digest. It consumes disk and bandwidth. It cannot switch traffic, edit Compose settings, apply migrations or restart containers. This command alone installs no scheduler.

## Stage the PROD reverse proxy

Copy the reviewed [proxy directory](../deploy/proxy) to `~/deployments/ai-hr-assistant/proxy` on the Docker host. Keep it separate from the PROD Compose directory. The staging listener binds only to `127.0.0.1:13010`. Existing requests on port 13000 continue to reach the original frontend.

From the proxy directory, check the Docker network and start the proxy.

```bash
docker network inspect aihr-prod_default --format '{{range .Containers}}{{println .Name}}{{end}}'
docker compose config --quiet
docker compose up -d --wait --wait-timeout 90
docker compose exec -T proxy caddy validate --config /etc/caddy/Caddyfile
curl -sS -D - -o /dev/null http://127.0.0.1:13010/
curl -sS -i http://127.0.0.1:13010/api/auth/me
```

If the frontend uses a different network, confirm its container name is `aihr-prod-frontend-1` and set `AIHR_APP_NETWORK` in the proxy directory's own `.env`. Do not copy the application secrets there.

Expect HTTP 200 on the home page and HTTP 401 for an anonymous identity request. Both responses should have an `X-AIHR-Proxy: caddy` header. The proxy sends all traffic to the existing frontend, which forwards API requests to the backend. No second application stack or migrations are started. To remove the staged proxy, run `docker compose -f ~/deployments/ai-hr-assistant/proxy/compose.yaml down` before removing the application network.

## Manual PROD blue-green deployment

The supported layout uses the original aihr-prod project, its aihr-prod_default network and aihr-prod-db-1 database. Host loopback 13000 belongs to the legacy frontend only while it runs. Forward private client port 13000 to the Caddy listener on host loopback 13010. See the [route checks](runbook.md#check-the-live-route). Keep both listeners private. Each slot has a private backend alias and shares only the database network for API access and the proxy edge for web access. There is no automatic PROD timer.

### Upgrading existing slots

Install the updated `prod_deploy.py` and `slot.yaml` together in the agent directory between deployments. Keep the existing hidden slot records and Caddyfile. The current slot keeps serving under its existing names. Prepare and switch to the inactive color first. Verify the new version and retain the previous color until the rollback window ends. Its names change when that color is next prepared. Avoid manual container renames.

Each slot runs one container per service. Docker displays `aihr-prod-<color>-frontend-1` and `aihr-prod-<color>-backend-1`. Compose service keys remain `web` and `api` to preserve service identity and DNS isolation. Each frontend resolves `backend` only on its private network. Caddy continues using `prod-<color>-web`.

### Deployment steps

1. Promote the same tested tree through STG to release_prod. Run Deploy - PROD on release_prod with DEPLOY-PROD. Confirm the published commit and the image digests against STG.
2. Keep a current, tested database backup. Choose a quiet window. Copy reviewed checks/prod_deploy.py, checks/deploy_agent.py and deploy/slot.yaml into the Desktop agent directory. Update proxy/compose.yaml from deploy/proxy/compose.yaml once to add the prod_edge network. Keep the existing proxy/config/Caddyfile, which stores the active route. Back up both files first. Run docker compose up -d --wait from the proxy directory. This may briefly interrupt all proxy listeners.
3. Use the following commands from the agent directory. Substitute the actual verified release tag. Preparing replaces the inactive slot, so finish the previous rollback window first.

```bash
python3 prod_deploy.py
python3 deploy_agent.py --list --env prod
python3 prod_deploy.py --prepare prod-RUN_ID-ATTEMPT
# First deployment only. Use the READY color for subsequent deployments.
python3 prod_deploy.py --switch green
python3 prod_deploy.py
```

Preparation pulls only the two verified application images and runs Alembic current --check-heads against the existing DB. Neither slot runs schema upgrades. If the check fails, stop and plan a separate migration. The old and new applications must both support the same schema and data. Test login, the build revision and employee reads through 13010. The original deploy_agent.py image comparison still reports the legacy Compose project.

Switching checks target health and reachability, changes only the PROD upstream and slot header, reloads Caddy and checks HTTP 200 and anonymous API 401. On failure it attempts to restore the previous route. Use `python3 prod_deploy.py --switch legacy` for the first rollback, then use the previous color for later rollbacks. This restores routing only. Writes persist. An interruption during reload may require inspecting the Caddyfile and reloading it from the proxy directory with `docker compose exec -T proxy caddy reload --config /etc/caddy/Caddyfile`. Do not overwrite the live Caddyfile during routine upgrades. Keep the old containers running while requests drain. Avoid simultaneous manual Compose changes.

## Non-production environments

Use the same reviewed commit for the proxy files, root `compose.yaml`, `checks/deploy_agent.py` and `checks/init_environment.py`. Place the last three files side by side in a private deployment tools directory on Ubuntu. Keep the original PROD directory unchanged.

Start the proxy with project name `aihr-prod-proxy` first. It owns three separate edge networks. Each non-production frontend joins its own edge network and its stack's default network. PostgreSQL and FastAPI join only the stack's default network. Caddy maps each non-production session cookie to a distinct name and forwards only that environment's session cookie. Treat all environments as trusted. Use separate hosts for stronger isolation.

| Stage | Loopback port | Project |
| --- | --- | --- |
| dev | 13003 | aihr-dev |
| sit | 13002 | aihr-sit |
| stg | 13001 | aihr-stg |

From the tools directory, run the following in Bash. Select one stage at a time. Initialization accepts only an empty or absent directory and generates separate demo credentials and secrets. It pins the latest verified release for that stage. If interrupted, inspect the files before retrying.

```bash
(
  set -eu
  umask 077
  stage=dev
  python3 init_environment.py "$stage"
  cd "$HOME/deployments/ai-hr-assistant/$stage"
  docker compose config --quiet
  docker compose pull
  docker compose up -d --no-build --wait --wait-timeout 150
  docker compose exec -T backend python -m app.seed
  docker compose exec -T backend python -m app.seed_users < .env.demo
  docker compose ps
)
```

Use `docker compose stop` in the relevant environment directory to pause it, and `docker compose start` to resume. A stopped environment's port still reaches the proxy but has no upstream. Keep the proxy networks while environments are attached. Recreating the shared proxy can briefly interrupt traffic on its listeners. The existing direct PROD listener on port 13000 is independent.

## Scheduled application updates for DEV, SIT and STG

Use this only on a trusted private Desktop with WSL Ubuntu, Docker Desktop and the systemd user manager running. GitHub metadata and checksums are trusted here. Each environment needs its own initialized Compose project and working Caddy route. PROD is excluded. Updating applications can briefly interrupt requests.

Copy reviewed versions of `checks/deploy_agent.py`, `checks/deploy.py` and `checks/dev_update.py` into `~/deployments/ai-hr-assistant/agent`. Install the shared deploy.py before replacing the DEV entry point. The updater never installs its own code. From that directory, preview each environment before enabling timers.

```bash
python3 dev_update.py
python3 deploy.py --env sit
python3 deploy.py --env stg
```

Append `--apply` to apply once. Copy the four unit files from `deploy/systemd/` to `~/.config/systemd/user/`. Keep the original DEV timer and use template instances for SIT and STG only.

```bash
systemctl --user daemon-reload
systemctl --user enable --now aihr-dev.timer aihr@sit.timer aihr@stg.timer
systemctl --user list-timers 'aihr*'
journalctl --user -u aihr@sit.service -n 80 --no-pager
```

DEV checks every five minutes. SIT and STG check about every 15 minutes with up to 45 seconds of randomized delay. Disable future checks before maintenance with `systemctl --user disable --now aihr@sit.timer` and wait for any active `aihr@sit.service` to finish. Substitute the corresponding unit names for other stages.

Fully stopped stacks are skipped. Partial stacks, pending migrations and config mismatches block updates. DB images stay pinned. On a failed app restart or proxy check, the updater attempts to restore the prior images and records the tag in the target directory's `.failed-release`. Investigate before clearing that marker. Keep `.previous.yaml` and previous images for recovery. After an interrupted update compare running images with the override before resuming.

## Daily PROD backup and restore drill

Copy reviewed `checks/prod_backup.py` to `~/deployments/ai-hr-assistant/agent/` and `deploy/systemd/aihr-backup.{service,timer}` to `~/.config/systemd/user/` on the Ubuntu Docker host. Run as the deployment user. Keep Docker Desktop and WSL running. The user timer runs at 03:00 Asia/Kuala_Lumpur, catches a missed run when activated and retries failures at 15-minute intervals with a four-start limit per two hours.

```bash
cd ~/deployments/ai-hr-assistant/agent
systemctl --user daemon-reload
systemctl --user start aihr-backup.service
journalctl --user -u aihr-backup.service -n 40 --no-pager
python3 prod_backup.py --list
python3 prod_backup.py --verify latest
systemctl --user enable --now aihr-backup.timer
systemctl --user list-timers aihr-backup.timer
```

Run `python3 prod_backup.py --backup` for an extra verified backup. The lock prevents overlapping jobs. To verify an older archive, replace latest with the exact auto-* directory name. Each run dumps the database in aihr-prod-db-1 to a private temporary directory, checks SHA-256, and restores into a disposable network-isolated container using the same local image. The drill checks Alembic, pgvector and reads key tables. It skips ownership and grants. It never restores into the running database. Allow room for the dump and a full restored database. If interrupted forcibly, inspect leftover aihr-restore-* containers and .pending-* directories before cleanup.

After success the newest seven automated archives remain in `~/deployments/ai-hr-assistant/backups/prod/` with UTC names. Manual .dump files are preserved. Monitor journal failures and the newest archive date. These archives contain sensitive data in plaintext. Copy verified backup directories to separate protected storage and keep separate secure copies of deployment secrets. A local backup alone cannot recover a lost Desktop. Real disaster recovery requires a compatible PostgreSQL and pgvector image, a separately provisioned database and application role, and validation before routing traffic. Never run pg_restore directly against the live database.

## Project image maintenance

On the deployment host, place `checks/storage_maintenance.py` in the agent directory. Run `python3 storage_maintenance.py` for a preview. Run `python3 storage_maintenance.py --apply` to recompute candidates and remove unused digest references without an age threshold. The four Compose projects must be initialized. Avoid manual pulls and container changes during cleanup.

Only single-digest frontend, backend and db images from this project's GHCR namespace qualify. Containers including stopped ones, Compose pins, previous and candidate overrides, and Blue and Green records protect references. Images cached only for future deployment can be removed and may need downloading again. No container, volume or network pruning is performed. Docker disk usage includes shared layers.

For optional weekly cleanup, review the preview, install `deploy/systemd/aihr-storage.service` and `aihr-storage.timer` under `~/.config/systemd/user/`, then run `systemctl --user daemon-reload` and `systemctl --user enable --now aihr-storage.timer`. The timer schedules deletion on Sundays at 04:00 Asia/Kuala_Lumpur and can catch up after downtime. Review `journalctl --user -u aihr-storage.service`. Disable with `systemctl --user disable --now aihr-storage.timer`.

## Supported target

A single Docker host running a private portfolio demo on loopback. Use [the quick start](../README.md#run-locally) on Windows. The first build requires network access to install dependencies, compile pgvector and obtain the checksum-verified multilingual encoder. No global npm or Python package installation is required for Compose.

| Service | Local address | Readiness |
| --- | --- | --- |
| Next.js | http://127.0.0.1:3000 | HTTP 200 from the root page |
| FastAPI | http://127.0.0.1:8000/docs | GET /health checks the employee table |
| PostgreSQL | 127.0.0.1 on POSTGRES_PORT, default 55432 | pg_isready |

The frontend runs a standalone Next.js build as the node user. The API origin is set at build time to the Compose backend service. FastAPI runs as UID 10001 and applies Alembic migrations before serving requests. PostgreSQL 18 uses the named pgdata volume mounted at /var/lib/postgresql. The vector extension is created by the policy migration.

## Operate the stack

The following commands apply only to the local development stack. For the shared PROD database and live slots, follow the [operator runbook](runbook.md). From the repository root, inspect state, migrations and the local API with PowerShell.

```powershell
docker compose config --quiet
docker compose ps
docker compose exec -T backend alembic current
Invoke-RestMethod http://127.0.0.1:8000/health
docker compose logs --tail 50 backend
```

- Stop with `docker compose down`. Keep the volume, project name and original environment files. Start again with `docker compose up -d --wait`.
- After code changes, back up the database and run `docker compose up -d --build --wait`. The services copy source at build time. For an environment-only change, recreate the backend and refresh the page.
- Keep backups outside the repository. A PostgreSQL custom-format backup can be created with DBeaver using the database credentials in your private environment file. Test recovery on a separate database before relying on a backup.
- A failed migration blocks startup. Inspect the backend log and migration revision before retrying. Reverting code alone does not restore the database schema.
- If demo credentials stop working, check the original ignored .env.demo file. Re-running the seed preserves existing accounts and passwords.

## Limits

This stack is designed for fictional data and trusted uploads. Public hosting requires separate work on TLS, secure cookies, rate limiting, secret management, file isolation, retention policies, restricted database privileges, monitoring and tested recovery. The original documents, messages, leave reasons and citations persist in PostgreSQL. Treat its backups as private. Review what can leave the machine before enabling [OpenAI mode](reference.md#optional-openai-mode).

# Operator runbook

[Release architecture](delivery.md) · [Initial setup](deployment.md) · [Application tests](verification.md)

Use this guide on an initialized private deployment. Run Bash commands as the Ubuntu deployment user. Use a separate PowerShell terminal on an authorized client for the external check. Keep SSH open until that check passes. Never paste passwords, cookies, environment files or database dumps into a public issue.

## Check the live route

On the host, record the configured color, both release tags and the response headers before changing anything.

```bash
cd ~/deployments/ai-hr-assistant/agent
python3 prod_deploy.py
curl -sS -D - -o /dev/null http://127.0.0.1:13010/
curl -sS -D - -o /dev/null http://127.0.0.1:13010/api/auth/me
docker ps --format 'table {{.Names}}\t{{.Status}}'
```

From the client, enter the Desktop's private Tailscale hostname or IP.

```powershell
$server = Read-Host "Desktop Tailscale name or IP"
curl.exe -sS -D - -o NUL "http://${server}:13000/"
curl.exe -sS -D - -o NUL "http://${server}:13000/api/auth/me"
```

Expect HTTP 200 on the home page and 401 on the anonymous identity request. Both should return `X-AIHR-Proxy: caddy` and the same `X-AIHR-Slot` value as the active color. If the host passes and the client fails, check `tailscale serve status` in Desktop Windows PowerShell. Tailnet TCP 13000 should forward to `127.0.0.1:13010`. Preserve the separate SSH and non-production mappings.

The legacy frontend and backend can be stopped. Their parent Compose project still owns PostgreSQL and its network. Keep that project up. Use `prod_deploy.py` for the serving color. The original `deploy_agent.py --env prod` comparison inspects the legacy project.

## Prepare a release

1. Review the [promotion checks](development-workflow.md#review-and-promote). Confirm the intended commit, tested STG digests and a recent verified backup. Check free space on the physical host as well as Docker. Preparing a slot replaces its previous contents.
2. Run **Deploy - PROD** on `release_prod` with `DEPLOY-PROD`. Wait for the publisher to finish. Host scripts and systemd units have a separate installation process. Review and install changed tools from the pinned commit before using them.
3. Compare the three image digests below. If STG has advanced, compare against the original STG run for this candidate. Stop on a mismatch. Use the exact verified PROD tag.

```bash
python3 deploy_agent.py --list --env stg
python3 deploy_agent.py --list --env prod
python3 prod_backup.py --list
docker system df
read -r -p "Verified prod-RUN_ID-ATTEMPT tag: " tag
python3 prod_deploy.py --prepare "$tag"
```

Wait for `READY` and confirm that the previous color still serves requests. If the Alembic check fails, leave traffic unchanged and plan the schema migration separately. An image rollback cannot undo a schema change.

## Switch and roll back

This example assumes **Blue is active** and the controller reported **READY green**. Reverse the colors for a Blue release. For a first deployment from legacy, follow [initial cutover](deployment.md#manual-prod-blue-green-deployment).

```bash
python3 prod_deploy.py --switch green
python3 prod_deploy.py
```

Repeat the [host and client checks](#check-the-live-route). Sign in, verify the expected build, open a known fictional employee and check their leave history. Keep Blue running. Record the tag, build, active color, test results and time in the release notes.

The controller attempts to restore the previous route on a failed reload or probe. If the checks pass but the application regresses, verify the previous slot is still healthy and switch back.

```bash
python3 prod_deploy.py --switch blue
python3 prod_deploy.py
```

Repeat both route checks. If the controller reports a route mismatch, inspect the live Caddyfile and proxy logs before reloading. The repository copy points to legacy. Copying it over the live file can redirect users to stopped containers.

## Scheduled jobs

Inspect the installed units. A file in the repository alone does not enable a timer.

```bash
systemctl --user list-timers --all 'aihr*'
systemctl --user --failed
journalctl --user -u aihr@sit.service -n 40 --no-pager
```

| Timer | Schedule when enabled | Evidence and next action |
| --- | --- | --- |
| `aihr-dev.timer` | About 5 minutes | Check `aihr-dev.service` for the verified tag and deployment result. |
| `aihr@sit.timer`, `aihr@stg.timer` | About 15 minutes | Check the matching service. A stopped stack stays stopped. |
| `aihr-backup.timer` | Daily at 03:00 MYT | Check for both `RESTORE OK` and `BACKUP VERIFIED`. |
| `aihr-storage.timer` | Sunday at 04:00 MYT | Review image removal logs. A busy deployment lock can block cleanup. |

For a failed non-production update, pause its timer and inspect the service journal. Compare the running digests with the current override and `.previous.yaml`. A failed restart or route check can leave a `.failed-release` marker. Resolve the failure before retrying. See [pause and resume](deployment.md#scheduled-application-updates-for-dev-sit-and-stg).

## Backup and recovery

```bash
journalctl --user -u aihr-backup.service -n 40 --no-pager
python3 prod_backup.py --list
python3 prod_backup.py --verify latest
```

The drill uses the local PROD database container's image and a temporary isolated database. It checks the archive checksum, performs a full logical restore and reads application tables. It needs the source container metadata, Docker and enough free space. The latest seven successful automatic backups remain on the host. Keep separately protected copies off the machine.

For data loss, stop writes and preserve the affected database first. Select a known-good archive from before the incident. Provision a separate compatible PostgreSQL and pgvector instance, recreate roles and grants, restore there and reconcile records written since the backup. Validate application access before redirecting clients. The shipped script automates the drill only. A production database replacement requires an operator. See [backup setup and limitations](deployment.md#daily-prod-backup-and-restore-drill).

## Storage maintenance

```bash
docker system df
python3 storage_maintenance.py
```

Review the candidate list. If appropriate, run `python3 storage_maintenance.py --apply`. It recomputes eligibility and can remove unreferenced cached images immediately. Check `docker system df`, `docker volume ls` and both routes afterwards. See the [image retention rules](deployment.md#project-image-maintenance). Docker's reported space savings can differ from physical disk space freed on Windows.

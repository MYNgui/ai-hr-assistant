# Docker deployment

## Supported target

A single Docker host running a private portfolio demo on loopback. Use [the quick start](../README.md#run-locally) on Windows. The first build requires network access to install dependencies, compile pgvector and obtain the checksum-verified multilingual encoder. No global npm or Python package installation is required for Compose.

| Service | Local address | Readiness |
| --- | --- | --- |
| Next.js | http://127.0.0.1:3000 | HTTP 200 from the root page |
| FastAPI | http://127.0.0.1:8000/docs | GET /health checks the employee table |
| PostgreSQL | 127.0.0.1 on POSTGRES_PORT, default 55432 | pg_isready |

The frontend runs a standalone Next.js build as the node user. The API origin is set at build time to the Compose backend service. FastAPI runs as UID 10001 and applies Alembic migrations before serving requests. PostgreSQL 18 uses the named pgdata volume mounted at /var/lib/postgresql. The vector extension is created by the policy migration.

## Operate the stack

From the repository root, inspect state, migrations and the local API with PowerShell.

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


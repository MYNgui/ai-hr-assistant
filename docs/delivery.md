# From pull request to production

[Application architecture](architecture.md) · [Branch rules](development-workflow.md) · [Installation](deployment.md) · [Operator runbook](runbook.md)

A GitHub Actions run answers **which images passed verification?** The Desktop host answers **which version is serving requests?** These can differ. For example, a successful PROD publication can coexist with an older Blue slot until an operator switches traffic.

## Release pipeline

```mermaid
flowchart TD
    PR["Issue + topic PR"] --> CI["Check branch direction and run tests"]
    CI -->|Squash merge| DEV["release_dev · build and test"]
    DEV -->|Push three images| REG["GHCR · tree tag and SHA-256 digests"]
    DEV -->|Merge PR| SIT["release_sit · verify by digest"]
    SIT -->|Merge PR| STG["release_stg · verify by digest"]
    STG -->|Merge PR| PROD["release_prod · manual DEPLOY-PROD"]
    REG -.-> SIT
    REG -.-> STG
    REG -.-> PROD
    DEV --> PUB["GitHub Releases · one manifest per environment"]
    SIT --> PUB
    STG --> PUB
    PROD -->|After verification| PUB
    PUB -->|Host pulls and validates metadata| AG["Desktop deployment tools"]
    AG --> AUTO["DEV / SIT / STG timers"]
    AG --> MAN["PROD operator prepares and switches"]
```

The diagram assumes registry and manifest publication are enabled. A failed verification blocks that run's publication. When registry support is off, CI still tests a disposable stack. The [workflow settings](deployment.md#release-manifests) control publication per branch.

| Decision | Implementation | What to check |
| --- | --- | --- |
| Is the PR allowed? | [Branch rules](../checks/branch_rules.py) and [PR workflow](../.github/workflows/ci.yml) | Topic branches target DEV. Release branches advance one stage per PR. |
| Does the application work? | [Reusable job](../.github/workflows/reusable-verify.yml) and [verification harness](../checks/verify.py) | Schema, backend tests, AI evaluations and browser journey |
| Is this the tested build? | [Registry script](../checks/registry.py) | Compare the Git tree and frontend, backend and DB digests across stages. |
| Should the host accept it? | [Release agent](../checks/deploy_agent.py) | Repository, environment, tag, asset checksum, image namespace, commit and successful workflow attempt |
| Should users see it? | [PROD controller](../checks/prod_deploy.py) | A healthy prepared slot, explicit switch and successful checks through Caddy |

### Why compare Git trees and image digests?

A merge commit can change the commit SHA while keeping every tracked file identical. DEV publishes `tree-<git-tree-id>` tags so later branches can find those builds. A tag can move on a rebuild. Compare the resolved digests before promotion and pin them in Compose. Even a documentation change produces a new tree.

The login page displays the frontend build revision. A promoted image may still show the original DEV build SHA. Use the release manifest to trace that artifact to each merge commit. The running DB image can intentionally lag behind the published DB digest.

## Private host and network boundaries

```mermaid
flowchart TB
    Client["Authorized device"] --> TS["Tailscale Serve on Windows"]
    TS -->|"13000 to loopback 13010"| C["Caddy · PROD listener"]
    TS -->|"13001 / 13002 / 13003"| S["Caddy · STG / SIT / DEV listeners"]
    subgraph Host["Docker Desktop with WSL deployment tools"]
        C -->|Active in this example| B["Blue · Next.js and FastAPI"]
        C -. Standby .-> G["Green · Next.js and FastAPI"]
        B --> DB[("PROD PostgreSQL + pgvector")]
        G --> DB
        S --> STG["STG app"] --> SD[("STG DB")]
        S --> SIT["SIT app"] --> ID[("SIT DB")]
        S --> DEV["DEV app"] --> DD[("DEV DB")]
    end
```

The two Caddy boxes represent listeners on **one proxy container**. The same port number can have different destinations. Tailnet port 13000 reaches Caddy through host loopback 13010. A request sent directly to host loopback 13000 bypasses Caddy and depends on the retired legacy frontend. Use the [routing checks](runbook.md#check-the-live-route) to distinguish them.

Each slot has its own private `backend` DNS alias. Only the web service joins the shared PROD edge network. The API also joins the existing database network. Each non-production project has its own database volume and a dedicated proxy network. [Caddy](../deploy/proxy/config/Caddyfile) rewrites non-production cookie names because cookies on the same host can cross ports.

## Blue-green cutover

```mermaid
sequenceDiagram
    actor Op as Operator
    participant Agent as Controller
    participant Proxy as Caddy
    participant Old as Blue
    participant New as Green
    participant DB as PostgreSQL
    Op->>Agent: Prepare verified PROD tag
    Proxy->>Old: Serve traffic
    Agent->>New: Pull images and check schema
    New->>DB: Check Alembic heads
    alt Schema incompatible
        Agent-->>Op: Stop preparation
    else Schema current
        Agent->>New: Start and check health
        Agent-->>Op: READY green
        Op->>Agent: Switch to green
        Agent->>Proxy: Reload PROD route
        Proxy->>New: Forward requests
        Agent->>Proxy: Check HTTP status and slot
        alt Checks fail
            Agent->>Proxy: Restore prior route
            Proxy->>Old: Resume forwarding
        else Checks pass
            Agent-->>Op: ACTIVE green
        end
    end
```

[Slot Compose](../deploy/slot.yaml) starts Uvicorn directly. A pending migration requires a separate plan. Both versions must understand the stored data. Switching back redirects future requests and preserves writes made after cutover. Preparing the next release can replace the prior rollback slot.

## Security and availability

- **Release access**. Only the DEV verification job requests package write access. Publishers have repository contents write access. The host pulls public releases and images. GitHub Actions needs no SSH key or inbound deployment webhook.
- **Trust boundary**. GitHub metadata and checksums detect inconsistencies. A compromised publishing workflow could still publish matching metadata. Protect branch settings, review workflow changes and install host scripts separately from a reviewed commit.
- **Application access**. Tailscale controls network reachability. FastAPI enforces session, role and ownership checks for every protected action. The optional AI provider has no direct database connection or approval tool. See [model boundaries](architecture.md#boundaries-and-trade-offs).
- **Failure domain**. The slots share a host, proxy and PROD database. Switching covers application failures only. Host loss, an incompatible schema or a failed proxy can affect both slots. Keep a separately protected copy of verified backups and deployment secrets.

Use fictional data. This single-host portfolio configuration lacks public-facing TLS termination, hardened cookie settings and multi-host failover. Follow the [operator runbook](runbook.md) for the evidence to collect before and after a switch.

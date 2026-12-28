# AI HR Assistant

Employees can look up company policies, check their own remaining leave and prepare a request in one conversation. HR reviews the request in a separate queue. Every submission requires explicit employee confirmation.

**Next.js · TypeScript · FastAPI · PostgreSQL 18 · pgvector · Docker Compose**

[Demo walkthrough](docs/demo.md) · [Architecture](docs/architecture.md) · [Verification](docs/verification.md) · [API and development](docs/reference.md)

![Employee reviewing a leave request before submission](docs/screenshots/review.png)

## What the assistant can do

| Employee question | Source of the answer |
| --- | --- |
| What is the annual leave policy? | Text from an uploaded PDF or DOCX, with an expandable source |
| How many days do I have left? | The signed-in employee's entitlement, approved days and pending reservations |
| Can I apply for 3 days of annual leave in 2027? | An allowance check, followed by weekday and overlap checks once dates are known |
| Help me apply for leave | A review card. Only **Confirm & submit** sends a pending request to HR. |

The included fictional policy describes 16 days of leave. A fresh employee account has 14. This distinction is intentional. A document can explain the rules, while only the leave service determines the available balance.

See the [development workflow](docs/development-workflow.md) for branch naming, PR checks and release promotion.

## Run locally

Start Docker Desktop. From the repository root in PowerShell with Python 3.12 available, run

```powershell
.\setup.ps1
docker compose up -d --build --wait
.\seed-demo.ps1
```

Setup preserves the database password and fills in missing secrets in `.env`. It also generates three random local passwords in `.env.demo`. Keep both ignored files private. Run setup on existing Phase 1 installations before rebuilding. The backend applies migrations at startup. The demo seed skips existing profiles and accounts and does not reset passwords. Keep the original files when reusing the database volume.

| Account | Local password variable | Permissions |
| --- | --- | --- |
| admin@example.com | DEMO_ADMIN_PASSWORD | Employee CRUD, leave reviews and allowances |
| hr@example.com | DEMO_HR_PASSWORD | List, read, create and update employees, manage leave |
| employee@example.com | DEMO_EMPLOYEE_PASSWORD | View EMP-1001, request leave and view personal history |

Sign-in email is separate from the editable employee email. User accounts are provisioned by the local seed. There is no public sign-up or password recovery flow. Setting an employee to inactive through the API revokes linked sessions. Deleting a profile linked to an account, leave request or allowance returns 409.

Open [Employees](http://127.0.0.1:3000), [Swagger UI](http://127.0.0.1:8000/docs) or [Health](http://127.0.0.1:8000/health). Run `docker compose down` to stop while keeping data. Run `docker compose up -d --wait` to restart.

The first build downloads dependencies and a checksum-verified multilingual encoder. After setup, the default **Local demo** runs without a paid API. It uses local embeddings, extractive retrieval and rule-based tool selection. [Optional OpenAI mode](docs/reference.md#optional-openai-mode) uses Responses function calling and can incur charges.

### Try it

1. Sign in as HR and publish [Annual Leave Policy.docx](examples/Annual%20Leave%20Policy.docx) in Policies.
2. Use a separate browser profile to sign in as Employee. Ask **年假有多少天？** and expand the source. Then ask **What is my leave balance for 2027?**
3. Ask **Can I apply for 3 days of annual leave in 2027?** Fill in the card. Try switching between the floating assistant and full chat before confirming.
4. Review the pending request as HR. The [walkthrough](docs/demo.md) shows the exact dates, actions and expected results.

| Policy retrieval | Leave review |
| --- | --- |
| ![Policy citations](docs/screenshots/policy.png) | ![HR review queue](docs/screenshots/queue.png) |

## Verify a clean deployment

With Docker Compose, Python 3.12, Node.js 24 and Edge on Windows or Chrome on Linux, run from the repository root.

```powershell
npm ci --prefix checks --ignore-scripts
python checks/verify.py
```

This builds a disposable stack, applies migrations, runs the backend and AI checks, and drives a real browser through publication, submission and approval. The [verification guide](docs/verification.md) explains each gate and how to regenerate the screenshots.

## Design and scope

- One FastAPI service owns permissions, transactions and validation. The form and assistant share eligibility checks. Row locks prevent concurrent requests from spending the same days.
- PostgreSQL holds employee records, leave requests, documents, 384-dimensional passage vectors and user-scoped chat history. Alembic manages schema changes.
- The frontend streams replies over NDJSON. Tool results are formatted locally and excluded from future model prompts. Approval is never a model tool.
- The deployment targets a local, single-company portfolio demo. Use trusted fictional data only. [Deployment notes](docs/deployment.md) cover persistence, operation and limits.

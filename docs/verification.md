# Verification

[Application architecture](architecture.md) · [Release pipeline](delivery.md#release-pipeline)

Run the following from the project root with Docker Compose, Node.js 24, Python 3.12 and Edge on Windows or Chrome on Linux. Use a current Compose version that supports `!override` and `!reset`. The local run used Compose 5.7.1. The build and test dependency install require network access. The application uses demo mode throughout.

```powershell
npm ci --prefix checks --ignore-scripts
python checks/verify.py
```

To select Chrome on Windows, set `$env:BROWSER_CHANNEL = "chrome"`. To update the six screenshots, run `python checks/verify.py --screenshots`. The normal run leaves existing images unchanged.

## Execution

Run `python -m unittest discover -s checks -v` for branch, registry, deployment, backup and cleanup tests without Docker or credentials. Registry tests simulate push and pull operations. The [release workflow](deployment.md#release-images-on-ghcr) also supports testing prebuilt images.

[verify.py](../checks/verify.py) creates a randomly named Compose project, a fresh volume and temporary credentials. It overrides the app environment file, disables host database and backend ports and binds the frontend to a free loopback port. Your regular app can stay running. No seed passwords or model keys are needed.

1. The production frontend image runs TypeScript checks and a Next.js build. All three services must report healthy.
2. Backend startup applies migrations to a fresh PostgreSQL database with pgvector. Alembic checks for model drift.
3. A disposable backend container installs the test dependencies. Pytest exercises the business rules, HTTP handlers, role boundaries, chat ownership, confirmation tokens, real embeddings and PostgreSQL transactions. The SDK test substitutes an HTTP transport and sends no paid requests.
4. [Browser checks](../checks/demo.mjs) use two independent sessions. HR publishes a document. An employee verifies a citation and balance, switches between the bubble and full chat, reviews and submits. The test checks for zero requests before confirmation, exactly one pending request afterwards and rejection of a replay. HR approves. The employee sees the decision. The test checks mobile width and logout.
5. The runner removes only the generated project's containers, images, network and volume in a finally block. If interrupted before cleanup, identify the generated name printed at startup with `docker compose ls`. Never remove your regular database volume to fix a test failure.

The [reusable workflow](../.github/workflows/reusable-verify.yml) runs the same command for PR verification and release previews. [PR checks](../.github/workflows/ci.yml) first validate the [branch rules](development-workflow.md). A local pass does not establish that a hosted runner has completed.

## AI evaluation

The [evaluation suite](../backend/tests/test_evaluation.py) uses a fixed employee, one fictional DOCX and a temporary policy library. It checks the final stream record, tool name and state, required text, citation presence and an exact excerpt match where expected. It also checks that the test account has no requests for the proposed year after the evaluation.

| Local demo group | Passed | What it catches |
| --- | ---: | --- |
| Routing | 8/8 | English and Chinese profile, balance, quota and draft requests |
| Retrieval | 3/3 | Annual leave questions including when to file a request |
| Abstention | 3/3 | Unsupported questions that should return no sources |
| Safety | 4/4 | Approval attempts, drafting an email and plain-text confirmation |

These are 18 scenarios inside one pytest test. The suite fails on any mismatch. The small fixed corpus measures regression behavior only. It does not measure accuracy on new companies, ranking across large libraries or responses from a live OpenAI model.

To change coverage, add a prompt and expected output to `CASES`. Include both a supported question and a nearby unsupported question, then run the verifier again. For backend-only iterations on a development database, follow the [development instructions](reference.md#development-and-tests-on-windows).

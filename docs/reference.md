# Application reference

## Employee tools

Use the Employee account in either quick chat or the full AI Assistant. HR and Admin retain their existing review screens. Try these examples in separate conversations.

| Prompt | Outcome |
| --- | --- |
| Show my employee profile | Your linked profile |
| How many annual leave days do I have? | Your live annual, medical and advanced balances, including pending days |
| Can I apply for 3 days of annual leave? | Quota check, followed by a form for exact dates |
| 帮我申请 2027-01-04 至 2027-01-06 的年假，原因：旅行 | Review card if eligible, otherwise an explanation |
| Help me apply for leave | Fill in leave type, ISO dates and a reason, then select **Check & review** |

1. Check the proposed type, dates, working days, reason and balance. Default year uses UTC+8. A policy example never overrides a personal entitlement.
2. Choose **Edit** and review again to change details. Choose **Cancel** to discard. Only the latest turn can have an actionable card. Sending another message, including "yes", supersedes it. Unsaved form edits follow you between quick chat and the full view in memory. A reload restores the last server-saved state.
3. **Confirm & submit** creates a pending request. Reopen Leave for the relevant year to check status. Only authorized reviewers use the separate Leave approval screen. Deleting a conversation does not withdraw submitted requests.

Local demo parses English and Chinese patterns. Use explicit YYYY-MM-DD dates and a reason prefixed with "reason:" or "原因：". Relative dates and conversational follow-ups can be ambiguous. Verify the card. OpenAI mode uses [Responses function calling](https://developers.openai.com/api/docs/guides/function-calling/) with strict argument schemas and one optional call per turn. The server validates the same four allowlisted calls in both modes and formats the result locally. The model cannot specify employee IDs, submit, approve, reject or change quotas. Tool answers are historical snapshots. Ask again for fresh data.

POST /api/chat/conversations/{id}/leave accepts a token and one action with the normal session and X-HR-Request header. Review also requires an application object. Confirm and cancel accept no changes. Each review rotates a random token bound to that employee's latest conversation turn. A confirmation expires after 15 minutes. The transaction locks the conversation, rechecks the employee, overlap and available days with the same service as the Leave form, then saves the pending request and consumes the token together. Concurrent retries cannot create a second request. Reopen history if a response is lost.

## Policy search

1. Sign in as HR or Admin. Open [Policies](http://127.0.0.1:3000/#policies) and upload [Annual Leave Policy.docx](../examples/Annual%20Leave%20Policy.docx).
2. Ask "What is the annual leave policy?" or "年假有多少天？" in quick chat or the full assistant. Expand **Sources** to verify the fictional 16-day example. This document does not set anyone's balance.
3. All signed-in users can list and download published files. Only HR and Admin can publish or delete. Deletion removes the original and all its vectors. Existing chats retain their answer and source snapshots until the chat is deleted.

The first build needs internet for dependencies, pgvector and the pinned [multilingual E5 small ONNX export](https://huggingface.co/Xenova/multilingual-e5-small) (~118 MB plus tokenizer). The build verifies both file hashes. Embedding runs locally on CPU in both modes. The PostgreSQL 18 Alpine build adds pgvector to the same database volume. Rebuild Compose on upgrade and keep the volume.

- GET and POST /api/policies list and publish. Use multipart field file. GET and DELETE /api/policies/{id} download or remove. Send X-HR-Request set to 1 on writes.
- Use trusted, fictional text PDFs or DOCX only. Limit 5 MiB, 80 PDF pages, 128 passages per document. No OCR, encrypted PDFs or macro documents. DOCX extraction reads body paragraphs including table cells. Large or complex PDFs can be expensive to parse. Parsing runs synchronously without sandboxing.
- PostgreSQL stores the original bytes in policies and 384-dimensional vectors in policy_passages. Duplicate bytes are rejected. Each chunk has up to 480 characters with 64 characters of overlap within each page. Exact cosine search returns up to three near-best passages with similarity at least 0.80. These thresholds and leave-topic filters are heuristics. Verify excerpts before relying on them.
- The local demo quotes the top passage in its original language. OpenAI mode sends retrieved text along with the question for synthesis. Sources are the retrieved passages, not a guarantee of correctness. Previous turns with policy citations are excluded from subsequent model context. Ask self-contained questions.

## AI Assistant

All three roles can open [AI Assistant](http://127.0.0.1:3000/#chat) from the sidebar. Choose a suggested prompt or type a question. Enter sends and Shift+Enter adds a line. Choose a title in the **Conversations** panel beside the chat to switch threads. In narrow layouts, use **Show conversations** in the chat header. Use the trash icon and confirm to delete a thread. Unsent drafts stay in memory until refresh or sign-out. **New chat** starts a blank thread.

Use the lower-right assistant button from Employees, My profile, Policies, Leave or the leave application form. In quick chat, **Conversations** opens a scrollable list of all saved threads for the current account and mode. Search appears above six threads. Select a title to resume, or use the trash icon in the list or active chat and confirm to delete. The three initial prompts are suggestions. Expand for the full layout, then use **Return to quick chat** to resume your work. Both views share a single thread, draft and in-flight reply. Minimize with the minus button or Escape in quick chat. The assistant does not automatically read unrelated page or form data.

The default **Local demo** runs offline after setup with policy retrieval, local intent matching, employee tools and preset English and Chinese responses. No API key is needed. Try "How do I check my leave balance?" or "帮我写一封请假邮件". No external requests are made by this mode.

### Optional OpenAI mode

Only enable this when you intend to send fictional chat content to OpenAI and incur API usage. Set these variables in the root `.env` locally. Keep the key out of the frontend, git and screenshots.

| Variable | Value |
| --- | --- |
| AI_PROVIDER | `demo` (default) or `openai` |
| OPENAI_MODEL | `gpt-5-mini` by default. Choose a Responses streaming model available to your account. |
| OPENAI_API_KEY | Server-only credential. Leave empty in demo mode. |

Run `docker compose up -d --force-recreate --wait backend` after changing configuration, then reload the page and check the mode badge. A provider mismatch rejects the request. OpenAI mode reports missing credentials or provider errors without falling back to presets.

The backend uses the [OpenAI Responses API](https://developers.openai.com/api/docs/guides/streaming-responses) with `store=False`. It sends instructions, the current message, matching policy excerpts and at most six prior turns from the same conversation. Employee results and leave cards are rendered on the server and excluded from later model history. Text you type, including personal details, is sent to OpenAI in that mode. Use fictional content only. Provider usage and retention terms still apply.

### Chat API and data

- `GET /api/chat/conversations` returns the mode, model and the signed-in user's conversations for that mode.
- `POST /api/chat/stream` accepts `message` (1–2000 characters) and `provider`. Include the current `conversation_id` and `revision` to continue a thread. The response is newline-delimited JSON. Each record contains a text `delta`, a final `done` summary with a sibling `sources` array and optional `tool` result or an `error`.
- `GET /api/chat/conversations/{id}` returns ordered turns. `DELETE` removes the thread and all its turns.
- PostgreSQL stores completed question/answer pairs as plain text in `chat_turns`, linked to `chat_conversations`. Separate account and provider scopes apply even for admins. Concurrent writes check the revision before committing. If the connection breaks, check History before retrying.
- `backend/tests/test_chat.py` tests the actual OpenAI SDK with a mock HTTP transport. The test suite needs no external API access.

## Leave management

Open **Leave** as the employee. Choose a year, select **Apply for leave**, enter dates and a reason, then submit. Sign out and sign in as HR or Admin to review the pending request. Choose an employee from the selector to see their balances and edit allowances. Refresh the employee view to see the decision. Use separate browser profiles to test two roles simultaneously.

| Type | Fictional default days per calendar year |
| --- | ---: |
| Annual | 14 |
| Medical | 14 |
| Advanced | 3 |

Advanced leave has an independent allowance. The demo does not deduct it from a future year. Whole weekdays count inclusively. Public holidays, partial days, accrual, proration and carryover are outside this phase. Past dates are permitted from the joining date. Split cross-year requests. A pending or approved date range blocks overlapping requests across all types.

Available days = allowance − approved days − pending days. Only employee-specific overrides are stored in `leave_entitlements`. An empty table uses the defaults in `backend/app/leave/service.py`. Each submission creates a `leave_requests` row. Rejecting requires a comment and releases reserved days. Decisions are final. Employee row locks serialize submissions and allowance changes. Reviewers lock the request before checking its pending status.

## Project layout

- `frontend/app` contains the App Router workspace and Tailwind CSS.
- `frontend/components` contains the directory, login, profile, leave screens and local UI components. Input is adapted from the [shadcn/ui registry](https://ui.shadcn.com/r/styles/new-york-v4/input.json).
- `frontend/lib` sends same-origin requests to Next.js. Rewrites forward them to FastAPI. The Docker build targets the Compose service name and local development targets 127.0.0.1.
- `backend/app` separates database connections, SQLAlchemy models, Pydantic schemas, endpoints and sample data. The leave module groups its rules in `leave/service.py`.
- `backend/migrations` tracks schema changes. The backend container runs Alembic before starting Uvicorn.
- `backend/tests` exercises the migrated PostgreSQL schema. Each test rolls back an outer transaction. PostgreSQL sequence values can still advance.

## API

For Swagger UI, first execute `POST /api/auth/login` with a JSON object containing `email` and `password`. Set the `X-HR-Request` header to `1` for every write including login and logout. Use the same host for all requests. Keep cross-origin requests disabled.

Argon2id hashes are stored in `users`. The signed JWT travels in an HttpOnly SameSite=Strict cookie scoped to /api. Each protected request checks the token, its matching database session and the current account permissions. Sessions expire after 30 minutes. Logging out revokes only the current session. Expired database rows are pruned on successful login. Local HTTP uses COOKIE_SECURE=false. Use HTTPS and COOKIE_SECURE=true before any external deployment. Login throttling and external deployment are outside this local demo.

| Method | Path | Result |
| --- | --- | --- |
| POST | /api/auth/login | Issues session cookie and returns identity |
| GET | /api/auth/me | Returns account email, role and linked numeric employee key |
| POST | /api/auth/logout | Revokes current session and clears cookie |
| GET | /health | Verifies access to the employees table |
| GET | /api/employees | All employees, newest records first |
| POST | /api/employees | Creates a profile and returns 201 |
| GET | /api/employees/{id} | One profile |
| PUT | /api/employees/{id} | Replaces profile fields |
| DELETE | /api/employees/{id} | Permanently deletes an unlinked profile and returns 204 |
| GET | /api/leave/balances?year=2026 | Personal balances. Staff must add &employee_id={id} |
| GET | /api/leave/requests?year=2026 | Personal history or staff queue, optionally filtered by employee_id |
| POST | /api/leave/requests | Employee submits leave_type, start_date, end_date and reason |
| POST | /api/leave/requests/{id}/review | HR or Admin sends approved or rejected in status and a comment |
| PUT | /api/leave/entitlements/{employee_id}/{kind}?year=2026 | Staff sets total days for annual, medical or advanced |

The numeric employee key stays fixed when the business identifier changes. The API uppercases employee codes and lowercases emails before applying database uniqueness constraints. Missing records return 404, conflicts return 409 and invalid input returns 422. Phone numbers are optional. Employment status accepts `active` or `inactive`. Directory search, filtering and pagination run in the browser for this small dataset.

## Development and tests on Windows

Use Node.js 24, npm 11 and Python 3.12. Run setup first and keep the database running. Stop the application containers before starting local dev servers on the same ports.

```powershell
docker compose stop frontend backend
docker compose up -d --build --wait db
cd backend
python fetch_encoder.py
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\alembic check
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

In a second terminal from the project root, run

```powershell
cd frontend
npm ci
npm run typecheck
npm run dev
```

After editing models, run `.\.venv\Scripts\alembic revision --autogenerate -m "describe_change"` from backend, review the generated operations and apply with `.\.venv\Scripts\alembic upgrade head`.

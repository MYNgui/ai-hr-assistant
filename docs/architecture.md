# Architecture

[Release and infrastructure diagrams](delivery.md) · [Verification](verification.md)

The application is a modular FastAPI service and a separate Next.js client. Business rules stay in Python so the Leave form, assistant and API all evaluate the same employee and date range.

```mermaid
flowchart TB
    U[Employee, HR or Admin] --> W[Next.js workspace]
    W -->|Same-origin /api| A[FastAPI session and role checks]
    A --> E[Employees]
    A --> L[Leave service]
    A --> P[Policy ingestion]
    A --> C[Chat and history]
    P -->|PDF and DOCX passages| V[Local E5 encoder]
    C -->|Question| V
    V -->|384 dimensional vectors| DB[(PostgreSQL 18 + pgvector)]
    C -->|Cosine search| DB
    C --> D[Local intent rules]
    C -. Optional messages and excerpts .-> O[OpenAI Responses]
    D --> T[Validated tool calls]
    O -. Optional tool request .-> T
    T -->|Read and check| L
    T -->|Own profile| E
    W -->|Explicit confirmation via API| F[Authenticated leave decision]
    F -->|Recheck and submit| L
    L --> DB
    E --> DB
    C -->|Turns and source snapshots| DB
```

## From a question to a pending request

```mermaid
sequenceDiagram
    actor Employee
    participant Web as Next.js
    participant API as FastAPI
    participant DB as PostgreSQL
    Employee->>Web: Ask to take leave
    Web->>API: Stream question with current revision
    API->>API: Validate session and parse proposed tool arguments
    API->>DB: Read own balances and conflicts
    API-->>Web: Text and structured draft or review card
    opt Missing fields or edits
        Employee->>Web: Complete details and check
        Web->>API: Review with token and application
        API-->>Web: Checked details with fresh token
    end
    Employee->>Web: Confirm and submit
    Web->>API: Confirm with token only
    API->>DB: Lock owned conversation and check latest proposal
    API->>DB: Lock employee and recheck dates and balance
    alt Valid and unexpired
        API->>DB: Commit pending request and consume token together
        API-->>Web: Request number
    else Stale or ineligible
        API-->>Web: Explain error and require another review
    end
```

Only an authorized reviewer can approve or reject through the separate Leave API. A confirmed request survives deletion of its chat. The 15-minute confirmation window begins at review. A later turn supersedes the previous proposal.

## Boundaries and trade-offs

- **Identity.** Argon2id password hashes, an HttpOnly JWT cookie and a revocable session row identify the user. API dependencies enforce roles and ownership. The assistant never receives a target employee ID as a tool argument.
- **Storage.** SQLAlchemy models and Alembic migrations own the schema. PostgreSQL stores original documents, passage vectors, leave requests and chat turns. Search uses exact cosine distance for this small corpus. No separate vector service is required.
- **Retrieval.** Up to three passages can be returned. Source snapshots preserve what the reader saw even after a policy changes. Deleting a document cannot erase text already present in a conversation.
- **Model boundary.** Demo uses deterministic routing, extractive answers and presets. OpenAI mode uses at most one strict function call per turn. The backend renders results directly and omits tool and cited turns from subsequent model history. User-entered messages and retrieved excerpts can reach OpenAI only in the optional mode.
- **Scope.** A single company shares all published policies. No tenant isolation, policy-level ACLs, OCR, background ingestion or public holiday calendars are implemented. Use fictional data.

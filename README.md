# NEXUS IQ

**Turn Business Data Into Intelligent Growth.**

NEXUS IQ is a multi-tenant business intelligence and marketing operations SaaS. It brings customer relationship management, campaign performance, content planning, workspace analytics, workflow automation and plan-aware team management into one workspace.

> **Project status:** Active development. Core product modules and a safe, simulated subscription experience are implemented. This repository is not a production deployment. Real payment processing, outbound social publishing and production operations still require separate integrations and verification.

## Product capabilities

- **Executive overview** — workspace performance summaries, honest empty states and CSV export.
- **Lead intelligence** — tenant-scoped lead creation, listing, status updates and deletion.
- **Marketing studio** — campaign lifecycle, budgets and campaign performance tracking.
- **Content planner** — create and manage content drafts, channels, schedules and statuses. Publishing to social networks is not connected.
- **Analytics** — daily revenue, spend, visitor and conversion records with reporting periods.
- **Campaign analytics** — spend, impressions, clicks, conversions, revenue, CTR, conversion rate and ROAS.
- **NEXUS IQ Copilot** — deterministic, data-grounded answers and recommendations; it is not currently powered by a generative model.
- **Growth insights** — threshold-based observations derived from recorded workspace data, not forecasts.
- **Workflow automation** — manual, lead-created and lead-status-changed triggers with audit-note and lead-status actions.
- **Workspace administration** — configurable reporting currency, role-based permissions and secure email invitations. Invitees must accept using the same verified Neon Auth email; invitation links expire after seven days and can be revoked.
- **Demo billing and entitlements** — persistent Starter, Growth and Scale plan selection, quotas and Growth Insights access. This is explicitly simulated; it does not collect payment details or charge customers.

## Subscription plans (demo)

| Plan | Leads | Campaigns | Automations | Members |
|---|---:|---:|---:|---:|
| Starter | 100 | 10 | 3 | 2 |
| Growth | 1,000 | 50 | 25 | 10 |
| Scale | Unlimited | Unlimited | Unlimited | Unlimited |

The workspace owner counts toward the member quota. The API enforces quotas when creating resources. Downgrades preserve existing records but prevent additional creation above the effective plan limit. Cancelled demo subscriptions use Starter entitlements.

## Roles

- **Owner** — full workspace administration and role assignment.
- **Admin** — workspace administration, excluding assigning or modifying another admin.
- **Member** — CRM, campaign and content work.
- **Analyst** — read-only analytics access.

Role checks are enforced in the API for supported write operations. The team screen sends one-time invitation emails through Resend when `RESEND_API_KEY`, `EMAIL_FROM` and `FRONTEND_URL` are configured. Links are tied to normalized email addresses, expire after seven days and can be revoked. The API accepts invitations only when the signed Neon Auth JWT contains the matching `emailVerified: true` claim. If email delivery is unavailable, the admin receives a secure link to share manually.

## Technology stack

- **Frontend:** React 19, TypeScript, Vite, Recharts and Lucide.
- **Backend:** Python 3.11+, FastAPI, Pydantic, SQLAlchemy and Alembic.
- **Database:** Neon PostgreSQL.
- **Authentication:** Neon Auth with EdDSA JWT verification and JWKS.
- **Testing:** pytest, Ruff, Node test runner and TypeScript/Vite production build.

## Repository structure

```text
NEXUS-IQ/
├── apps/
│   ├── api/                 # FastAPI service, migrations and tests
│   └── web/                 # React + TypeScript application
├── docs/
│   ├── architecture/        # Architecture and security notes
│   └── buildathon/          # Project planning material
├── .env.example             # Backend environment template
└── README.md
```

## Local development

Requirements: Python 3.11+, Node.js 20+, and a Neon PostgreSQL database with Neon Auth configured.

### 1. Configure environment variables

From the repository root:

```powershell
Copy-Item .env.example apps/api/.env
Copy-Item apps/web/.env.example apps/web/.env.local
```

Fill in the local database URLs and Neon Auth settings in `apps/api/.env`. Configure the frontend Neon Auth URL in `apps/web/.env.local`. Keep real credentials out of Git.

The backend environment file supports:

- `DATABASE_URL` — restricted runtime database connection.
- `MIGRATION_DATABASE_URL` — migration-only connection; never expose it to the browser.
- `AUTH_JWKS_URL` — Neon Auth JWKS endpoint.
- `AUTH_ISSUER` and `AUTH_AUDIENCE` — set to verified token claims before production.
- `FRONTEND_ORIGINS` — allowed frontend origins for CORS.\n- `RESEND_API_KEY` — server-only Resend API key for transactional invitations.\n- `EMAIL_FROM` — sender address on a domain verified in Resend.\n- `EMAIL_REPLY_TO` — optional reply-to address.\n- `FRONTEND_URL` — public frontend URL used in invitation links.

The frontend environment file supports `VITE_API_BASE_URL` and `VITE_NEON_AUTH_URL`.

### 2. Start the backend

```powershell
cd apps/api
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
uvicorn nexus_iq.main:app --reload --port 8000
```

- API health: http://localhost:8000/api/v1/health
- Database health: http://localhost:8000/api/v1/health/database
- API documentation: http://localhost:8000/docs (development only)

### 3. Start the frontend

In a second terminal:

```powershell
cd apps/web
npm install
npm run dev
```

Vite normally serves the frontend at http://localhost:5173. If that port is occupied, it selects the next available port.

## Verification

Backend:

```powershell
cd apps/api
python -m pytest tests -q
ruff check nexus_iq tests migrations
```

Frontend:

```powershell
cd apps/web
npm test
npm run build
```

## Security notes

- Credentials belong in ignored local environment files, not in source control.
- The API verifies access-token signatures with the configured Neon Auth JWKS.
- In production, configure and verify the exact token issuer and audience.
- Workspace access is derived from verified membership, not from a browser-supplied organization ID alone.
- Tenant-owned tables use PostgreSQL row-level security and transaction-local tenant context.
- Runtime and migration database roles are separate.
- Do not execute model-generated SQL or arbitrary generated code.
- The simulated billing module is not a payment processor.
- Complete security review, integration testing, backup/restore drills, observability, rate limiting and operational checks before production use.

## Current production-readiness gaps

- Real payment provider, signed webhook processing and subscription lifecycle.
- Configure a verified Resend sender domain and production secrets to enable automatic invitation email delivery.
- Social network publishing integrations.
- Optional external generative AI integration.
- Full browser, mobile and accessibility QA.
- Expanded authorization and tenant-isolation tests, including failure paths.
- Monitoring, rate limits, retention/privacy policies and backup/restore verification.
- Dependency and security scans and a formal production security review.

Do not treat the current demo billing, analytics insights or workflow automation as a substitute for production integrations and operational controls.

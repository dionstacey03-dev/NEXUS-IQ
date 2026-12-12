# NEXUS IQ architecture overview

## System boundaries

- Web: React and TypeScript client. Authorization decisions remain server-side.
- API: FastAPI REST API with versioned routes.
- Identity: Neon Auth, accessed through the maintained `@neon/auth` React SDK.
- Data: Neon PostgreSQL, accessed through SQLAlchemy and Alembic.
- AI: deterministic, data-grounded Copilot and Growth Insights. External generative AI is not currently required for these features.

## Authentication flow

1. The React client initializes Neon Auth using the configured auth URL.
2. A user signs in and obtains a session access token.
3. Requests to FastAPI send the token in the `Authorization: Bearer` header.
4. FastAPI validates the EdDSA signature against the configured Neon Auth JWKS, validates expiry and requires a UUID subject.
5. The verified subject becomes `app.current_user_id` for the database transaction.
6. Workspace access is granted only after the API verifies membership in `organization_members`.

## Tenant data model

- `organizations`: tenant workspace and creator.
- `organization_members`: authenticated user membership and workspace role.
- `leads`: CRM lead records.
- `marketing_campaigns`: campaign lifecycle and budget.
- `daily_metrics`: revenue, spend, traffic and conversion facts.
- `campaign_daily_metrics`: campaign performance facts.
- `content_items`: content planning records.
- `audit_logs`: organization-scoped audit events.
- `automation_workflows` and `automation_runs`: workflow definitions and execution history.
- `demo_subscriptions`: persistent, explicitly simulated plan selection and status.

## Tenant isolation

Tenant-owned tables enable PostgreSQL row-level security. Policies use transaction-local settings:

- `app.current_user_id` — set only from a verified access token.
- `app.current_org_id` — set only after checking the user's workspace membership.

The restricted runtime role is not the table owner and does not bypass RLS. Tenant-owned queries should also scope by `organization_id` as defense in depth. The database helper uses bound parameters and transaction-local `set_config` calls.

## Workspace roles

- `owner`: full workspace control, including admin role assignment.
- `admin`: workspace administration, without authority to assign or change another admin.
- `member`: CRM, campaign and content work.
- `analyst`: read-only analytics access.

The API enforces role permissions on supported write endpoints. Workspace membership limits are tied to the effective subscription plan and enforced by the API before adding a member.

## Subscription entitlements

The current billing experience is a safe demo. Plan selection is persisted per workspace, but no payment details are collected and no real charge is made. Starter, Growth and Scale plans define quotas for leads, campaigns, automations and members. Cancelled demo subscriptions use Starter entitlements. Growth Insights is available on Growth and Scale.

## Delivery status

- Core web and API foundation: implemented.
- Neon Auth integration and tenant-scoped PostgreSQL/RLS: implemented; production JWT issuer/audience must be verified.
- CRM, content planning and analytics: implemented.
- Deterministic Copilot and Growth Insights: implemented.
- Workflow automation: implemented for documented triggers and actions.
- Demo subscriptions, quotas and workspace team administration: implemented; invitation delivery is not implemented.
- Real payment processing, social publishing and production operations: not implemented.

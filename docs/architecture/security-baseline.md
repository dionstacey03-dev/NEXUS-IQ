# Security baseline

- Keep credentials in environment variables; commit only placeholders.
- The API runtime uses a restricted Neon role; privileged migration credentials are used only by Alembic.
- Verify JWT signatures against the configured Neon Auth JWKS, validate expiry, and require a UUID subject before trusting identity claims. Configure issuer/audience validation when the exact token claims are confirmed.
- Derive organization scope from verified membership on every request.
- Set app.current_user_id and app.current_org_id transaction-locally on every database transaction.
- Never trust an organization_id supplied by the browser as proof of authorization.
- Keep tenant-owned queries scoped by organization_id even with PostgreSQL RLS enabled.
- Validate request bodies and apply pagination limits.
- Never execute model-generated SQL or arbitrary generated code.
- Log request IDs and security-relevant events without logging secrets or tokens.
- Rate-limit authentication, AI and mutation endpoints.
- Treat AI outputs as suggestions; preserve source data and uncertainty.
- Do not enable production deployment until security and integration checks pass.

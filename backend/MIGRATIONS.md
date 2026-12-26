# Local synthetic upgrades

Use only a disposable PostgreSQL 17 database with fabricated data and a
dedicated public schema. The fixture administrator must install vector and
uuid-ossp in public beforehand. Provision a restricted migrator with USAGE and
CREATE on public and ownership of the application tables. Keep database
administration, extension installation and role management outside the runner.

Remove public schema CREATE from PUBLIC and the runtime role. Give the runtime
role schema USAGE and only the required application table DML grants after
migration. Exclude centaur_schema_migrations from grants, including default
privileges. Check that the runtime role cannot inherit ownership or change
tables, schema or receipts. Keep the migrator connection out of the app process.
The mode flag cannot verify ownership or isolation.

From backend with the locked dependencies installed, supply
CENTAUR_DEPLOYMENT_MODE=synthetic and CENTAUR_MIGRATION_DATABASE_URL to the
one-shot process only. Use a postgresql+asyncpg URL with explicit user, loopback
host (localhost, 127.0.0.1 or ::1), optional port (default 5432), database and
no query parameters. This local fixture connection uses no TLS. No application
settings or .env file are required.

Run `python -m api.migrate --through 001` for the initial schema or
`python -m api.migrate` through 004. Targets 002 and 003 are also available.
Keep only the four original SQL files in migrations. Quiesce application
writes and other schema changes during upgrades. The runner serializes other
runner invocations and checks table and column milestones. It does not certify
every constraint, index, grant or application invariant. An existing unledgered
schema needs separate baseline review. Never fabricate receipts to adopt it.

## Recovery rehearsal

Before upgrading, capture a consistent snapshot of the isolated synthetic
database with writes stopped. Record the receipt prefix, row counts and sample
relationships, including comment IDs, authors, timestamps and thread totals.
Keep the snapshot separate and unchanged. A failed apply transaction rolls
back all new versions together. Check receipts after any connection loss
because the commit outcome may be unknown. Repeating a committed target is
safe. Lower targets are refused.

To reverse a committed upgrade, restore the pre-upgrade snapshot into a
separate empty isolated staging database with matching extensions and role
mapping. Verify table layout, ownership, grants, receipt hashes and the
recorded row and relationship checks against the snapshot. For a ledgered
snapshot rerun its recorded target and verify unchanged receipts. Exercise
application reads and writes with the limited runtime role before using the
restored synthetic fixture. No automatic downgrade or live backup operation
is provided.

## Pending Linux image verification

The definitions target Linux amd64 with BuildKit. The backend uses a
CPython 3.12 wheel hash lock for that target only. Keep requirements.txt
for development. When adding sources, review the corresponding context
allowlist, including any new Astro routes.

No image build or startup has been verified here. On a verified isolated
builder with approved dependency access, run from the repository root:

```sh
docker buildx build --platform linux/amd64 --load -t centaur-web:synthetic .
docker buildx build --platform linux/amd64 --load -t centaur-api:synthetic backend
```

Runtime verification remains pending. Check the loaded image architectures
and commands. Start both with synthetic runtime settings in an isolated
shared network namespace so the frontend reaches the API over loopback.
Use a migrated disposable database and the restricted application role,
disable OAuth and embeddings, and keep migrator settings out of both
services. Verify frontend responses on 8080 and API responses on 8000
without provider access or public port exposure.

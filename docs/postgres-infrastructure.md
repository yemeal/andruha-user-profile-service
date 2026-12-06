# PostgreSQL infrastructure

The domain aggregates and value objects are the source of truth. This schema follows the current code: settings own locale (`ru`/`en`), bio is at most 255 characters without newlines, and avatar references are nullable strings. Older handbook examples do not override these contracts.

## Available components

- [Models](../src/app/infrastructure/database/models/) define `profiles` and `user_settings`. [Alembic](../alembic/env.py) also imports the durable idempotency model.
- [Repositories](../src/app/infrastructure/database/repositories/) read detached aggregates and perform atomic inserts and conditional version updates.
- [Readers](../src/app/infrastructure/database/readers/) handle queries through separate read ports.
- [Database providers](../src/app/infrastructure/di/database.py) own the process engine, scoped sessions and disposal. [Command wiring](../src/app/infrastructure/di/commands.py) shares a single session between repositories and durable execution.

The command bus owns the transaction for dispatched commands. For direct adapter use, enter `SqlAlchemyUnitOfWork` first. Readers issue read queries and return detached values.

Profiles and settings deliberately have independent primary keys without a cross-table foreign key: the existing application contract supports repairing either missing half. Provisioning joins both operations in one transaction.

Update writes the version already advanced by the aggregate. It does not increment it again. The expected_version predicate selects the SQL winner; the returned value is hydrated from RETURNING. No-op handlers avoid writing. A stale command under a new idempotency key still raises its original version conflict; a duplicate losing OCC may replay only the committed record for its exact idempotency identity.

## Query indexes

The models and baseline explicitly name the existing PostgreSQL constraint indexes:

| Index | Query paths |
|---|---|
| profiles_pkey (user_id), unique B-tree | Profile lookup, existence, batch lookup, insert-if-absent, updates and deletion |
| profiles_username_key (username), unique B-tree | Exact normalized username lookup and uniqueness |
| user_settings_pkey (user_id), unique B-tree | Settings lookup, insert-if-absent, updates and deletion |

PRIMARY KEY and UNIQUE create these indexes; additional indexes on the same columns would duplicate them. An OCC update first locates at most one row by user_id, then checks version. There are currently no database filters or ordering by status, timestamps, locale, theme or privacy that require additional indexes. Null usernames remain allowed; normalized non-null usernames remain unique.

## Configuration

`PostgresSettings` reads environment variables and the service's `.env` file. Connection URLs are masked in settings representations.

| Variable | Default |
|---|---|
| PROFILE_DATABASE_URL or DATABASE_URL | Explicit `postgresql+asyncpg` URL with a database name. Alternatively, supply the host, user, password and database as `POSTGRES_*` variables from [the example](../.env.example). |
| PROFILE_DATABASE_POOL_SIZE | 5 |
| PROFILE_DATABASE_MAX_OVERFLOW | 5 |
| PROFILE_DATABASE_POOL_TIMEOUT | 5 seconds |
| PROFILE_DATABASE_COMMAND_TIMEOUT | 10 seconds |

Choose database roles and secrets for the target environment. Test credentials below are only for disposable local containers.

## Migrations

From the service directory:

```powershell
$env:PROFILE_DATABASE_URL = 'postgresql+asyncpg://profile_test:profile_test@127.0.0.1:55432/profile_test'
uv run alembic upgrade head
uv run alembic check
```

The baseline creates profiles, user_settings and idempotency_records. It contains fixed operations rather than importing live model definitions. Run migrations once per deployment, before starting replicas. Downgrade is destructive and is tested only on isolated schemas.

The runtime image includes Alembic and the revisions. The root Compose service runs the migrations before starting the API.

The old standalone idempotency SQL file remains a regression fixture for previously implemented completion-marker behavior. It is not an extra installation step for the baseline.

## Composition

[The internal provisioning handler](../src/app/entrypoints/http/routers/internal.py) dispatches `CreateDefaultProfileCommand` in `COMPLETION_ONLY` mode. It uses the user ID as the key in the `identity:profile-provisioning` scope. The `HOT_DURABLE` policy commits profile, settings and the completion marker in one PostgreSQL transaction. A different payload under the same key fails fingerprint validation.

The default retention is 24 hours. Valid duplicates can replay from PostgreSQL when Valkey is unavailable. After expiration, the handler may run again. Insert-if-absent preserves existing profile and settings edits. Keep `registered_at` stable when retrying provisioning.

Revision 0001 was revised before deployment; its previous form was tested only in disposable databases. It contains no processed_events table and requires no separate Inbox migration.

The [HTTP API](../src/app/entrypoints/http/README.md) serves profile, settings and internal provisioning routes. `/health/ready` requires a configured JWT verifier and bounded reads from `profiles`, `user_settings` and `idempotency_records`.

## Real integration tests

Create disposable infrastructure using unused localhost ports:

```powershell
docker run --detach --rm --name profile-test-postgres -e POSTGRES_USER=profile_test -e POSTGRES_PASSWORD=profile_test -e POSTGRES_DB=profile_test -p 127.0.0.1:55432:5432 postgres:17.10-bookworm
docker run --detach --rm --name profile-test-valkey -p 127.0.0.1:56379:6379 valkey/valkey:8.1.9-alpine3.24

$env:TEST_PROFILE_POSTGRES_DSN = 'postgresql+asyncpg://profile_test:profile_test@127.0.0.1:55432/profile_test'
$env:TEST_IDEMPOTENCY_POSTGRES_DSN = $env:TEST_PROFILE_POSTGRES_DSN
$env:TEST_IDEMPOTENCY_REDIS_URL = 'redis://127.0.0.1:56379/0'
$env:REQUIRE_INFRASTRUCTURE_TESTS = '1'
uv run pytest tests/integration -q

docker stop profile-test-postgres profile-test-valkey
```

Wait for PostgreSQL readiness before running tests. Each PostgreSQL test creates, migrates and drops only its own randomly named schema; Redis tests use a unique namespace. Do not point these variables at production.

Coverage includes concurrent provisioning, missing-half repair, SQL OCC, username races, read-only scopes, schema roundtrip, invalid privacy constraints, atomic completion markers and pair creation, registration rollback/retry, consumer scope isolation and retention expiry, all command registrations, no-op, rollback of business effects when replay persistence fails and PostgreSQL replay without Redis.

CI provisions PostgreSQL and Valkey and runs unit and integration suites. Missing URLs fail when `REQUIRE_INFRASTRUCTURE_TESTS` is set.

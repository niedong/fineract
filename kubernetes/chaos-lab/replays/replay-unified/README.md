# Unified historical regression replay lab

The lab uses one Fineract image, one deployment, and one shared observability
stack for sixteen bounded historical regression entry points. A runtime mode
selects the active scenario before each replay.

FINERACT-2390 and FINERACT-1981 both modify progressive-loan calculations and
must not be active together. `FINERACT_REPLAY_SCENARIO=2390` enables the 2390
regression while retaining the 1981 memoization fix;
`FINERACT_REPLAY_SCENARIO=1981` enables the 1981 recomputation regression while
retaining the 2390 EMI correction. Other values keep both protective fixes
enabled.

The deterministic execution flow is:

```text
scenario -> select runtime mode -> restart/readiness check
         -> execute with fresh correlation ID
         -> collect evidence -> cleanup/reset
```

The catalog contains sixteen bounded historical regression entry points:

| Scenario | Trigger | Expected evidence |
| --- | --- | --- |
| FINERACT-2390 | `@TestRailId:C3960` | sustained CPU and a long-running or timed-out loan transaction request |
| FINERACT-2665 | `@TestRailId:C4698` | HTTP 500 and the historical loan-override `NullPointerException` |
| FINERACT-2668 | `@FINERACT-2668` | JVM heap/container working-set growth and increased GC during full repayment-template downloads |
| FINERACT-2111 | self-contained loan/repayment API fixture | per-transaction SQL amplification and increased loan-retrieval latency |
| FINERACT-2081 | Calendar API plus bounded fixture | sequential scan without the historical composite index, followed by the fixed index plan and latency |
| FINERACT-1678 | overdue-loan COB lookup | tenant-wide query/SQL amplification |
| FINERACT-1724 | asynchronous event delivery | JMS session churn, heap growth, and GC pressure |
| FINERACT-1981 | progressive-loan EMI calculation | repeated schedule recomputation and request latency |
| FINERACT-2234 | delinquency transaction lookup | transaction materialization and SQL/heap amplification |
| FINERACT-1926 | trial-balance report | expensive historical query plan and database latency |
| FINERACT-1495 | savings interest posting | per-account entity persistence amplification |
| FINERACT-1909 | concurrent opposite-order savings batches | PostgreSQL deadlocks and command failures |
| FINERACT-2559 | classification mapping lookup | redundant SQL query per request |
| FINERACT-2348 | amortization allocation lookup | sequential scan without the historical indexes |
| FINERACT-2181 | PGJDBC metadata lookup | metadata-query latency with the regressed driver |
| FINERACT-2455 | external-event publication | PostgreSQL generic-plan bloat and latency |

The new workloads use real Fineract APIs. FINERACT-2668 populates real clients
and active loans before requesting tenant-wide workbook lookups; FINERACT-2111
creates its own client, product, active loan, and 60-entry repayment history
before retrieving its transactions. This avoids unrelated full-suite global
initialization on the constrained VPS. FINERACT-1678 and FINERACT-2234 also
create bounded authentic loan fixtures instead of relying on IDs from a
previous scenario.
There are no artificial CPU loops, arbitrary allocations, SQL loops, sleeps, or
explicitly thrown failures.

## Build and deploy

```powershell
git switch replay-unified
.\gradlew.bat "-Djib.to.image=apache/fineract:replay-unified-v5-selector" `
    :fineract-provider:jibDockerBuild -x test

kubectl apply -f kubernetes/chaos-lab/replays/replay-unified/namespace.yaml
kubectl create secret generic fineract-db-credentials `
    -n fineract-replay-unified `
    --from-literal=postgres-password=postgres `
    --from-literal=fineract-password=fineract `
    --dry-run=client -o yaml | kubectl apply -f -
kubectl kustomize --load-restrictor LoadRestrictionsNone `
    kubernetes/chaos-lab/replays/replay-unified | kubectl apply -f -
kubectl rollout status statefulset/postgresql -n fineract-replay-unified --timeout=10m
kubectl rollout status deployment/fineract -n fineract-replay-unified --timeout=15m
```

For Docker Compose, set `REPLAY_SCENARIO_ID` and recreate only the Fineract
service before running a scenario. The image never changes:

```bash
export FINERACT_IMAGE=apache/fineract:replay-unified-v5-selector
export REPLAY_SCENARIO_ID=2390
docker compose up -d --no-deps --force-recreate fineract
docker compose ps fineract
```

On the controlled 1-core VPS the Cucumber global initializer is deliberately
serial. Scenario workloads keep their own bounded concurrency; FINERACT-2111
uses 60 repayments and FINERACT-2668 uses 300 clients, 30 active loans, and
four concurrent workbook downloads. These are the smallest validated VPS
fixtures that preserve their historical amplification paths without turning
test setup into unrelated resource pressure.

After a replay, set `REPLAY_SCENARIO_ID=none` and recreate Fineract to return
the lab to its protected idle state. Long VPS commands should run in a named
`screen` session.

## Local access and telemetry

Keep these in separate terminals:

```powershell
.\telemetry_port_forwards.ps1 -ReplayNamespace fineract-replay-unified
$env:TELEMETRY_SCOPE = "fineract-replay-unified"
$env:TELEMETRY_SERVICE = "fineract-replay-unified"
$env:TELEMETRY_APP_JOB = "fineract-replay-unified-server"
$env:TELEMETRY_DB_JOB = "postgresql-replay-unified"
$env:TELEMETRY_DATABASE_HOST = "127.0.0.1"
$env:TELEMETRY_DATABASE_PORT = "65432"
.\.venv-python313\Scripts\python.exe .\telemetry_api_server.py serve
```

## Run one or all scenarios

```powershell
.\telemetry_replay_runner.ps1 -Scenario 2390
.\telemetry_replay_runner.ps1 -Scenario 2665
.\telemetry_replay_runner.ps1 -Scenario 2668
.\telemetry_replay_runner.ps1 -Scenario 2111
.\telemetry_replay_runner.ps1 -Scenario 2081
.\telemetry_replay_runner.ps1 -Scenario 1678
.\telemetry_replay_runner.ps1 -Scenario 1724
.\telemetry_replay_runner.ps1 -Scenario 1981
.\telemetry_replay_runner.ps1 -Scenario 2234
.\telemetry_replay_runner.ps1 -Scenario 1926
.\telemetry_replay_runner.ps1 -Scenario 1495
.\telemetry_replay_runner.ps1 -Scenario 1909
.\telemetry_replay_runner.ps1 -Scenario 2559
.\telemetry_replay_runner.ps1 -Scenario 2348
.\telemetry_replay_runner.ps1 -Scenario 2181
.\telemetry_replay_runner.ps1 -Scenario 2455
.\telemetry_replay_runner.ps1 -Scenario all
```

The replay runner sets both bounded execution limits to one hour by default:

- E2E HTTP client read timeout: `CLIENT_READ_TIMEOUT=3600` seconds.
- Per-scenario runner process timeout: `TimeoutSeconds=3600` seconds.

Both values can be lowered for a deliberately shorter bounded run with
`-ClientReadTimeoutSeconds` and `-TimeoutSeconds`. The runner prints the
effective values before executing any scenario.

`all` runs the scenarios in the fixed order 2390, 2665, 2668, 2111, 1678,
1724, 1981, 2234, 1926, 1495, 1909, 2559, 2348, 2181, 2455, and 2081. Every
scenario receives its own `replay-<issue>-<uuid>` correlation ID. The runner
stores the parent ID and the exact telemetry IDs actually placed on spans. For
runners with phase suffixes these are recorded as
`regression_correlation_id`/`fixed_correlation_id`; evidence collection queries
those exact values rather than the unsuffixed parent. The runner writes
start/end timestamps, IDs, and exit codes to
`replay-session-results.json` and prints exact Tempo matches when the telemetry
API is available.

FINERACT-2081 runs last because its bounded calendar-instance
fixture is intentionally large. It first drops the historical index and
captures the regression plan and requests, then recreates the exact upstream
index and leaves the database in the fixed/indexed state. This prevents the
fixture from affecting the preceding fifteen scenarios.

Each scenario has its own bounded fixture/concurrency settings. FINERACT-2390
may exit with code 124 when its known hanging path exceeds the
bound. FINERACT-2665 is expected to make its regression assertion pass after the
server returns the historical failure. FINERACT-2668 and FINERACT-2111 are
resource/performance regressions and normally complete successfully; their
correlated metrics and traces are the evidence.

## Retrieve correlated evidence

```powershell
python telemetry_api_client.py replay replay-ISSUE-UUID `
    --scope fineract-replay-unified `
    --service fineract-replay-unified `
    --since 1h --rows all
python telemetry_api_client.py memory --since 1h --rows all
python telemetry_api_client.py jvm --since 1h --rows all
python telemetry_api_client.py database --since 1h --rows all
python telemetry_api_client.py cpu --since 1h --rows all
python telemetry_api_client.py table-detail m_calendar_instance --schema public --rows all
```

Useful direct queries:

```text
Prometheus
up{job="fineract-replay-unified-server"}
sum(container_memory_working_set_bytes{namespace="fineract-replay-unified",container="fineract"})
sum(jvm_memory_used_bytes{job="fineract-replay-unified-server",area="heap"})
sum(rate(jvm_gc_pause_seconds_sum{job="fineract-replay-unified-server"}[1m]))
sum(rate(pg_stat_database_xact_commit{job="postgresql-replay-unified",datname="fineract_default"}[1m]))

Loki
{namespace="fineract-replay-unified",container="fineract"} | json | correlation_id="replay-ISSUE-UUID"

Tempo
{ span.replay.correlation_id = "replay-ISSUE-UUID" }
```

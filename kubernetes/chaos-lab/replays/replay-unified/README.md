# Unified historical regression replay lab

This lab deploys one Fineract image containing five isolated, deterministic
historical regression entry points:

| Scenario | Trigger | Expected evidence |
| --- | --- | --- |
| FINERACT-2390 | `@TestRailId:C3960` | sustained CPU and a long-running or timed-out loan transaction request |
| FINERACT-2665 | `@TestRailId:C4698` | HTTP 500 and the historical loan-override `NullPointerException` |
| FINERACT-2668 | `@FINERACT-2668` | JVM heap/container working-set growth and increased GC during full repayment-template downloads |
| FINERACT-2111 | `@FINERACT-2111` | per-transaction SQL amplification and increased loan-retrieval latency |
| FINERACT-2081 | Calendar API plus bounded fixture | sequential scan without the historical composite index, followed by the fixed index plan and latency |

The new workloads use real Fineract APIs. FINERACT-2668 populates real clients
and active loans before requesting tenant-wide workbook lookups; FINERACT-2111
populates a real loan repayment history before retrieving its transactions.
There are no artificial CPU loops, arbitrary allocations, SQL loops, sleeps, or
explicitly thrown failures.

## Build and deploy

```powershell
git switch replay-unified
.\gradlew.bat "-Djib.to.image=apache/fineract:replay-unified-v2-2081" `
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

The image tag is intentionally explicit and the Kustomize overlay always
references that tag. Rebuild it after source changes; do not substitute an older
standalone replay image.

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
.\telemetry_replay_runner.ps1 -Scenario all
```

`all` runs the scenarios in the fixed order 2390, 2665, 2668, 2111, 2081. Every
scenario receives its own `replay-<issue>-<uuid>` correlation ID. The runner
writes start/end timestamps, IDs, and exit codes to
`replay-session-results.json` and prints exact Tempo matches when the telemetry
API is available.

FINERACT-2081 runs last because its bounded five-million-row calendar-instance
fixture is intentionally large. It first drops the historical index and
captures the regression plan and requests, then recreates the exact upstream
index and leaves the database in the fixed/indexed state. This prevents the
fixture from affecting the preceding four scenarios.

FINERACT-2390 may exit with code 124 when its known hanging path exceeds the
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

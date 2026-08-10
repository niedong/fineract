# FINERACT-2390 historical replay

This isolated environment runs current `develop` with only the production
change from the [FINERACT-2390 fix](https://github.com/apache/fineract/pull/5108)
removed. All upstream FINERACT-2390 regression scenarios remain present.

- Namespace: `fineract-replay-2390`
- Branch: `replay-2390`
- Replay application revision: `2ccb060ba5f38fdef8abbe354cb3d95da9c6aa75`
- Upstream test/base revision: `1596d09e54c313177607e24ce89cd5ca7ae8514d`
- Upstream fix revision: `b32837e9b40007293cfeca1c246f6e0c6331b1e4`
- Image: `apache/fineract:replay-2390-2ccb060ba`
- Primary regression scenario: `@TestRailId:C3960`
- Additional regression scenarios: `@TestRailId:C4128`, `@TestRailId:C4129`
- Expected symptom: a loan transaction request hangs or consumes sustained CPU
  while recursively recalculating the last unpaid progressive-loan installment.

The namespace owns its PostgreSQL StatefulSet and persistent volume, and has a
dedicated Tempo instance exposed in Grafana as `Tempo FINERACT-2390 Replay`.
It does not share application data or traces with the other Fineract labs.

## Build the replay image

Build from the first replay commit so the image contains the intentionally
buggy application and the upstream regression coverage without depending on
the later infrastructure commit:

```powershell
Set-Location D:\dev\opensrc\fineract
git switch --detach 2ccb060ba5f38fdef8abbe354cb3d95da9c6aa75

.\gradlew.bat `
    "-Djib.to.image=apache/fineract:replay-2390-2ccb060ba" `
    :fineract-provider:jibDockerBuild `
    -x test

git switch replay-2390
```

## Deploy

Create the namespace and its local-lab credentials:

```powershell
kubectl apply -f kubernetes/chaos-lab/replays/fineract-2390/namespace.yaml

kubectl create secret generic fineract-db-credentials `
    -n fineract-replay-2390 `
    --from-literal=postgres-password=postgres `
    --from-literal=fineract-password=fineract `
    --dry-run=client -o yaml |
  kubectl apply -f -
```

Deploy or update the replay workloads:

```powershell
kubectl kustomize `
    --load-restrictor LoadRestrictionsNone `
    kubernetes/chaos-lab/replays/fineract-2390 |
  kubectl apply -f -

kubectl rollout status statefulset/postgresql `
    -n fineract-replay-2390 --timeout=10m
kubectl rollout status deployment/fineract `
    -n fineract-replay-2390 --timeout=15m
```

## Run the replay

In one PowerShell terminal, keep all required port-forwards active:

```powershell
.\telemetry_port_forwards.ps1
```

In a second terminal, start the telemetry API:

```powershell
.\.venv-python313\Scripts\python.exe .\telemetry_api_server.py
```

In a third terminal, run the bounded replay. The default five-minute timeout
prevents the known infinite calculation from blocking the runner forever:

```powershell
.\telemetry_replay_runner.ps1
```

To choose another regression scenario or timeout:

```powershell
.\telemetry_replay_runner.ps1 `
    -Tags "@TestRailId:C4128" `
    -TimeoutSeconds 420
```

Exit code `124` means the runner reached its timeout, which is expected evidence
for this replay. A server-side error or a failed scenario can produce a different
non-zero exit code. Do not run another E2E runner against this namespace during
a controlled trial.

## Inspect evidence

Query the replay evidence through the telemetry client:

```powershell
python telemetry_api_client.py replay-2390 --since 30m --rows all
python telemetry_api_client.py cpu --since 30m --rows all
python telemetry_api_client.py traces `
    --since 30m `
    --service fineract-replay-2390 `
    --rows all
```

Useful Grafana Explore queries are:

```text
Prometheus
up{job="fineract-replay-2390-server"}
100 * sum(rate(container_cpu_usage_seconds_total{namespace="fineract-replay-2390",container="fineract"}[1m]))
  / sum(container_spec_cpu_quota{namespace="fineract-replay-2390",container="fineract"}
        / container_spec_cpu_period{namespace="fineract-replay-2390",container="fineract"})

Loki
{namespace="fineract-replay-2390", container="fineract"}
{namespace="fineract-replay-2390", container="fineract"} |= "StackOverflowError"

Tempo FINERACT-2390 Replay
{ resource.service.name = "fineract-replay-2390" }
```

Direct Kubernetes evidence:

```powershell
kubectl logs -n fineract-replay-2390 deployment/fineract --since=10m
kubectl get events -n fineract-replay-2390 --sort-by=.lastTimestamp
kubectl get pods -n fineract-replay-2390 -o wide
```

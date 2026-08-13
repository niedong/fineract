# Fineract Kubernetes chaos lab

This local-only lab deploys:

- Fineract and PostgreSQL in the `fineract` namespace.
- Prometheus, PostgreSQL Exporter, cAdvisor scraping, OpenTelemetry Collector,
  Tempo, Loki, Promtail, and Grafana in the `observability` namespace.
- The pinned OpenTelemetry Java agent, downloaded by an init container into an
  ephemeral volume before the official Apache Fineract image starts.

The `observability` namespace must not be annotated for Chaos Mesh injection.
Only annotate `fineract` after both namespaces are healthy:

```powershell
kubectl annotate namespace fineract chaos-mesh.org/inject=enabled
```

## Deploy

Create the namespaces and a random database credential:

```powershell
kubectl apply -f kubernetes/chaos-lab/namespaces.yaml
$postgresPassword = ([guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N'))
$fineractPassword = ([guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N'))
kubectl create secret generic fineract-db-credentials -n fineract `
  --from-literal=postgres-password=$postgresPassword `
  --from-literal=fineract-password=$fineractPassword
```

Deploy telemetry and PostgreSQL first, then Fineract:

```powershell
kubectl create configmap grafana-dashboard-fineract -n observability `
  --from-file=fineract-chaos-lab.json=kubernetes/chaos-lab/grafana/fineract-chaos-lab.json `
  --from-file=fineract-e2e-lab.json=kubernetes/chaos-lab/grafana/fineract-e2e-lab.json `
  --from-file=fineract-replay-unified-lab.json=kubernetes/chaos-lab/grafana/fineract-replay-unified-lab.json
kubectl apply -f kubernetes/chaos-lab/telemetry.yaml
kubectl apply -f kubernetes/chaos-lab/postgresql.yaml
kubectl rollout status statefulset/postgresql -n fineract --timeout=10m
kubectl apply -f kubernetes/chaos-lab/fineract.yaml
kubectl rollout status deployment/fineract -n fineract --timeout=15m
```

The Fineract init container downloads OpenTelemetry Java Agent 2.30.0 from its
official GitHub release into an `emptyDir`. No Java agent binary or database
password is stored in these manifests.

## Access

Access services with separate terminals:

```powershell
kubectl port-forward -n fineract service/fineract 8444:8443
kubectl port-forward -n observability service/grafana 3001:3000
kubectl port-forward -n observability service/prometheus 9091:9090
kubectl port-forward -n observability service/tempo 3201:3200
```

Generate a trace:

```powershell
curl.exe -k -u mifos:password -H "Fineract-Platform-TenantId: default" "https://localhost:8444/fineract-provider/api/v1/offices"
```

The sample CPU experiment is deliberately bounded to 30 seconds:

```powershell
kubectl apply -f kubernetes/chaos-lab/experiments/fineract-cpu-stress.yaml
kubectl get stresschaos -n fineract -w
```

Remove the completed experiment:

```powershell
kubectl delete -f kubernetes/chaos-lab/experiments/fineract-cpu-stress.yaml
```

## Workflow

The sample workflow runs four conservative faults for five minutes in parallel
against the Fineract container: client-creation latency, explicit JVM garbage
collection, one core of JVM pressure, and modest container CPU and memory
pressure.

Validate the manifest without starting it:

```powershell
kubectl apply --dry-run=server `
  -f kubernetes/chaos-lab/workflows/fineract-parallel-jvm-stress.yaml
```

Creating a Workflow starts it immediately:

```powershell
kubectl apply -f kubernetes/chaos-lab/workflows/fineract-parallel-jvm-stress.yaml
kubectl get workflows,workflownodes -n fineract -w
```

A completed Workflow is not restarted by applying the same object again. Delete
the completed instance and recreate it for another run:

```powershell
kubectl delete workflow fineract-parallel-jvm-stress -n fineract
kubectl apply -f kubernetes/chaos-lab/workflows/fineract-parallel-jvm-stress.yaml
```

Stop and remove the Workflow:

```powershell
kubectl delete -f kubernetes/chaos-lab/workflows/fineract-parallel-jvm-stress.yaml
```

Deleting the two lab namespaces removes the Kubernetes lab and its PostgreSQL
volume. It does not remove the separately installed Chaos Mesh release:

```powershell
kubectl delete namespace fineract observability
```

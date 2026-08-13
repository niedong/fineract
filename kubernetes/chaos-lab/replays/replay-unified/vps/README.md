# Unified replay lab on Docker Compose

This directory deploys the unified replay image and its observability services on a small Docker-only host.

Before starting, place `opentelemetry-javaagent.jar` in `./otel/` and load the locally built image:

```bash
docker load -i replay-unified-v1.tar
docker compose up -d
```

The Compose project binds application and observability ports to loopback. Use SSH forwarding for remote access. The replay runner may scale only its dataset on constrained hosts while preserving the affected Fineract paths:

```powershell
$env:REPLAY_2668_CLIENT_COUNT = "200"
$env:REPLAY_2668_ACTIVE_LOAN_COUNT = "20"
$env:REPLAY_2668_DOWNLOAD_COUNT = "8"
$env:REPLAY_2111_REPAYMENT_COUNT = "60"
```

If these variables are absent, the regression scenarios retain their full defaults (800 clients, 80 loans, 8 downloads, and 180 repayments).

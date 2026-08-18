#!/usr/bin/env python3
"""Run one bounded FINERACT-1724 JMS-session replay phase."""

import argparse
import base64
import json
import ssl
import time
import uuid
from datetime import datetime
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description="Exercise Fineract's real bounded JMS multi-producer path.")
    parser.add_argument("--base-url", default="https://127.0.0.1:10443")
    parser.add_argument("--batches", type=int, default=50)
    parser.add_argument("--events-per-batch", type=int, default=4)
    parser.add_argument("--payload-bytes", type=int, default=1024)
    parser.add_argument("--phase", choices=("regression", "fixed"), required=True)
    parser.add_argument("--correlation-id", default=f"replay-1724-{uuid.uuid4()}")
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    args = parser.parse_args()
    phase_id = f"{args.correlation_id}-{args.phase}"
    query = f"batches={args.batches}&eventsPerBatch={args.events_per_batch}&payloadBytes={args.payload_bytes}"
    request = Request(args.base_url.rstrip("/") + "/fineract-provider/api/v1/internal/replay/jms-session-leak?" + query, method="POST")
    request.add_header("Authorization", "Basic " + base64.b64encode(f"{args.username}:{args.password}".encode()).decode())
    request.add_header("Fineract-Platform-TenantId", "default")
    request.add_header("X-Correlation-ID", phase_id)
    started = datetime.now().astimezone()
    print(f"Replay started Correlation ID: {phase_id}")
    before = time.perf_counter()
    with urlopen(request, context=ssl._create_unverified_context(), timeout=180) as response:
        result = json.loads(response.read())
        status = response.status
    print(json.dumps({
        "scenario": "FINERACT-1724", "phase": args.phase, "correlation_id": phase_id,
        "start": started.isoformat(timespec="milliseconds"), "end": datetime.now().astimezone().isoformat(timespec="milliseconds"),
        "http_status": status, "duration_ms": round((time.perf_counter() - before) * 1000, 3), "response": result,
    }, indent=2))


if __name__ == "__main__":
    main()

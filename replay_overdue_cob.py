#!/usr/bin/env python3
"""Run one bounded FINERACT-1678 overdue-COB replay phase."""

import argparse
import base64
import json
import ssl
import time
import uuid
from datetime import datetime
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description="Run the authentic bounded FINERACT-1678 COB business step.")
    parser.add_argument("--base-url", default="https://127.0.0.1:10443")
    parser.add_argument("--loan-id", required=True, type=int)
    parser.add_argument("--iterations", type=int, choices=range(1, 501), default=100)
    parser.add_argument("--phase", choices=("regression", "fixed"), required=True)
    parser.add_argument("--correlation-id", default=f"replay-1678-{uuid.uuid4()}")
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    args = parser.parse_args()
    phase_id = f"{args.correlation_id}-{args.phase}"
    query = f"loanId={args.loan_id}&iterations={args.iterations}"
    url = args.base_url.rstrip("/") + "/fineract-provider/api/v1/internal/replay/overdue-cob?" + query
    request = Request(url)
    token = base64.b64encode(f"{args.username}:{args.password}".encode()).decode()
    request.add_header("Authorization", f"Basic {token}")
    request.add_header("Fineract-Platform-TenantId", "default")
    request.add_header("X-Correlation-ID", phase_id)
    started = datetime.now().astimezone()
    print(f"Replay started Correlation ID: {phase_id}")
    before = time.perf_counter()
    with urlopen(request, context=ssl._create_unverified_context(), timeout=180) as response:
        result = json.loads(response.read())
        status = response.status
    ended = datetime.now().astimezone()
    print(json.dumps({
        "scenario": "FINERACT-1678", "phase": args.phase, "correlation_id": phase_id,
        "start": started.isoformat(timespec="milliseconds"), "end": ended.isoformat(timespec="milliseconds"),
        "http_status": status, "duration_ms": round((time.perf_counter() - before) * 1000, 3), "response": result,
    }, indent=2))


if __name__ == "__main__":
    main()

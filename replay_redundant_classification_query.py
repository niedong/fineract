#!/usr/bin/env python3
"""Run the bounded FINERACT-2559 classification-mapping replay."""

import argparse
import base64
import json
import ssl
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen


def local_time():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="https://127.0.0.1:8443")
    parser.add_argument("--loan-product-id", type=int, default=1)
    parser.add_argument("--iterations", type=int, default=200)
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    parser.add_argument("--correlation-id")
    parser.add_argument("--output", default="replay-2559-result.json")
    args = parser.parse_args()
    if not 1 <= args.iterations <= 500:
        parser.error("--iterations must be between 1 and 500")

    correlation_id = args.correlation_id or "replay-2559-" + str(uuid.uuid4())
    query = "?loanProductId={}&iterations={}".format(args.loan_product_id, args.iterations)
    url = args.base_url.rstrip("/") + "/fineract-provider/api/v1/internal/replay/classification-mappings" + query
    token = base64.b64encode((args.username + ":" + args.password).encode("utf-8")).decode("ascii")
    request = Request(
        url,
        headers={
            "Authorization": "Basic " + token,
            "Fineract-Platform-TenantId": "default",
            "X-Correlation-ID": correlation_id,
        },
    )
    started = local_time()
    before = time.perf_counter()
    with urlopen(request, context=ssl._create_unverified_context(), timeout=300) as response:
        body = json.loads(response.read().decode("utf-8"))
        status = response.status
    duration_ms = (time.perf_counter() - before) * 1000
    ended = local_time()
    result = {
        "scenario": "FINERACT-2559",
        "correlation_id": correlation_id,
        "start": started,
        "end": ended,
        "duration_ms": round(duration_ms, 3),
        "http_status": status,
        "loan_product_id": args.loan_product_id,
        "iterations": args.iterations,
        "response": body,
    }
    Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Replay started Correlation ID: " + correlation_id)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

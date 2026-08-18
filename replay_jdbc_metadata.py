#!/usr/bin/env python3
"""Run one bounded FINERACT-2181 pgjdbc getCrossReference phase."""

import argparse
import base64
import json
import ssl
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def local_time():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="https://localhost:10443")
    parser.add_argument("--schema", default="public")
    parser.add_argument("--max-relations", type=int, default=300)
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    parser.add_argument("--phase", choices=("regression", "fixed"), required=True)
    parser.add_argument("--correlation-id")
    parser.add_argument("--output", default="replay-2181-result.json")
    args = parser.parse_args()
    if not 1 <= args.max_relations <= 500:
        parser.error("--max-relations must be between 1 and 500")

    base_id = args.correlation_id or "replay-2181-" + str(uuid.uuid4())
    correlation_id = base_id if base_id.endswith("-" + args.phase) else base_id + "-" + args.phase
    query = urlencode({"schema": args.schema, "maxRelations": args.max_relations})
    url = args.base_url.rstrip("/") + "/fineract-provider/api/v1/internal/replay/jdbc-cross-reference?" + query
    token = base64.b64encode((args.username + ":" + args.password).encode()).decode()
    request = Request(url, headers={"Authorization": "Basic " + token, "Fineract-Platform-TenantId": "default",
                                    "X-Correlation-ID": correlation_id})
    started = local_time()
    before = time.perf_counter()
    with urlopen(request, context=ssl._create_unverified_context(), timeout=300) as response:
        body = json.loads(response.read().decode())
        status = response.status
    result = {"scenario": "FINERACT-2181", "phase": args.phase, "correlation_id": correlation_id,
              "start": started, "end": local_time(), "duration_ms": round((time.perf_counter() - before) * 1000, 3),
              "http_status": status, "response": body}
    Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Replay started Correlation ID: " + correlation_id)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

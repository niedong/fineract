#!/usr/bin/env python3
"""Run one bounded FINERACT-1926 report phase through Fineract's real report API."""

import argparse
import base64
import json
import ssl
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from replay_trial_balance_sql import REPORT_NAME, apply_phase, cleanup_fixture, explain_phase, prepare_fixture, restore_baseline


def local_time():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="https://localhost:10443")
    parser.add_argument("--end-date", default="2022-07-01")
    parser.add_argument("--office-id", type=int, default=1)
    parser.add_argument("--namespace", default="fineract-replay-2455")
    parser.add_argument("--database-pod", default="postgresql-0")
    parser.add_argument("--database-container", default="postgresql")
    parser.add_argument("--database", default="fineract_default")
    parser.add_argument("--database-user", default="root")
    parser.add_argument("--db-dsn", help="Direct PostgreSQL DSN (used by Docker/VPS deployments instead of kubectl).")
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    parser.add_argument("--phase", choices=("regression", "fixed"), required=True)
    parser.add_argument("--correlation-id")
    parser.add_argument("--output", default="replay-1926-result.json")
    parser.add_argument("--plan-output")
    parser.add_argument("--prepare-fixture", type=int, metavar="ROWS")
    parser.add_argument("--cleanup-after", action="store_true")
    args = parser.parse_args()
    if args.office_id <= 0:
        parser.error("--office-id must be positive")

    base_id = args.correlation_id or "replay-1926-" + str(uuid.uuid4())
    correlation_id = base_id if base_id.endswith("-" + args.phase) else base_id + "-" + args.phase
    if args.prepare_fixture is not None:
        prepare_fixture(args.prepare_fixture, args.namespace, args.database_pod, args.database_container,
                        args.database, args.database_user, args.db_dsn)
    apply_phase(args.phase, args.namespace, args.database_pod, args.database_container, args.database, args.database_user,
                args.db_dsn)
    plan = explain_phase(args.phase, args.end_date, args.office_id, args.namespace, args.database_pod,
                         args.database_container, args.database, args.database_user, args.db_dsn)
    if args.plan_output:
        Path(args.plan_output).write_text(plan, encoding="utf-8")

    query = urlencode({"R_officeId": args.office_id, "R_endDate": args.end_date,
                       "locale": "en", "dateFormat": "yyyy-MM-dd"})
    url = args.base_url.rstrip("/") + "/fineract-provider/api/v1/runreports/" + quote(REPORT_NAME) + "?" + query
    token = base64.b64encode((args.username + ":" + args.password).encode()).decode()
    request = Request(url, headers={"Authorization": "Basic " + token, "Fineract-Platform-TenantId": "default",
                                    "X-Correlation-ID": correlation_id})
    started = local_time()
    before = time.perf_counter()
    with urlopen(request, context=ssl._create_unverified_context(), timeout=300) as response:
        raw_body = response.read()
        status = response.status
    body = json.loads(raw_body.decode())
    rows = body.get("data", []) if isinstance(body, dict) else []
    result = {"scenario": "FINERACT-1926", "phase": args.phase, "correlation_id": correlation_id,
              "start": started, "end": local_time(), "duration_ms": round((time.perf_counter() - before) * 1000, 3),
              "http_status": status, "report_rows": len(rows), "response_bytes": len(raw_body),
              "plan_output": args.plan_output}
    Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Replay started Correlation ID: " + correlation_id)
    print(json.dumps(result, indent=2))
    if args.cleanup_after:
        cleanup_fixture(args.namespace, args.database_pod, args.database_container, args.database, args.database_user,
                        args.db_dsn)
        restore_baseline(args.namespace, args.database_pod, args.database_container, args.database, args.database_user,
                         args.db_dsn)


if __name__ == "__main__":
    main()

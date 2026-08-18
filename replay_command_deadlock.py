#!/usr/bin/env python3
"""Bounded FINERACT-1909 replay using concurrent enclosing-transaction savings batches."""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import json
import ssl
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row


def api_request(base_url: str, method: str, path: str, correlation_id: str, payload: Any = None, timeout: int = 120) -> tuple[int, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    token = base64.b64encode(b"mifos:password").decode("ascii")
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}", data=body, method=method,
        headers={"Authorization": f"Basic {token}", "Content-Type": "application/json",
                 "Fineract-Platform-TenantId": "default", "X-Correlation-ID": correlation_id},
    )
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(request, context=context, timeout=timeout) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            detail: Any = json.loads(raw)
        except json.JSONDecodeError:
            detail = raw
        return exc.code, detail


def create_fixture(base_url: str, correlation_id: str) -> tuple[int, int]:
    suffix = uuid.uuid4().hex[:10]
    date = "01 January 2025"
    _, product = api_request(base_url, "POST", "/fineract-provider/api/v1/savingsproducts", correlation_id, {
        "name": f"Replay 1909 {suffix}", "shortName": f"D{suffix[:3]}", "currencyCode": "USD",
        "digitsAfterDecimal": 2, "inMultiplesOf": 0, "nominalAnnualInterestRate": 0,
        "interestCompoundingPeriodType": 1, "interestPostingPeriodType": 4,
        "interestCalculationType": 1, "interestCalculationDaysInYearType": 365,
        "accountingRule": 1, "locale": "en",
    })
    _, client = api_request(base_url, "POST", "/fineract-provider/api/v1/clients", correlation_id, {
        "officeId": 1, "legalFormId": 1, "firstname": "Replay", "lastname": f"Deadlock{suffix}",
        "externalId": f"replay-1909-client-{suffix}", "active": True, "activationDate": date,
        "dateFormat": "dd MMMM yyyy", "locale": "en",
    })
    result: list[int] = []
    for ordinal in (1, 2):
        _, savings = api_request(base_url, "POST", "/fineract-provider/api/v1/savingsaccounts", correlation_id, {
            "clientId": int(client["clientId"]), "productId": int(product["resourceId"]),
            "submittedOnDate": date, "externalId": f"replay-1909-account-{suffix}-{ordinal}",
            "dateFormat": "dd MMMM yyyy", "locale": "en",
        })
        savings_id = int(savings["savingsId"])
        api_request(base_url, "POST", f"/fineract-provider/api/v1/savingsaccounts/{savings_id}?command=approve",
                    correlation_id, {"approvedOnDate": date, "dateFormat": "dd MMMM yyyy", "locale": "en"})
        api_request(base_url, "POST", f"/fineract-provider/api/v1/savingsaccounts/{savings_id}?command=activate",
                    correlation_id, {"activatedOnDate": date, "dateFormat": "dd MMMM yyyy", "locale": "en"})
        api_request(base_url, "POST", f"/fineract-provider/api/v1/savingsaccounts/{savings_id}/transactions?command=deposit",
                    correlation_id, {"transactionDate": date, "transactionAmount": 1000, "paymentTypeId": 1,
                                     "dateFormat": "dd MMMM yyyy", "locale": "en"})
        result.append(savings_id)
    return result[0], result[1]


def batch_body(first: int, second: int, note: str) -> list[dict[str, Any]]:
    transaction = json.dumps({"locale": "en", "dateFormat": "dd MMMM yyyy", "transactionDate": "01 January 2025",
                              "transactionAmount": "10", "paymentTypeId": "1", "note": note})
    requests: list[dict[str, Any]] = []
    for request_id, account_id, command in ((1, first, "deposit"), (2, first, "withdrawal"),
                                             (3, second, "deposit"), (4, second, "withdrawal")):
        requests.append({"requestId": request_id,
                         "relativeUrl": f"v1/savingsaccounts/{account_id}/transactions?command={command}",
                         "method": "POST", "body": transaction})
    return requests


def run_batch(base_url: str, correlation_id: str, first: int, second: int, ordinal: int) -> dict[str, Any]:
    started = time.perf_counter()
    status, response = api_request(base_url, "POST",
                                   "/fineract-provider/api/v1/batches?tenantIdentifier=default&enclosingTransaction=true",
                                   correlation_id, batch_body(first, second, f"replay-1909-{ordinal}"))
    return {"status": status, "duration_ms": round((time.perf_counter() - started) * 1000, 3), "response": response}


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay FINERACT-1909 using the historical concurrent savings batch workload.")
    parser.add_argument("--phase", choices=("regression", "fixed"), required=True)
    parser.add_argument("--base-url", default="https://127.0.0.1:10443")
    parser.add_argument("--db-dsn", default="postgresql://root:postgres@127.0.0.1:65432/fineract_default")
    parser.add_argument("--pairs", type=int, default=5, help="Opposing batch pairs (1-20; default: 5).")
    parser.add_argument("--correlation-id")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.pairs <= 20:
        raise SystemExit("--pairs must be between 1 and 20")

    correlation_id = args.correlation_id or f"replay-1909-{args.phase}-{uuid.uuid4()}"
    started = datetime.now().astimezone()
    print(f"Replay started Correlation ID: {correlation_id}", flush=True)
    first, second = create_fixture(args.base_url, correlation_id)

    with psycopg.connect(args.db_dsn, autocommit=True, row_factory=dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()")
            deadlocks_before = int(cursor.fetchone()["deadlocks"])

    jobs: list[tuple[int, int, int]] = []
    for ordinal in range(args.pairs):
        jobs.extend(((first, second, ordinal * 2 + 1), (second, first, ordinal * 2 + 2)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(jobs), 10)) as executor:
        futures = [executor.submit(run_batch, args.base_url, correlation_id, a, b, n) for a, b, n in jobs]
        results = [future.result(timeout=180) for future in futures]

    with psycopg.connect(args.db_dsn, autocommit=True, row_factory=dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()")
            deadlocks_after = int(cursor.fetchone()["deadlocks"])

    ended = datetime.now().astimezone()
    successful = sum(1 for item in results if item["status"] == 200 and isinstance(item["response"], list)
                     and item["response"] and item["response"][0].get("statusCode") == 200)
    failed = len(results) - successful
    evidence = {"scenario": "FINERACT-1909", "phase": args.phase, "correlation_id": correlation_id,
                "started": started.isoformat(), "ended": ended.isoformat(), "accounts": [first, second],
                "opposing_batches": len(results), "successful_batches": successful, "failed_batches": failed,
                "deadlocks_before": deadlocks_before, "deadlocks_after": deadlocks_after,
                "deadlocks_delta": deadlocks_after - deadlocks_before, "results": results}
    print(json.dumps(evidence, indent=2, default=str), flush=True)
    if args.output:
        args.output.write_text(json.dumps(evidence, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

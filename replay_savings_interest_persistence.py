#!/usr/bin/env python3
"""Bounded FINERACT-1495 regression/fixed replay using the real savings-interest job path."""

from __future__ import annotations

import argparse
import base64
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


def api_request(base_url: str, method: str, path: str, correlation_id: str, payload: dict[str, Any] | None = None) -> Any:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    token = base64.b64encode(b"mifos:password").decode("ascii")
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}{path}",
        data=body,
        method=method,
        headers={
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json",
            "Fineract-Platform-TenantId": "default",
            "X-Correlation-ID": correlation_id,
        },
    )
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(request, context=context, timeout=300) as response:
            raw = response.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path} returned HTTP {exc.code}: {detail}") from exc


def create_fixture(base_url: str, correlation_id: str, accounts: int) -> list[int]:
    suffix = uuid.uuid4().hex[:10]
    today = "01 January 2025"
    product = api_request(
        base_url,
        "POST",
        "/fineract-provider/api/v1/savingsproducts",
        correlation_id,
        {
            "name": f"Replay 1495 {suffix}",
            "shortName": f"R{suffix[:3]}",
            "currencyCode": "USD",
            "digitsAfterDecimal": 2,
            "inMultiplesOf": 0,
            "nominalAnnualInterestRate": 10,
            "interestCompoundingPeriodType": 1,
            "interestPostingPeriodType": 4,
            "interestCalculationType": 1,
            "interestCalculationDaysInYearType": 365,
            "accountingRule": 1,
            "locale": "en",
        },
    )
    product_id = int(product["resourceId"])
    savings_ids: list[int] = []
    for ordinal in range(1, accounts + 1):
        client = api_request(
            base_url,
            "POST",
            "/fineract-provider/api/v1/clients",
            correlation_id,
            {
                "officeId": 1,
                "legalFormId": 1,
                "firstname": "Replay",
                "lastname": f"Interest{suffix}{ordinal}",
                "externalId": f"replay-1495-client-{suffix}-{ordinal}",
                "active": True,
                "activationDate": today,
                "dateFormat": "dd MMMM yyyy",
                "locale": "en",
            },
        )
        savings = api_request(
            base_url,
            "POST",
            "/fineract-provider/api/v1/savingsaccounts",
            correlation_id,
            {
                "clientId": int(client["clientId"]),
                "productId": product_id,
                "submittedOnDate": today,
                "dateFormat": "dd MMMM yyyy",
                "locale": "en",
            },
        )
        savings_id = int(savings["savingsId"])
        api_request(
            base_url,
            "POST",
            f"/fineract-provider/api/v1/savingsaccounts/{savings_id}?command=approve",
            correlation_id,
            {"approvedOnDate": today, "dateFormat": "dd MMMM yyyy", "locale": "en"},
        )
        api_request(
            base_url,
            "POST",
            f"/fineract-provider/api/v1/savingsaccounts/{savings_id}?command=activate",
            correlation_id,
            {"activatedOnDate": today, "dateFormat": "dd MMMM yyyy", "locale": "en"},
        )
        api_request(
            base_url,
            "POST",
            f"/fineract-provider/api/v1/savingsaccounts/{savings_id}/transactions?command=deposit",
            correlation_id,
            {
                "transactionDate": today,
                "transactionAmount": 1000,
                "paymentTypeId": 1,
                "dateFormat": "dd MMMM yyyy",
                "locale": "en",
            },
        )
        savings_ids.append(savings_id)
    return savings_ids


def statement_evidence(connection: Any) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT queryid::text AS query_id, left(query, 240) AS query, calls, rows,
                   round(total_exec_time::numeric, 3) AS total_exec_ms,
                   round(mean_exec_time::numeric, 3) AS mean_exec_ms
            FROM pg_stat_statements
            WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
              AND (query ILIKE '%m_savings_account%' OR query ILIKE '%m_savings_account_transaction%')
            ORDER BY total_exec_time DESC, calls DESC
            LIMIT 20
            """
        )
        return [dict(row) for row in cursor.fetchall()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay FINERACT-1495 using the real savings-interest posting path.")
    parser.add_argument("--phase", choices=("regression", "fixed"), required=True)
    parser.add_argument("--base-url", default="https://127.0.0.1:10443")
    parser.add_argument("--db-dsn", default="postgresql://root:postgres@127.0.0.1:65432/fineract_default")
    parser.add_argument("--accounts", type=int, default=50)
    parser.add_argument("--thread-pool-size", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=25)
    parser.add_argument("--correlation-id")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.accounts <= 500:
        raise SystemExit("--accounts must be between 1 and 500")

    correlation_id = args.correlation_id or f"replay-1495-{args.phase}-{uuid.uuid4()}"
    started = datetime.now().astimezone()
    print(f"Replay started Correlation ID: {correlation_id}", flush=True)

    with psycopg.connect(args.db_dsn, autocommit=True, row_factory=dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS pg_stat_statements")
            cursor.execute(
                """
                UPDATE m_savings_account account
                   SET status_enum = 600
                  FROM m_client client
                 WHERE account.client_id = client.id
                   AND client.external_id LIKE 'replay-1495-client-%'
                   AND account.status_enum = 300
                """
            )
            cursor.execute("SELECT pg_stat_statements_reset()")
        savings_ids = create_fixture(args.base_url, correlation_id, args.accounts)
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_stat_statements_reset()")
        request_started = time.perf_counter()
        result = api_request(
            args.base_url,
            "POST",
            "/fineract-provider/api/v1/internal/replay/savings-interest"
            f"?threadPoolSize={args.thread_pool_size}&batchSize={args.batch_size}",
            correlation_id,
        )
        duration_ms = (time.perf_counter() - request_started) * 1000
        statements = statement_evidence(connection)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE m_savings_account SET status_enum = 600 WHERE id = ANY(%s)", (savings_ids,))

    ended = datetime.now().astimezone()
    evidence = {
        "scenario": "FINERACT-1495",
        "phase": args.phase,
        "correlation_id": correlation_id,
        "started": started.isoformat(),
        "ended": ended.isoformat(),
        "accounts": args.accounts,
        "http_duration_ms": round(duration_ms, 3),
        "server_result": result,
        "statements": statements,
    }
    print(json.dumps(evidence, indent=2, default=str), flush=True)
    if args.output:
        args.output.write_text(json.dumps(evidence, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

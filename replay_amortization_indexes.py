#!/usr/bin/env python3
"""Run the bounded FINERACT-2348 regression/fixed index comparison with direct PostgreSQL access."""

from __future__ import annotations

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

import psycopg
from psycopg.rows import dict_row


INDEXES = (
    ("idx_m_loan_am_all_map_base_loan_id", "loan_id"),
    ("idx_m_loan_am_all_map_base_loan_txn_id", "base_loan_transaction_id"),
    ("idx_m_loan_am_all_map_amort_loan_txn_id", "amortization_loan_transaction_id"),
)
FIXTURE_AMOUNT = "2348.000001"


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def request_phase(base_url: str, correlation_id: str, loan_id: int, transaction_id: int,
                  iterations: int, username: str, password: str) -> dict:
    query = urlencode({"loanId": loan_id, "baseTransactionId": transaction_id, "iterations": iterations})
    url = base_url.rstrip("/") + "/fineract-provider/api/v1/internal/replay/amortization-allocation?" + query
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    request = Request(url, headers={"Authorization": "Basic " + token,
                                    "Fineract-Platform-TenantId": "default",
                                    "X-Correlation-ID": correlation_id})
    started = time.perf_counter()
    with urlopen(request, context=ssl._create_unverified_context(), timeout=300) as response:
        body = json.loads(response.read().decode())
        status = response.status
    return {"http_status": status, "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            "correlation_id": correlation_id, "response": body}


def plan(cursor, loan_id: int, transaction_id: int) -> str:
    cursor.execute("""
        EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
        SELECT COALESCE(SUM(CASE WHEN amortization_type = 'AM' THEN amount
                                WHEN amortization_type = 'AM_ADJ' THEN (0 - amount) ELSE 0 END), 0)
        FROM m_loan_amortization_allocation_mapping
        WHERE base_loan_transaction_id = %s AND loan_id = %s
    """, (transaction_id, loan_id))
    return "\n".join(str(row["QUERY PLAN"]) for row in cursor.fetchall())


def stats(cursor) -> dict:
    cursor.execute("""
        SELECT seq_scan, idx_scan, seq_tup_read, idx_tup_fetch, n_live_tup AS live_rows
        FROM pg_stat_user_tables WHERE relname = 'm_loan_amortization_allocation_mapping'
    """)
    return dict(cursor.fetchone())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="https://127.0.0.1:8443")
    parser.add_argument("--db-dsn", default="postgresql://root:postgres@127.0.0.1:5432/fineract_default")
    parser.add_argument("--rows", type=int, default=250_000)
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--correlation-id")
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    parser.add_argument("--output", type=Path, default=Path("replay-2348-result.json"))
    args = parser.parse_args()
    if not 10_000 <= args.rows <= 2_000_000:
        parser.error("--rows must be between 10000 and 2000000")
    if not 1 <= args.iterations <= 20:
        parser.error("--iterations must be between 1 and 20")

    replay_id = args.correlation_id or f"replay-2348-{uuid.uuid4()}"
    regression_id = replay_id + "-regression"
    fixed_id = replay_id + "-fixed"
    started = now()
    print(f"Replay started Correlation ID: {replay_id}", flush=True)
    print(f"Regression correlation ID: {regression_id}", flush=True)
    print(f"Fixed correlation ID: {fixed_id}", flush=True)

    with psycopg.connect(args.db_dsn, autocommit=True, row_factory=dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT loan_id, id FROM m_loan_transaction ORDER BY id LIMIT 2")
            identifiers = cursor.fetchall()
            if len(identifiers) < 2:
                raise RuntimeError("Two real loan transactions are required before FINERACT-2348 can run.")
            loan_id, transaction_id = int(identifiers[0]["loan_id"]), int(identifiers[0]["id"])
            noise_loan_id, noise_transaction_id = int(identifiers[1]["loan_id"]), int(identifiers[1]["id"])
            target_rows = min(1000, max(100, args.rows // 100))
            for index, _ in INDEXES:
                cursor.execute(f'DROP INDEX IF EXISTS "{index}"')
            cursor.execute("DELETE FROM m_loan_amortization_allocation_mapping WHERE amount = %s", (FIXTURE_AMOUNT,))
            cursor.execute("""
                INSERT INTO m_loan_amortization_allocation_mapping
                  (loan_id, base_loan_transaction_id, date, amortization_loan_transaction_id, amortization_type, amount)
                SELECT %s, %s, DATE '2025-01-01' + (g %% 365)::integer, %s, 'AM', %s
                FROM generate_series(1, %s) AS generated(g)
            """, (loan_id, transaction_id, transaction_id, FIXTURE_AMOUNT, target_rows))
            cursor.execute("""
                INSERT INTO m_loan_amortization_allocation_mapping
                  (loan_id, base_loan_transaction_id, date, amortization_loan_transaction_id, amortization_type, amount)
                SELECT %s, %s, DATE '2025-01-01' + (g %% 365)::integer, %s, 'AM', %s
                FROM generate_series(1, %s) AS generated(g)
            """, (noise_loan_id, noise_transaction_id, noise_transaction_id, FIXTURE_AMOUNT, args.rows - target_rows))
            cursor.execute("ANALYZE m_loan_amortization_allocation_mapping")
            cursor.execute("SELECT pg_stat_reset()")
            regression_plan = plan(cursor, loan_id, transaction_id)
            regression_request = request_phase(args.base_url, regression_id, loan_id, transaction_id,
                                               args.iterations, args.username, args.password)
            regression_stats = stats(cursor)

            for index, column in INDEXES:
                cursor.execute(f'CREATE INDEX "{index}" ON m_loan_amortization_allocation_mapping("{column}")')
            cursor.execute("ANALYZE m_loan_amortization_allocation_mapping")
            cursor.execute("SELECT pg_stat_reset()")
            fixed_plan = plan(cursor, loan_id, transaction_id)
            fixed_request = request_phase(args.base_url, fixed_id, loan_id, transaction_id,
                                          args.iterations, args.username, args.password)
            fixed_stats = stats(cursor)
            cursor.execute("DELETE FROM m_loan_amortization_allocation_mapping WHERE amount = %s", (FIXTURE_AMOUNT,))
            cursor.execute("ANALYZE m_loan_amortization_allocation_mapping")

    result = {"scenario": "FINERACT-2348", "start": started, "end": now(), "correlation_id": replay_id,
              "regression_correlation_id": regression_id, "fixed_correlation_id": fixed_id,
              "fixture_rows": args.rows, "target_rows": target_rows, "loan_id": loan_id,
              "base_transaction_id": transaction_id, "regression_plan": regression_plan,
              "fixed_plan": fixed_plan, "regression_table_stats": regression_stats,
              "fixed_table_stats": fixed_stats, "requests": [regression_request, fixed_request]}
    rendered = json.dumps(result, indent=2, ensure_ascii=False, default=str)
    print(rendered)
    args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

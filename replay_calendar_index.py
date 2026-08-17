#!/usr/bin/env python3
"""Bounded FINERACT-2081 regression/fixed comparison runner."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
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


INDEX_NAME = "idx_m_calendar_instance_entity_id_entity_type"
FIXTURE_TITLE = "FINERACT-2081 calendar index replay fixture"
ENTITY_OFFSET = 9_000_000_000
CORRELATION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,100}$")


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def execute(connection: psycopg.Connection[Any], statement: str, parameters: tuple[Any, ...] = ()) -> None:
    with connection.cursor() as cursor:
        cursor.execute(statement, parameters)


def query(connection: psycopg.Connection[Any], statement: str, parameters: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(statement, parameters)
        return list(cursor.fetchall())


def plan(connection: psycopg.Connection[Any], target_entity_id: int) -> list[str]:
    rows = query(
        connection,
        """
        EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
        SELECT c.id, ci.id, ci.entity_id, ci.entity_type_enum, c.title, c.start_date
          FROM m_calendar c
          JOIN m_calendar_instance ci ON ci.calendar_id = c.id,
               m_appuser creating_user,
               m_appuser updating_user
         WHERE c.created_by = creating_user.id
           AND c.last_modified_by = updating_user.id
           AND ci.entity_id = %s
           AND ci.entity_type_enum = 1
         ORDER BY c.start_date
        """,
        (target_entity_id,),
    )
    return [str(row["QUERY PLAN"]) for row in rows]


def table_stats(connection: psycopg.Connection[Any]) -> dict[str, int]:
    rows = query(
        connection,
        """
        SELECT seq_scan, COALESCE(idx_scan, 0) AS idx_scan,
               seq_tup_read, COALESCE(idx_tup_fetch, 0) AS idx_tup_fetch
          FROM pg_stat_user_tables
         WHERE schemaname = 'public' AND relname = 'm_calendar_instance'
        """,
    )
    return dict(rows[0]) if rows else {}


def calendar_requests(args: argparse.Namespace, phase: str, correlation_id: str, target_entity_id: int) -> list[dict[str, Any]]:
    url = f"{args.base_url.rstrip('/')}/fineract-provider/api/v1/clients/{target_entity_id}/calendars"
    authorization = base64.b64encode(f"{args.username}:{args.password}".encode()).decode()
    context = ssl._create_unverified_context()
    samples: list[dict[str, Any]] = []
    for request_number in range(1, args.requests_per_phase + 1):
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Basic {authorization}",
                "Fineract-Platform-TenantId": args.tenant,
                "X-Correlation-ID": correlation_id,
            },
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, context=context, timeout=args.request_timeout) as response:
                status = response.status
                body = response.read()
        except urllib.error.HTTPError as error:
            status = error.code
            body = error.read()
        duration_ms = round((time.perf_counter() - started) * 1000, 3)
        samples.append(
            {
                "phase": phase,
                "request": request_number,
                "http_status": status,
                "duration_ms": duration_ms,
                "response_bytes": len(body),
                "correlation_id": correlation_id,
            }
        )
    return samples


def table_detail(api_url: str) -> dict[str, Any]:
    url = f"{api_url.rstrip('/')}/tools/database/tables/m_calendar_instance?schema=public"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="https://127.0.0.1:10443")
    parser.add_argument("--database-host", default=os.getenv("TESTDB_HOSTNAME", "127.0.0.1"))
    parser.add_argument("--database-port", type=int, default=int(os.getenv("TESTDB_PORT", "65432")))
    parser.add_argument("--database-name", default=os.getenv("TESTDB_NAME", "fineract_default"))
    parser.add_argument("--database-user", default=os.getenv("TESTDB_USERNAME", "root"))
    parser.add_argument("--database-password", default=os.getenv("TESTDB_PASSWORD", "postgres"))
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    parser.add_argument("--tenant", default="default")
    parser.add_argument("--rows", type=int, choices=range(1_000, 10_000_001), default=5_000_000, metavar="1000..10000000")
    parser.add_argument("--requests-per-phase", type=int, choices=range(1, 21), default=3)
    parser.add_argument("--observation-seconds", type=int, choices=range(0, 121), default=20)
    parser.add_argument("--request-timeout", type=int, default=120)
    parser.add_argument("--correlation-id")
    parser.add_argument("--report-directory", type=Path)
    parser.add_argument(
        "--telemetry-api-url",
        help="optional telemetry API URL used to capture table metadata in each phase",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_arguments()
    correlation_id = args.correlation_id or f"replay-2081-{uuid.uuid4()}"
    if not CORRELATION_PATTERN.fullmatch(correlation_id):
        raise SystemExit("correlation ID must contain 1-101 safe alphanumeric/punctuation characters")
    regression_id = f"{correlation_id}-regression"
    fixed_id = f"{correlation_id}-fixed"
    target_entity_id = ENTITY_OFFSET + args.rows
    report_directory = args.report_directory or Path("build/reports/replay-2081") / correlation_id
    report_directory.mkdir(parents=True, exist_ok=True)
    started_at = now_iso()

    print(f"FINERACT-2081 replay started: {started_at}")
    print(f"Replay correlation ID: {correlation_id}")
    print(f"Regression correlation ID: {regression_id}")
    print(f"Fixed correlation ID: {fixed_id}")
    print(f"Fixture rows: {args.rows}")

    connection = psycopg.connect(
        host=args.database_host,
        port=args.database_port,
        dbname=args.database_name,
        user=args.database_user,
        password=args.database_password,
        connect_timeout=10,
        autocommit=True,
    )
    try:
        execute(connection, f"DROP INDEX IF EXISTS {INDEX_NAME}")
        execute(
            connection,
            """
            DELETE FROM m_calendar_instance ci USING m_calendar c
             WHERE ci.calendar_id = c.id AND c.title = %s
            """,
            (FIXTURE_TITLE,),
        )
        execute(connection, "DELETE FROM m_calendar WHERE title = %s", (FIXTURE_TITLE,))
        execute(connection, "VACUUM FULL m_calendar_instance")
        print("Loading the bounded calendar-instance fixture and restoring the missing-index regression...")
        execute(
            connection,
            """
            WITH fixture_calendar AS (
              INSERT INTO m_calendar (
                title, start_date, calendar_type_enum, repeating, recurrence,
                created_by, last_modified_by, created_on_utc, last_modified_on_utc
              )
              SELECT %s, DATE '2025-01-06', 1, true,
                     'FREQ=WEEKLY;INTERVAL=1;BYDAY=MO', id, id, now(), now()
                FROM m_appuser ORDER BY id LIMIT 1
              RETURNING id
            )
            INSERT INTO m_calendar_instance (calendar_id, entity_id, entity_type_enum)
            SELECT fixture_calendar.id, %s + generated.id, 1
              FROM fixture_calendar
              CROSS JOIN generate_series(1, %s) AS generated(id)
            """,
            (FIXTURE_TITLE, ENTITY_OFFSET, args.rows),
        )
        execute(connection, "ANALYZE m_calendar")
        execute(connection, "ANALYZE m_calendar_instance")
        execute(connection, "SELECT pg_stat_reset()")

        regression_plan = plan(connection, target_entity_id)
        (report_directory / "regression-plan.txt").write_text("\n".join(regression_plan) + "\n", encoding="utf-8")
        print("\n".join(regression_plan))
        regression_requests = calendar_requests(args, "regression", regression_id, target_entity_id)
        time.sleep(1)  # PostgreSQL publishes cumulative table statistics asynchronously.
        execute(connection, "SELECT pg_stat_clear_snapshot()")
        regression_stats = table_stats(connection)
        regression_detail = table_detail(args.telemetry_api_url) if args.telemetry_api_url else None
        if regression_detail:
            (report_directory / "regression-table-detail.json").write_text(
                json.dumps(regression_detail, indent=2) + "\n", encoding="utf-8"
            )
        if args.observation_seconds:
            time.sleep(args.observation_seconds)

        print("Applying the upstream FINERACT-2081 composite index fix...")
        execute(
            connection,
            f"CREATE INDEX CONCURRENTLY {INDEX_NAME} ON m_calendar_instance(entity_id, entity_type_enum)",
        )
        execute(connection, "ANALYZE m_calendar_instance")
        execute(connection, "SELECT pg_stat_reset()")

        fixed_plan = plan(connection, target_entity_id)
        (report_directory / "fixed-plan.txt").write_text("\n".join(fixed_plan) + "\n", encoding="utf-8")
        print("\n".join(fixed_plan))
        fixed_requests = calendar_requests(args, "fixed", fixed_id, target_entity_id)
        time.sleep(1)
        execute(connection, "SELECT pg_stat_clear_snapshot()")
        fixed_stats = table_stats(connection)
        fixed_detail = table_detail(args.telemetry_api_url) if args.telemetry_api_url else None
        if fixed_detail:
            (report_directory / "fixed-table-detail.json").write_text(
                json.dumps(fixed_detail, indent=2) + "\n", encoding="utf-8"
            )
        if args.observation_seconds:
            time.sleep(args.observation_seconds)
    finally:
        connection.close()

    summary = {
        "replay": "FINERACT-2081",
        "started_at": started_at,
        "ended_at": now_iso(),
        "correlation_id": correlation_id,
        "regression_correlation_id": regression_id,
        "fixed_correlation_id": fixed_id,
        "fixture_rows": args.rows,
        "observation_seconds": args.observation_seconds,
        "target_entity_id": target_entity_id,
        "index": INDEX_NAME,
        "regression_table_stats": regression_stats,
        "fixed_table_stats": fixed_stats,
        "regression_indexes": [item["index_name"] for item in (regression_detail or {}).get("indexes", [])],
        "fixed_indexes": [item["index_name"] for item in (fixed_detail or {}).get("indexes", [])],
        "requests": regression_requests + fixed_requests,
    }
    (report_directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Evidence directory: {report_directory.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

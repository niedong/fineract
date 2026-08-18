#!/usr/bin/env python3
"""Bounded FINERACT-2455 regression/fixed replay driver.

Fixture setup uses PostgreSQL only to clone one genuine Fineract-generated
external event. The measured operation is the real SendAsynchronousEventsTasklet
entered synchronously through the replay-only HTTP resource.
"""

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


DEFAULT_BATCH_SIZES = "7,11,17,23,31,43,59,73,89,107,127,149,173,199"


def api_request(
    base_url: str,
    method: str,
    path: str,
    correlation_id: str,
    username: str,
    password: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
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
        with urllib.request.urlopen(request, context=context, timeout=120) as response:
            raw = response.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path} returned HTTP {exc.code}: {detail}") from exc


def enable_seed_event(base_url: str, correlation_id: str, username: str, password: str) -> None:
    api_request(
        base_url,
        "PUT",
        "/fineract-provider/api/v1/externalevents/configuration",
        correlation_id,
        username,
        password,
        {"externalEventConfigurations": {"ClientCreateBusinessEvent": True}},
    )


def create_seed_event(base_url: str, correlation_id: str, username: str, password: str) -> None:
    suffix = uuid.uuid4().hex[:12]
    today = datetime.now().strftime("%d %B %Y")
    api_request(
        base_url,
        "POST",
        "/fineract-provider/api/v1/clients",
        correlation_id,
        username,
        password,
        {
            "officeId": 1,
            "legalFormId": 1,
            "firstname": "Replay",
            "lastname": f"Plan{suffix}",
            "externalId": f"replay-2455-client-{suffix}",
            "active": True,
            "activationDate": today,
            "dateFormat": "dd MMMM yyyy",
            "locale": "en",
        },
    )


def configure_batch_size(
    base_url: str, correlation_id: str, username: str, password: str, batch_size: int
) -> None:
    api_request(
        base_url,
        "PUT",
        "/fineract-provider/api/v1/configurations/name/external-event-batch-size",
        correlation_id,
        username,
        password,
        {"value": batch_size},
    )


def trigger_tasklet(base_url: str, correlation_id: str, username: str, password: str) -> float:
    started = time.perf_counter()
    result = api_request(
        base_url,
        "POST",
        "/fineract-provider/api/v1/internal/replay/external-events",
        correlation_id,
        username,
        password,
    )
    duration_ms = (time.perf_counter() - started) * 1000
    if not isinstance(result, dict) or result.get("status") != "FINISHED":
        raise RuntimeError(f"Unexpected replay endpoint response: {result!r}")
    return duration_ms


def prepare_database(connection: Any) -> None:
    with connection.cursor() as cursor:
        cursor.execute("CREATE EXTENSION IF NOT EXISTS pg_stat_statements")
        cursor.execute("SELECT pg_stat_statements_reset()")
        cursor.execute("UPDATE m_external_event SET status = 'SENT', sent_at = now() WHERE status = 'TO_BE_SENT'")
        cursor.execute("DELETE FROM m_external_event WHERE idempotency_key LIKE 'replay-2455-fixture-%'")


def seed_id(connection: Any) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM m_external_event
            WHERE type = 'ClientCreateBusinessEvent'
            ORDER BY id DESC
            LIMIT 1
            """
        )
        row = cursor.fetchone()
        if row is None:
            raise RuntimeError("Fineract did not persist a ClientCreateBusinessEvent seed event.")
        event_id = int(row["id"])
        # Creating/activating the seed client can enqueue more than one genuine
        # business event. Drain every pre-fixture event so the configured batch
        # contains only the cloned rows whose query shape is being measured.
        cursor.execute("UPDATE m_external_event SET status = 'SENT', sent_at = now() WHERE status = 'TO_BE_SENT'")
        return event_id


def clone_batch(connection: Any, event_id: int, phase: str, ordinal: int, count: int) -> None:
    prefix = f"replay-2455-fixture-{phase}-{ordinal}-"
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO m_external_event
                (type, category, schema, data, created_at, status, sent_at,
                 idempotency_key, business_date, aggregate_root_id)
            SELECT event.type,
                   event.category,
                   event.schema,
                   event.data,
                   now(),
                   'TO_BE_SENT',
                   NULL,
                   %s || series.value::text,
                   event.business_date,
                   event.aggregate_root_id
            FROM m_external_event event
            CROSS JOIN generate_series(1, %s) AS series(value)
            WHERE event.id = %s
            """,
            (prefix, count, event_id),
        )


def verify_sent(connection: Any, phase: str, ordinal: int, expected: int) -> None:
    prefix = f"replay-2455-fixture-{phase}-{ordinal}-%"
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) AS count FROM m_external_event WHERE idempotency_key LIKE %s AND status = 'SENT'",
            (prefix,),
        )
        actual = int(cursor.fetchone()["count"])
    if actual != expected:
        raise RuntimeError(f"Expected {expected} sent replay events, found {actual}.")


def statement_evidence(connection: Any) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT queryid::text AS query_id,
                   query,
                   calls,
                   plans,
                   round(total_plan_time::numeric, 3) AS total_plan_ms,
                   round(total_exec_time::numeric, 3) AS total_exec_ms,
                   round(mean_exec_time::numeric, 3) AS mean_exec_ms,
                   rows
            FROM pg_stat_statements
            WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
              AND query ILIKE 'update%'
              AND query ILIKE '%m_external_event%'
            ORDER BY total_exec_time DESC, calls DESC
            """
        )
        return [dict(row) for row in cursor.fetchall()]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Replay FINERACT-2455 using the real external-event tasklet.")
    parser.add_argument("--phase", choices=("regression", "fixed"), required=True)
    parser.add_argument("--base-url", default="https://127.0.0.1:12455")
    parser.add_argument("--db-dsn", default="postgresql://root:postgres@127.0.0.1:62455/fineract_default")
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    parser.add_argument("--batch-sizes", default=DEFAULT_BATCH_SIZES)
    parser.add_argument("--correlation-id")
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    batch_sizes = [int(value) for value in args.batch_sizes.split(",") if value.strip()]
    if not batch_sizes or any(value < 1 or value > 1000 for value in batch_sizes):
        raise SystemExit("batch sizes must contain values between 1 and 1000")
    correlation_id = args.correlation_id or f"replay-2455-{args.phase}-{uuid.uuid4()}"
    started = datetime.now().astimezone()
    print(f"Replay started Correlation ID: {correlation_id}", flush=True)

    with psycopg.connect(args.db_dsn, autocommit=True, row_factory=dict_row) as connection:
        prepare_database(connection)
        enable_seed_event(args.base_url, correlation_id, args.username, args.password)
        create_seed_event(args.base_url, correlation_id, args.username, args.password)
        event_id = seed_id(connection)
        durations = []
        for ordinal, batch_size in enumerate(batch_sizes, start=1):
            configure_batch_size(
                args.base_url, correlation_id, args.username, args.password, batch_size
            )
            clone_batch(connection, event_id, args.phase, ordinal, batch_size)
            duration_ms = trigger_tasklet(args.base_url, correlation_id, args.username, args.password)
            verify_sent(connection, args.phase, ordinal, batch_size)
            durations.append({"batch_size": batch_size, "duration_ms": round(duration_ms, 3)})
            print(f"batch={batch_size} duration_ms={duration_ms:.3f}", flush=True)
        statements = statement_evidence(connection)

    ended = datetime.now().astimezone()
    evidence = {
        "scenario": "FINERACT-2455",
        "phase": args.phase,
        "correlation_id": correlation_id,
        "start": started.isoformat(timespec="milliseconds"),
        "end": ended.isoformat(timespec="milliseconds"),
        "duration_seconds": round((ended - started).total_seconds(), 3),
        "event_count": sum(batch_sizes),
        "distinct_batch_sizes": len(set(batch_sizes)),
        "requests": durations,
        "statement_shape_count": len(statements),
        "statements": statements,
    }
    rendered = json.dumps(evidence, indent=2, ensure_ascii=False, default=str)
    print(rendered)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""FastAPI telemetry gateway for Prometheus, Loki, and Tempo."""

from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, Query

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # Keeps non-database telemetry available after a partial install.
    psycopg = None
    dict_row = None


DURATION_RE = re.compile(r"^(\d+)(ms|s|m|h|d|w)$")
LABEL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
TRACE_ID_RE = re.compile(r"^[0-9a-fA-F]{16,32}$")
CORRELATION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
SYMBOL_PREFIX_RE = re.compile(r"^\S{1,256}$")
DATABASE_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]{0,62}$")
JAVA_FRAME_RE = re.compile(
    r"^\s*at\s+(?P<symbol>[^\s(]+)"
    r"\((?P<file>[^:()]+):(?P<line>\d+)\)"
)
MAX_RANGE = timedelta(days=7)
MAX_POINTS = 20_000
MEBIBYTE = 1024 * 1024


@dataclass(frozen=True)
class Settings:
    prometheus: str = os.getenv("TELEMETRY_PROMETHEUS_URL", "http://localhost:9090").rstrip("/")
    loki: str = os.getenv("TELEMETRY_LOKI_URL", "http://localhost:3100").rstrip("/")
    tempo: str = os.getenv("TELEMETRY_TEMPO_URL", "http://localhost:3200").rstrip("/")
    scope: str = os.getenv("TELEMETRY_SCOPE", "fineract-replay-unified")
    service: str = os.getenv("TELEMETRY_SERVICE", "fineract-replay-unified")
    container: str = os.getenv("TELEMETRY_CONTAINER", "fineract")
    app_job: str = os.getenv("TELEMETRY_APP_JOB", "fineract-replay-unified-server")
    db_job: str = os.getenv("TELEMETRY_DB_JOB", "postgresql-replay-unified")
    prom_scope_label: str = os.getenv("TELEMETRY_PROM_SCOPE_LABEL", "namespace")
    loki_scope_label: str = os.getenv("TELEMETRY_LOKI_SCOPE_LABEL", "namespace")
    prom_container_label: str = os.getenv("TELEMETRY_PROM_CONTAINER_LABEL", "container")
    loki_container_label: str = os.getenv("TELEMETRY_LOKI_CONTAINER_LABEL", "container")
    database_host: str = os.getenv("TELEMETRY_DATABASE_HOST", "127.0.0.1")
    database_port: int = int(os.getenv("TELEMETRY_DATABASE_PORT", "65432"))
    database_name: str = os.getenv("TELEMETRY_DATABASE_NAME", "fineract_default")
    database_user: str = os.getenv("TELEMETRY_DATABASE_USER", "root")
    database_password: str = os.getenv("TELEMETRY_DATABASE_PASSWORD", "postgres")
    database_schemas: str = os.getenv("TELEMETRY_DATABASE_SCHEMAS", "public")


CFG = Settings()
app = FastAPI(
    title="Fineract Telemetry Tools",
    version="2.0.0",
    description="Bounded, backend-neutral access to Fineract logs, traces, and metrics.",
)


def local_time(value: datetime) -> str:
    return value.astimezone().isoformat(timespec="milliseconds")


def duration(value: str) -> timedelta:
    match = DURATION_RE.fullmatch(value)
    if not match:
        raise HTTPException(422, "Use a duration such as 5m, 1h, or 2d.")
    amount, unit = int(match.group(1)), match.group(2)
    seconds = amount * {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[unit]
    return timedelta(seconds=seconds)


def timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError as exc:
        raise HTTPException(422, "Timestamp must be RFC 3339 and include a timezone.") from exc
    if parsed.tzinfo is None:
        raise HTTPException(422, "Timestamp must include a timezone.")
    return parsed.astimezone(timezone.utc)


def boundary(value: str, now: datetime) -> datetime:
    return now - duration(value) if DURATION_RE.fullmatch(value) else timestamp(value)


def time_window(
    since: str | None,
    until: str | None,
    default: str = "15m",
) -> tuple[datetime, datetime]:
    """
    A duration is relative to now; a timestamp is absolute.

    --since 1h --until 5m means [now-1h, now-5m].
    If only --until is supplied, the default-sized window ends there.
    """
    now = datetime.now(timezone.utc)
    end = boundary(until, now) if until else now
    start = boundary(since, now) if since else end - duration(default)
    if start >= end:
        raise HTTPException(422, "The resolved 'since' time must precede 'until'.")
    if end - start > MAX_RANGE:
        raise HTTPException(422, "The maximum query range is seven days.")
    return start, end


def backend_json(base: str, path: str, params: dict[str, Any] | None = None) -> Any:
    url = base + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "fineract-telemetry/2"}
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise HTTPException(404, "Telemetry record not found.") from exc
        detail = exc.read(2048).decode("utf-8", "replace")
        raise HTTPException(502, f"Telemetry backend returned HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise HTTPException(502, f"Telemetry backend unavailable: {exc}") from exc


def quoted(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def match(label: str, value: str, regex: bool = False) -> str:
    if not LABEL_RE.fullmatch(label):
        raise HTTPException(500, f"Invalid configured telemetry label: {label}")
    return f"{label}{'=~' if regex else '='}{quoted(value)}"


def join(*values: str | None) -> str:
    return ",".join(value for value in values if value)


def scope_matchers(scope: str | None) -> tuple[str, str, str]:
    selected = scope or CFG.scope
    if len(selected) > 200:
        raise HTTPException(422, "Scope is too long.")
    prom = match(CFG.prom_scope_label, selected) if CFG.prom_scope_label and selected else ""
    loki = match(CFG.loki_scope_label, selected) if CFG.loki_scope_label and selected else ""
    return selected, prom, loki


def finite(value: Any) -> float | int | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else number


def prometheus_result(raw: Any, metric: str, description: str, unit: str) -> dict[str, Any]:
    if raw.get("status") != "success":
        raise HTTPException(502, raw.get("error", "Prometheus query failed."))
    series = []
    for item in raw.get("data", {}).get("result", []):
        samples = item.get("values") or ([item["value"]] if item.get("value") else [])
        points = []
        for epoch, value in samples:
            number = finite(value)
            points.append(
                {
                    "timestamp": local_time(datetime.fromtimestamp(float(epoch), timezone.utc)),
                    "value": number,
                    "valid": number is not None,
                }
            )
        series.append({"labels": item.get("metric", {}), "points": points})
    return {"description": description, "metric": metric, "unit": unit, "series": series}


def prometheus(
    query: str,
    metric: str,
    description: str,
    unit: str,
    since: str | None,
    until: str | None,
    step: str,
    instant: bool,
) -> dict[str, Any]:
    if instant:
        at = boundary(until, datetime.now(timezone.utc)) if until else datetime.now(timezone.utc)
        raw = backend_json(CFG.prometheus, "/api/v1/query", {"query": query, "time": at.timestamp()})
        result = prometheus_result(raw, metric, description, unit)
        result["at"] = local_time(at)
        return result
    start, end = time_window(since, until)
    step_seconds = duration(step).total_seconds()
    if step_seconds < 1 or (end - start).total_seconds() / step_seconds > MAX_POINTS:
        raise HTTPException(422, "Step must be at least 1s and produce at most 20,000 points.")
    raw = backend_json(
        CFG.prometheus,
        "/api/v1/query_range",
        {"query": query, "start": start.timestamp(), "end": end.timestamp(), "step": step_seconds},
    )
    result = prometheus_result(raw, metric, description, unit)
    result.update({"start": local_time(start), "end": local_time(end), "step_seconds": step_seconds})
    return result


def container_selector(scope: str | None, container: str | None) -> tuple[str, str, str]:
    selected_scope, prom_scope, _ = scope_matchers(scope)
    selected_container = container or CFG.container
    container_part = (
        match(CFG.prom_container_label, selected_container)
        if CFG.prom_container_label and selected_container
        else ""
    )
    return selected_scope, selected_container, join(prom_scope, container_part)


@app.get("/healthz")
def health() -> dict[str, Any]:
    return {
        "description": "Telemetry API process health.",
        "status": "ok",
        "local_time": local_time(datetime.now(timezone.utc)),
    }


@app.get("/tools/metrics/cpu")
def cpu(
    since: str | None = None,
    until: str | None = None,
    step: str = "15s",
    instant: bool = False,
    scope: str | None = None,
    container: str | None = None,
    unit: str = Query("percent", pattern="^(percent|cores)$"),
) -> dict[str, Any]:
    selected_scope, selected_container, selector = container_selector(scope, container)
    usage = f"sum(rate(container_cpu_usage_seconds_total{{{selector}}}[5m]))"
    if unit == "cores":
        query, metric, description, output_unit = (
            usage,
            "container_cpu_usage",
            "Fineract container CPU consumption.",
            "cores",
        )
    else:
        limit = (
            f"sum(container_spec_cpu_quota{{{selector}}} "
            f"/ container_spec_cpu_period{{{selector}}})"
        )
        query, metric, description, output_unit = (
            f"100 * {usage} / {limit}",
            "container_cpu_limit_used",
            "Percentage of the configured Fineract container CPU limit in use.",
            "percent",
        )
    result = prometheus(query, metric, description, output_unit, since, until, step, instant)
    result["scope"] = {"name": selected_scope, "container": selected_container}
    return result


@app.get("/tools/metrics/memory")
def memory(
    since: str | None = None,
    until: str | None = None,
    step: str = "15s",
    instant: bool = False,
    scope: str | None = None,
    container: str | None = None,
    metric: str = Query(
        "working_set", pattern="^(working_set|rss|cache|limit|percent_of_limit)$"
    ),
) -> dict[str, Any]:
    selected_scope, selected_container, selector = container_selector(scope, container)
    sources = {
        "working_set": "container_memory_working_set_bytes",
        "rss": "container_memory_rss",
        "cache": "container_memory_cache",
        "limit": "container_spec_memory_limit_bytes",
    }
    descriptions = {
        "working_set": "Fineract container memory actively in use, in MiB.",
        "rss": "Fineract container resident set memory in MiB.",
        "cache": "Fineract container filesystem cache memory in MiB.",
        "limit": "Configured Fineract container memory limit in MiB.",
        "percent_of_limit": "Percentage of the Fineract container memory limit in use.",
    }
    if metric == "percent_of_limit":
        query = (
            f"100 * sum(container_memory_working_set_bytes{{{selector}}}) "
            f"/ sum(container_spec_memory_limit_bytes{{{selector}}})"
        )
        unit = "percent"
    else:
        query, unit = f"sum({sources[metric]}{{{selector}}}) / {MEBIBYTE}", "MiB"
    result = prometheus(
        query, f"container_memory_{metric}", descriptions[metric], unit, since, until, step, instant
    )
    result["scope"] = {"name": selected_scope, "container": selected_container}
    return result


@app.get("/tools/metrics/jvm")
def jvm(
    since: str | None = None,
    until: str | None = None,
    step: str = "15s",
    instant: bool = False,
    scope: str | None = None,
    job: str | None = None,
    metric: str = Query(
        "heap_percent",
        pattern="^(heap_used|heap_max|heap_percent|non_heap_used|gc_pause_rate|threads)$",
    ),
) -> dict[str, Any]:
    selected_scope, _, _ = scope_matchers(scope)
    selected_job = job or CFG.app_job
    base = match("job", selected_job) if selected_job else ""
    heap, nonheap = join(base, 'area="heap"'), join(base, 'area="nonheap"')
    queries = {
        "heap_used": (f"sum(jvm_memory_used_bytes{{{heap}}}) / {MEBIBYTE}", "MiB"),
        "heap_max": (f"sum(jvm_memory_max_bytes{{{heap}}}) / {MEBIBYTE}", "MiB"),
        "heap_percent": (
            f"100 * sum(jvm_memory_used_bytes{{{heap}}}) / "
            f"sum(jvm_memory_max_bytes{{{heap}}})",
            "percent",
        ),
        "non_heap_used": (
            f"sum(jvm_memory_used_bytes{{{nonheap}}}) / {MEBIBYTE}",
            "MiB",
        ),
        "gc_pause_rate": (f"sum(rate(jvm_gc_pause_seconds_sum{{{base}}}[5m]))", "seconds/second"),
        "threads": (f"sum(jvm_threads_live_threads{{{base}}})", "threads"),
    }
    descriptions = {
        "heap_used": "Heap memory currently used by the Fineract JVM in MiB.",
        "heap_max": "Maximum heap memory available to the Fineract JVM in MiB.",
        "heap_percent": "Percentage of maximum Fineract JVM heap currently used.",
        "non_heap_used": "Non-heap memory currently used by the Fineract JVM in MiB.",
        "gc_pause_rate": "Garbage-collection pause seconds per wall-clock second.",
        "threads": "Live thread count in the Fineract JVM.",
    }
    query, unit = queries[metric]
    result = prometheus(
        query, f"jvm_{metric}", descriptions[metric], unit, since, until, step, instant
    )
    result["scope"] = {"name": selected_scope, "job": selected_job}
    return result


@app.get("/tools/metrics/database")
def database(
    since: str | None = None,
    until: str | None = None,
    step: str = "15s",
    instant: bool = False,
    scope: str | None = None,
    job: str | None = None,
    database_pattern: str = "fineract_.*",
    table: str = "m_calendar_instance",
    metric: str = Query(
        "availability",
        pattern="^(availability|connections|commits_rate|rollbacks_rate|database_size|seq_scans|index_scans|rows_seq_read|rows_index_fetched)$",
    ),
) -> dict[str, Any]:
    selected_scope, _, _ = scope_matchers(scope)
    selected_job = job or CFG.db_job
    base = match("job", selected_job) if selected_job else ""
    selected_db = join(base, match("datname", database_pattern, regex=True))
    selected_table = join(selected_db, match("relname", table))
    queries = {
        "availability": (f"max(pg_up{{{base}}})", "boolean"),
        "connections": (f"sum(pg_stat_database_numbackends{{{selected_db}}})", "connections"),
        "commits_rate": (
            f"sum(rate(pg_stat_database_xact_commit{{{selected_db}}}[5m]))",
            "transactions/second",
        ),
        "rollbacks_rate": (
            f"sum(rate(pg_stat_database_xact_rollback{{{selected_db}}}[5m]))",
            "transactions/second",
        ),
        "database_size": (
            f"sum(pg_database_size_bytes{{{selected_db}}}) / {MEBIBYTE}",
            "MiB",
        ),
        "seq_scans": (f"sum(pg_stat_user_tables_seq_scan{{{selected_table}}})", "scans"),
        "index_scans": (f"sum(pg_stat_user_tables_idx_scan{{{selected_table}}})", "scans"),
        "rows_seq_read": (f"sum(pg_stat_user_tables_seq_tup_read{{{selected_table}}})", "rows"),
        "rows_index_fetched": (
            f"sum(pg_stat_user_tables_idx_tup_fetch{{{selected_table}}})",
            "rows",
        ),
    }
    descriptions = {
        "availability": "Whether the PostgreSQL exporter can reach the database.",
        "connections": "Active PostgreSQL backends for matching Fineract databases.",
        "commits_rate": "Committed PostgreSQL transactions per second.",
        "rollbacks_rate": "Rolled-back PostgreSQL transactions per second.",
        "database_size": "Combined size of matching Fineract databases in MiB.",
        "seq_scans": "Sequential scans executed against the selected PostgreSQL table.",
        "index_scans": "Index scans executed against the selected PostgreSQL table.",
        "rows_seq_read": "Rows read by sequential scans of the selected PostgreSQL table.",
        "rows_index_fetched": "Rows fetched through index scans of the selected PostgreSQL table.",
    }
    query, unit = queries[metric]
    result = prometheus(
        query, f"postgresql_{metric}", descriptions[metric], unit, since, until, step, instant
    )
    result["scope"] = {
        "name": selected_scope,
        "job": selected_job,
        "database_pattern": database_pattern,
        "table": table,
    }
    return result


def database_connection() -> Any:
    if psycopg is None:
        raise HTTPException(503, "PostgreSQL metadata support is not installed.")
    try:
        return psycopg.connect(
            host=CFG.database_host,
            port=CFG.database_port,
            dbname=CFG.database_name,
            user=CFG.database_user,
            password=CFG.database_password,
            connect_timeout=5,
            autocommit=True,
            options="-c default_transaction_read_only=on -c statement_timeout=5000",
            row_factory=dict_row,
        )
    except Exception as exc:
        raise HTTPException(502, "PostgreSQL metadata connection is unavailable.") from exc


def catalog_rows(connection: Any, statement: str, parameters: tuple[Any, ...]) -> list[dict[str, Any]]:
    try:
        with connection.cursor() as cursor:
            cursor.execute(statement, parameters)
            return list(cursor.fetchall())
    except Exception as exc:
        raise HTTPException(502, "PostgreSQL catalog query failed.") from exc


@app.get("/tools/database/tables/{table}")
def database_table_detail(table: str, schema: str = "public") -> dict[str, Any]:
    """Return bounded, read-only PostgreSQL catalog metadata for one table."""
    if not DATABASE_IDENTIFIER_RE.fullmatch(schema) or not DATABASE_IDENTIFIER_RE.fullmatch(table):
        raise HTTPException(422, "Schema and table must be ordinary PostgreSQL identifiers.")
    allowed_schemas = {item.strip() for item in CFG.database_schemas.split(",") if item.strip()}
    if schema not in allowed_schemas:
        raise HTTPException(403, f"Schema '{schema}' is not enabled for metadata inspection.")

    connection = database_connection()
    try:
        identity = catalog_rows(
            connection,
            """
            SELECT n.nspname AS schema_name,
                   c.relname AS table_name,
                   CASE c.relkind
                     WHEN 'r' THEN 'BASE TABLE'
                     WHEN 'p' THEN 'PARTITIONED TABLE'
                     WHEN 'v' THEN 'VIEW'
                     WHEN 'm' THEN 'MATERIALIZED VIEW'
                     WHEN 'f' THEN 'FOREIGN TABLE'
                   END AS table_type
              FROM pg_catalog.pg_class c
              JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = %s AND c.relname = %s
               AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
            """,
            (schema, table),
        )
        if not identity:
            raise HTTPException(404, f"Table '{schema}.{table}' does not exist.")

        columns = catalog_rows(
            connection,
            """
            SELECT a.attname AS name,
                   a.attnum AS ordinal_position,
                   pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
                   NOT a.attnotnull AS nullable,
                   pg_catalog.pg_get_expr(d.adbin, d.adrelid) AS default_value
              FROM pg_catalog.pg_attribute a
              JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
              JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
              LEFT JOIN pg_catalog.pg_attrdef d
                     ON d.adrelid = a.attrelid AND d.adnum = a.attnum
             WHERE n.nspname = %s AND c.relname = %s
               AND a.attnum > 0 AND NOT a.attisdropped
             ORDER BY a.attnum
            """,
            (schema, table),
        )
        indexes = catalog_rows(
            connection,
            """
            SELECT index_class.relname AS index_name,
                   index_data.indisunique AS unique,
                   index_data.indisprimary AS primary_key,
                   access_method.amname AS method,
                   index_data.indisvalid AS valid,
                   index_data.indisready AS ready,
                   ARRAY(
                     SELECT pg_catalog.pg_get_indexdef(index_data.indexrelid, position, true)
                       FROM generate_series(1, index_data.indnkeyatts) AS position
                      ORDER BY position
                   ) AS columns,
                   pg_catalog.pg_get_expr(index_data.indpred, index_data.indrelid) AS predicate,
                   pg_catalog.pg_get_indexdef(index_data.indexrelid) AS definition
              FROM pg_catalog.pg_index index_data
              JOIN pg_catalog.pg_class table_class ON table_class.oid = index_data.indrelid
              JOIN pg_catalog.pg_namespace n ON n.oid = table_class.relnamespace
              JOIN pg_catalog.pg_class index_class ON index_class.oid = index_data.indexrelid
              JOIN pg_catalog.pg_am access_method ON access_method.oid = index_class.relam
             WHERE n.nspname = %s AND table_class.relname = %s
             ORDER BY index_data.indisprimary DESC, index_class.relname
            """,
            (schema, table),
        )
        constraints = catalog_rows(
            connection,
            """
            SELECT constraint_data.conname AS name,
                   CASE constraint_data.contype
                     WHEN 'p' THEN 'PRIMARY KEY'
                     WHEN 'f' THEN 'FOREIGN KEY'
                     WHEN 'u' THEN 'UNIQUE'
                     WHEN 'c' THEN 'CHECK'
                     WHEN 'x' THEN 'EXCLUSION'
                     WHEN 'n' THEN 'NOT NULL'
                   END AS type,
                   pg_catalog.pg_get_constraintdef(constraint_data.oid, true) AS definition
              FROM pg_catalog.pg_constraint constraint_data
              JOIN pg_catalog.pg_class c ON c.oid = constraint_data.conrelid
              JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = %s AND c.relname = %s
             ORDER BY constraint_data.contype, constraint_data.conname
            """,
            (schema, table),
        )
        statistics = catalog_rows(
            connection,
            """
            SELECT c.reltuples::bigint AS estimated_rows,
                   COALESCE(stats.n_live_tup, 0) AS live_rows,
                   COALESCE(stats.n_dead_tup, 0) AS dead_rows,
                   COALESCE(stats.seq_scan, 0) AS sequential_scans,
                   COALESCE(stats.seq_tup_read, 0) AS sequential_rows_read,
                   COALESCE(stats.idx_scan, 0) AS index_scans,
                   COALESCE(stats.idx_tup_fetch, 0) AS index_rows_fetched,
                   pg_catalog.pg_relation_size(c.oid) AS table_size_bytes,
                   pg_catalog.pg_indexes_size(c.oid) AS indexes_size_bytes,
                   pg_catalog.pg_total_relation_size(c.oid) AS total_size_bytes,
                   round(pg_catalog.pg_relation_size(c.oid)::numeric / 1048576, 3) AS table_size_mib,
                   round(pg_catalog.pg_indexes_size(c.oid)::numeric / 1048576, 3) AS indexes_size_mib,
                   round(pg_catalog.pg_total_relation_size(c.oid)::numeric / 1048576, 3) AS total_size_mib,
                   stats.last_analyze,
                   stats.last_autoanalyze,
                   stats.last_vacuum,
                   stats.last_autovacuum
              FROM pg_catalog.pg_class c
              JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
              LEFT JOIN pg_catalog.pg_stat_user_tables stats ON stats.relid = c.oid
             WHERE n.nspname = %s AND c.relname = %s
            """,
            (schema, table),
        )
    finally:
        connection.close()

    return {
        "description": "Read-only PostgreSQL table definition, indexes, constraints, and statistics.",
        "table": identity[0],
        "columns": columns,
        "indexes": indexes,
        "constraints": constraints,
        "statistics": statistics[0] if statistics else {},
    }


def loki_results(raw: Any) -> list[dict[str, Any]]:
    if raw.get("status") != "success":
        raise HTTPException(502, raw.get("error", "Loki query failed."))
    records = []
    for stream in raw.get("data", {}).get("result", []):
        labels = stream.get("stream", {})
        for nanoseconds, message in stream.get("values", []):
            trace = re.search(r"\b[0-9a-fA-F]{32}\b", message)
            span = re.search(r"\b[0-9a-fA-F]{16}\b", message)
            level = re.search(r"\b(ERROR|WARN|WARNING|INFO|DEBUG|TRACE)\b", message)
            records.append(
                {
                    "timestamp": local_time(
                        datetime.fromtimestamp(int(nanoseconds) / 1_000_000_000, timezone.utc)
                    ),
                    "level": level.group(1) if level else labels.get("level"),
                    "trace_id": trace.group(0) if trace else None,
                    "span_id": span.group(0) if span else None,
                    "message": message,
                    "labels": labels,
                }
            )
    return records


@app.get("/tools/logs")
def logs(
    since: str | None = None,
    until: str | None = None,
    scope: str | None = None,
    container: str | None = None,
    level: str | None = Query(None, pattern="^(ERROR|WARN|WARNING|INFO|DEBUG|TRACE)$"),
    contains: str | None = None,
    trace_id: str | None = None,
    correlation_id: str | None = None,
    direction: str = Query("backward", pattern="^(backward|forward)$"),
    limit: int = Query(200, ge=1, le=1000),
) -> dict[str, Any]:
    selected_scope, _, loki_scope = scope_matchers(scope)
    selected_container = container or CFG.container
    container_part = (
        match(CFG.loki_container_label, selected_container)
        if CFG.loki_container_label and selected_container
        else ""
    )
    selector = join(loki_scope, container_part)
    if not selector:
        raise HTTPException(500, "Configure a Loki scope or container label.")
    query = "{" + selector + "}"
    if level:
        level_pattern = r"\b" + level + r"\b"
        query += f" |~ {quoted(level_pattern)}"
    if contains:
        query += f" |= {quoted(contains)}"
    if trace_id:
        if not TRACE_ID_RE.fullmatch(trace_id):
            raise HTTPException(422, "Trace ID must be hexadecimal.")
        query += f" |= {quoted(trace_id.lower())}"
    if correlation_id:
        if not CORRELATION_ID_RE.fullmatch(correlation_id):
            raise HTTPException(422, "Correlation ID contains unsupported characters or is too long.")
        query += f" |= {quoted(correlation_id)}"
    start, end = time_window(since, until)
    raw = backend_json(
        CFG.loki,
        "/loki/api/v1/query_range",
        {
            "query": query,
            "start": int(start.timestamp() * 1_000_000_000),
            "end": int(end.timestamp() * 1_000_000_000),
            "direction": direction,
            "limit": limit,
        },
    )
    records = loki_results(raw)
    records.sort(key=lambda item: item["timestamp"], reverse=direction == "backward")
    return {
        "description": "Application log records matching the requested filters.",
        "scope": {"name": selected_scope, "container": selected_container},
        "start": local_time(start),
        "end": local_time(end),
        "filters": {
            "level": level,
            "contains": contains,
            "trace_id": trace_id,
            "correlation_id": correlation_id,
            "direction": direction,
        },
        "count": len(records[:limit]),
        "results": records[:limit],
    }


def trace_search_result(raw: Any) -> list[dict[str, Any]]:
    records = []
    for trace in raw.get("traces", []):
        trace_id = trace.get("traceID")
        if trace_id and TRACE_ID_RE.fullmatch(str(trace_id)):
            trace_id = str(trace_id).lower().zfill(32)
        raw_duration = finite(trace.get("durationMs"))
        duration_ms = raw_duration
        if duration_ms is None:
            nanoseconds = finite(trace.get("durationNano"))
            duration_ms = nanoseconds / 1_000_000 if nanoseconds is not None else None
        epoch = trace.get("startTimeUnixNano")
        records.append(
            {
                "trace_id": trace_id,
                "root_service": trace.get("rootServiceName"),
                "root_operation": trace.get("rootTraceName"),
                "start_time": (
                    local_time(datetime.fromtimestamp(int(epoch) / 1_000_000_000, timezone.utc))
                    if epoch
                    else None
                ),
                "duration_ms": duration_ms,
                "matched_span_count": finite(trace.get("spanSet", {}).get("matched")),
            }
        )
    return sorted(records, key=lambda item: item["start_time"] or "", reverse=True)


@app.get("/tools/traces/search")
def traces(
    since: str | None = None,
    until: str | None = None,
    service: str | None = None,
    status: str = Query("any", pattern="^(any|error|ok|unset)$"),
    http_status: int | None = Query(None, ge=100, le=599),
    http_method: str | None = Query(None, pattern="^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)$"),
    route: str | None = None,
    correlation_id: str | None = None,
    scope: str | None = None,
    include_span_status: bool = False,
    limit: int = Query(100, ge=1, le=1000),
) -> dict[str, Any]:
    selected_service = service or CFG.service
    expressions = [f"resource.service.name = {quoted(selected_service)}"] if selected_service else []
    if status != "any":
        expressions.append(f"status = {status}")
    if http_status:
        expressions.append(f"span.http.response.status_code = {http_status}")
    if http_method:
        expressions.append(f"span.http.request.method = {quoted(http_method)}")
    if route:
        expressions.append(f"span.http.route = {quoted(route)}")
    if correlation_id:
        if not CORRELATION_ID_RE.fullmatch(correlation_id):
            raise HTTPException(422, "Correlation ID contains unsupported characters or is too long.")
        expressions.append(f"span.replay.correlation_id = {quoted(correlation_id)}")
    traceql = "{ " + " && ".join(expressions or ["true"]) + " }"
    start, end = time_window(since, until)
    raw = backend_json(
        CFG.tempo,
        "/api/search",
        {"q": traceql, "start": int(start.timestamp()), "end": int(end.timestamp()), "limit": limit},
    )
    records = trace_search_result(raw)
    linked_logs = []
    if correlation_id:
        log_result = logs(
            since=local_time(start),
            until=local_time(end),
            scope=scope,
            container=None,
            level=None,
            contains=None,
            trace_id=None,
            correlation_id=correlation_id,
            direction="forward",
            limit=1000,
        )
        linked_logs = log_result["results"]
        logs_by_trace: dict[str, list[dict[str, Any]]] = {}
        for record in linked_logs:
            if record.get("trace_id"):
                logs_by_trace.setdefault(record["trace_id"].lower(), []).append(record)
        # A correlation ID can match hundreds of initialization and scenario
        # requests. Fetching every full trace here creates an N+1 Tempo query
        # and can exceed the API timeout. Full span status remains available
        # from /tools/traces/{trace_id}; callers may opt into bounded status
        # enrichment for the first 20 search results.
        for index, record in enumerate(records):
            record["linked_logs"] = logs_by_trace.get(record["trace_id"].lower(), [])
            record["span_status"] = None
            if include_span_status and index < 20:
                detail = trace(record["trace_id"])
                root_span = detail.get("root_span") or {}
                record["span_status"] = root_span.get("status")
    return {
        "description": (
            "Distributed traces exactly matched by replay correlation ID."
            if correlation_id
            else "Distributed traces matching the requested service and HTTP filters."
        ),
        "scope": {"service": selected_service},
        "start": local_time(start),
        "end": local_time(end),
        "filters": {
            "status": status,
            "http_status": http_status,
            "http_method": http_method,
            "route": route,
            "correlation_id": correlation_id,
            "include_span_status": include_span_status,
        },
        "count": len(records),
        "results": records,
        "linked_logs": linked_logs if correlation_id else [],
    }


def attributes(values: list[dict[str, Any]]) -> dict[str, Any]:
    result = {}
    for attribute in values:
        value = attribute.get("value", {})
        result[attribute.get("key", "")] = next(
            (
                value[key]
                for key in (
                    "stringValue",
                    "intValue",
                    "doubleValue",
                    "boolValue",
                    "bytesValue",
                    "arrayValue",
                    "kvlistValue",
                )
                if key in value
            ),
            None,
        )
    return result


def events(values: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "name": event.get("name"),
            "timestamp": (
                local_time(
                    datetime.fromtimestamp(
                        int(event["timeUnixNano"]) / 1_000_000_000,
                        timezone.utc,
                    )
                )
                if event.get("timeUnixNano")
                else None
            ),
            "attributes": attributes(event.get("attributes", [])),
        }
        for event in values
    ]


@app.get("/tools/traces/{trace_id}")
def trace(trace_id: str) -> dict[str, Any]:
    if not TRACE_ID_RE.fullmatch(trace_id):
        raise HTTPException(422, "Trace ID must be 16 to 32 hexadecimal characters.")
    raw = backend_json(CFG.tempo, f"/api/traces/{trace_id.lower()}")
    spans = []
    for batch in raw.get("batches", raw.get("resourceSpans", [])):
        service = attributes(batch.get("resource", {}).get("attributes", [])).get("service.name")
        groups = batch.get("scopeSpans", batch.get("instrumentationLibrarySpans", []))
        for group in groups:
            for item in group.get("spans", []):
                start_ns = int(item.get("startTimeUnixNano", 0))
                end_ns = int(item.get("endTimeUnixNano", start_ns))
                spans.append(
                    {
                        "span_id": item.get("spanId"),
                        "parent_span_id": item.get("parentSpanId") or None,
                        "service": service,
                        "name": item.get("name"),
                        "start_time": (
                            local_time(
                                datetime.fromtimestamp(start_ns / 1_000_000_000, timezone.utc)
                            )
                            if start_ns
                            else None
                        ),
                        "duration_ms": (end_ns - start_ns) / 1_000_000,
                        "status": item.get("status", {}),
                        "attributes": attributes(item.get("attributes", [])),
                        "events": events(item.get("events", [])),
                    }
                )
    spans.sort(key=lambda item: item["start_time"] or "")
    root = next((item for item in spans if not item["parent_span_id"]), spans[0] if spans else None)
    return {
        "description": "Complete distributed trace with root and child spans.",
        "trace_id": trace_id.lower(),
        "root_span": root,
        "span_count": len(spans),
        "spans": spans,
    }


@app.get("/tools/traces/{trace_id}/source")
def trace_source(
    trace_id: str,
    symbol_prefix: list[str] | None = Query(None),
) -> dict[str, Any]:
    prefixes = list(dict.fromkeys(symbol_prefix or []))
    if len(prefixes) > 20:
        raise HTTPException(422, "At most 20 symbol_prefix values are allowed.")
    if any(not SYMBOL_PREFIX_RE.fullmatch(prefix) for prefix in prefixes):
        raise HTTPException(
            422,
            "Each symbol_prefix must contain 1 to 256 non-whitespace characters.",
        )

    detail = trace(trace_id)
    exception_events = [
        event["attributes"]
        for span in detail["spans"]
        for event in span.get("events", [])
        if event.get("name") == "exception"
    ]
    frames = []
    exception_records = []
    for exception_event in exception_events:
        exception_frames = []
        for line in exception_event.get("exception.stacktrace", "").splitlines():
            match_result = JAVA_FRAME_RE.match(line)
            if match_result:
                frame = match_result.groupdict()
                if prefixes and not any(
                    frame["symbol"].startswith(prefix) for prefix in prefixes
                ):
                    continue
                frame["line"] = int(frame["line"])
                if frame not in exception_frames:
                    exception_frames.append(frame)
                if frame not in frames:
                    frames.append(frame)
        if exception_frames:
            exception_records.append(
                {
                    "type": exception_event.get("exception.type"),
                    "message": exception_event.get("exception.message"),
                    "likely_origin": exception_frames[0],
                    "application_frames": exception_frames,
                }
            )

    first_event = exception_events[0] if exception_events else {}
    first_record = exception_records[0] if exception_records else None
    return {
        "description": (
            "Java source frames extracted from the trace exception without a package-prefix restriction."
            if not prefixes
            else "Java source frames extracted from the trace exception and filtered by symbol prefix."
        ),
        "trace_id": trace_id.lower(),
        "symbol_prefixes": prefixes,
        "exception": {
            "type": (
                first_record.get("type")
                if first_record
                else first_event.get("exception.type")
            ),
            "message": (
                first_record.get("message")
                if first_record
                else first_event.get("exception.message")
            ),
        },
        "likely_origin": first_record.get("likely_origin") if first_record else None,
        "application_frames": frames,
        "exception_count": len(exception_records),
        "exceptions": exception_records,
    }


@app.get("/tools/incidents/latest")
def incidents(
    since: str | None = None,
    until: str | None = None,
    service: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    window: str = "5m",
) -> dict[str, Any]:
    start, end = time_window(since, until, "2h")
    search = traces(
        since=local_time(start),
        until=local_time(end),
        service=service,
        status="any",
        http_status=500,
        http_method=None,
        route=None,
        correlation_id=None,
        scope=None,
        limit=limit,
    )
    padding = duration(window)
    results = []
    for item in search["results"]:
        detected = timestamp(item["start_time"]) if item.get("start_time") else end
        trace_id = item.get("trace_id")
        before, after = local_time(detected - padding), local_time(detected + padding)
        results.append(
            {
                "incident_id": f"trace-{trace_id[:12]}" if trace_id else None,
                "detected_at": item.get("start_time"),
                "severity": "error",
                "summary": f"{item.get('root_operation') or 'Request'} returned HTTP 500",
                "trace_id": trace_id,
                "root_service": item.get("root_service"),
                "duration_ms": item.get("duration_ms"),
                "evidence": {
                    "logs": f"/tools/logs?trace_id={trace_id}&since={urllib.parse.quote(before)}&until={urllib.parse.quote(after)}",
                    "trace": f"/tools/traces/{trace_id}",
                    "cpu": f"/tools/metrics/cpu?since={urllib.parse.quote(before)}&until={urllib.parse.quote(after)}",
                    "jvm": f"/tools/metrics/jvm?since={urllib.parse.quote(before)}&until={urllib.parse.quote(after)}",
                    "database": f"/tools/metrics/database?since={urllib.parse.quote(before)}&until={urllib.parse.quote(after)}",
                },
            }
        )
    return {
        "description": "Recent HTTP 500 incidents with correlated evidence links.",
        "start": local_time(start),
        "end": local_time(end),
        "count": len(results),
        "results": results,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "telemetry_api_server:app",
        host=os.getenv("TELEMETRY_API_HOST", "127.0.0.1"),
        port=int(os.getenv("TELEMETRY_API_PORT", "8787")),
        reload=False,
    )

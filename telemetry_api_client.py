#!/usr/bin/env python3
"""Command-line client for telemetry_api_server.py (standard library only)."""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple


DEFAULT_API = "http://127.0.0.1:8787"
SOURCE_ROOT = Path(os.getenv("FINERACT_SOURCE_ROOT", Path(__file__).resolve().parent)).resolve()

ALL_METRICS = {
    "cpu": {
        "endpoint": "/tools/metrics/cpu",
        "parameter": "unit",
        "values": ("percent", "cores"),
    },
    "memory": {
        "endpoint": "/tools/metrics/memory",
        "parameter": "metric",
        "values": ("working_set", "rss", "cache", "limit", "percent_of_limit"),
    },
    "jvm": {
        "endpoint": "/tools/metrics/jvm",
        "parameter": "metric",
        "values": (
            "heap_used",
            "heap_max",
            "heap_percent",
            "non_heap_used",
            "gc_pause_rate",
            "threads",
        ),
    },
    "database": {
        "endpoint": "/tools/metrics/database",
        "parameter": "metric",
        "values": (
            "availability",
            "connections",
            "commits_rate",
            "rollbacks_rate",
            "database_size",
            "seq_scans",
            "index_scans",
            "rows_seq_read",
            "rows_index_fetched",
        ),
    },
}


class ClientError(Exception):
    pass


class RowSelection(NamedTuple):
    start: int
    stop: int | None


DEFAULT_ROWS = RowSelection(0, 20)


def parse_rows(value: str) -> RowSelection:
    normalized = value.strip().lower()
    if normalized == "all":
        return RowSelection(0, None)
    if normalized.isdigit():
        count = int(normalized)
        if count < 1:
            raise argparse.ArgumentTypeError("row count must be greater than zero")
        return RowSelection(0, count)
    if ":" in normalized:
        first, separator, last = normalized.partition(":")
        if not separator or (first and not first.isdigit()) or (last and not last.isdigit()):
            raise argparse.ArgumentTypeError("use N, START:END, START:, :END, or all")
        start = int(first) if first else 1
        stop = int(last) if last else None
        if start < 1 or (stop is not None and stop < start):
            raise argparse.ArgumentTypeError(
                "row ranges are 1-based and END must be greater than or equal to START"
            )
        return RowSelection(start - 1, stop)
    raise argparse.ArgumentTypeError("use N, START:END, START:, :END, or all")


def select_rows(values: list[Any], selection: RowSelection) -> list[Any]:
    return values[selection.start : selection.stop]


def selection_note(selection: RowSelection, total: int, noun: str) -> str | None:
    first_index = min(selection.start, total)
    stop_index = total if selection.stop is None else min(selection.stop, total)
    shown = max(0, stop_index - first_index)
    if selection.start == 0 and selection.stop is None:
        return None
    first = selection.start + 1
    last = min(selection.stop or total, total)
    if shown == 0:
        return f"Showing 0 of {total} {noun}; requested rows start at {first}."
    if first == 1:
        return f"Showing {shown} of {total} {noun}." if shown < total else None
    return f"Showing rows {first}-{last} of {total} {noun}."


@lru_cache(maxsize=None)
def resolve_source_path(symbol: str, filename: str) -> str | None:
    """Resolve a Java stack frame to an absolute local source path when available."""
    stem = Path(filename).stem
    class_marker = f".{stem}"
    marker_index = symbol.find(class_marker)
    if marker_index >= 0:
        class_name = symbol[: marker_index + len(class_marker)]
        relative = Path(*class_name.split(".")).with_suffix(".java")
        pattern = f"*/src/*/java/{relative.as_posix()}"
        direct = next((path for path in SOURCE_ROOT.glob(pattern) if path.is_file()), None)
        if direct:
            return str(direct.resolve())

    for candidate in SOURCE_ROOT.rglob(filename):
        if candidate.is_file() and "src" in candidate.parts and "java" in candidate.parts:
            return str(candidate.resolve())
    return None


def display_source_path(value: str, full_path: bool) -> str:
    if full_path:
        return value
    parts = Path(value).parts
    if len(parts) <= 3:
        return value
    return str(Path(*parts[:3]) / "...")


def display_source_symbol(value: str, full_symbol: bool) -> str:
    if full_symbol:
        return value
    components = value.split(".")
    if len(components) <= 4:
        return value
    return f"{'.'.join(components[:3])}...{components[-1]}"


def enrich_source_paths(
    value: Any,
    full_path: bool = False,
    full_symbol: bool = False,
) -> Any:
    """Add local paths and format source-frame symbols in a response tree."""
    result = copy.deepcopy(value)
    if isinstance(result, list):
        return [enrich_source_paths(item, full_path, full_symbol) for item in result]
    if not isinstance(result, dict):
        return result

    if "symbol" in result and "file" in result and "line" in result:
        symbol = str(result["symbol"])
        resolved = resolve_source_path(symbol, str(result["file"]))
        result["path"] = display_source_path(resolved, full_path) if resolved else None
        result["symbol"] = display_source_symbol(symbol, full_symbol)
    for key, child in list(result.items()):
        if isinstance(child, (dict, list)):
            result[key] = enrich_source_paths(child, full_path, full_symbol)
    return result


def get_json(api_url: str, path: str, params: dict[str, Any] | None = None) -> Any:
    values = {key: value for key, value in (params or {}).items() if value is not None}
    url = api_url.rstrip("/") + path
    if values:
        url += "?" + urllib.parse.urlencode(values, doseq=True)
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        try:
            message = json.loads(detail).get("detail", detail)
        except json.JSONDecodeError:
            message = detail
        raise ClientError(f"HTTP {exc.code}: {message}") from exc
    except urllib.error.URLError as exc:
        raise ClientError(f"Cannot reach telemetry server: {exc.reason}") from exc


def text(value: Any, width: int = 120) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        rendered = f"{value:.6g}"
    elif isinstance(value, (dict, list)):
        rendered = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    else:
        rendered = str(value)
    rendered = " ".join(rendered.split())
    return rendered if len(rendered) <= width else rendered[: width - 3] + "..."


def table(headers: list[str], rows: list[list[Any]], markdown: bool) -> str:
    values = [[text(cell) for cell in row] for row in rows]
    if markdown:
        escape = lambda value: value.replace("\\", "\\\\").replace("|", "\\|")
        lines = [
            "| " + " | ".join(escape(header) for header in headers) + " |",
            "| " + " | ".join("---" for _ in headers) + " |",
        ]
        lines.extend("| " + " | ".join(escape(cell) for cell in row) + " |" for row in values)
        return "\n".join(lines)
    widths = [
        max([len(header)] + [len(row[index]) for row in values])
        for index, header in enumerate(headers)
    ]
    lines = [
        "  ".join(header.ljust(widths[index]) for index, header in enumerate(headers)),
        "  ".join("-" * width for width in widths),
    ]
    lines.extend(
        "  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row))
        for row in values
    )
    return "\n".join(lines)


def metric_summary(value: dict[str, Any]) -> list[Any]:
    points = [
        point
        for series in value.get("series", [])
        for point in series.get("points", [])
        if point.get("valid") and point.get("value") is not None
    ]
    samples = [point["value"] for point in points]
    return [
        value.get("metric"),
        value.get("unit"),
        len(points),
        min(samples) if samples else None,
        max(samples) if samples else None,
        samples[-1] if samples else None,
        points[-1].get("timestamp") if points else None,
    ]


def columns(results: list[dict[str, Any]]) -> list[str]:
    if not results:
        return []
    sample = results[0]
    if "message" in sample:
        return ["timestamp", "level", "trace_id", "message"]
    if "root_operation" in sample:
        return [
            "start_time",
            "trace_id",
            "root_service",
            "root_operation",
            "duration_ms",
            "span_status",
            "matched_span_count",
        ]
    if "summary" in sample:
        return ["detected_at", "severity", "trace_id", "summary"]
    if "name" in sample and "span_id" in sample:
        return ["start_time", "service", "name", "duration_ms", "span_id", "parent_span_id"]
    return list(sample)[:8]


def render_java_stacktraces(
    value: dict[str, Any],
    original_value: dict[str, Any],
    output_format: str,
    full_path: bool,
) -> str:
    stacktraces = []
    original_exceptions = original_value.get("exceptions", [])
    for index, exception in enumerate(value.get("exceptions", [])):
        exception_type = exception.get("type") or "UnknownException"
        exception_message = exception.get("message") or "-"
        stacktraces.append(f"{exception_type}: {exception_message}")
        frames = exception.get("application_frames", [])
        for frame in frames:
            filename = frame.get("path") if full_path and frame.get("path") else frame.get("file")
            stacktraces.append(
                f"    at {frame.get('symbol')}({filename}:{frame.get('line')})"
            )
        total_frames = len(
            original_exceptions[index].get("application_frames", [])
            if index < len(original_exceptions)
            else frames
        )
        if len(frames) < total_frames:
            stacktraces.append(f"Showing {len(frames)} of {total_frames} frames.")
        stacktraces.append("")

    if stacktraces:
        stacktraces.pop()
    else:
        stacktraces.append("No matching exception stack frames.")

    description = value.get("description", "Java exception source frames.")
    prefixes = value.get("symbol_prefixes", [])
    prefix_line = f"Symbol prefixes: {', '.join(prefixes)}" if prefixes else None
    body = "\n".join(stacktraces)
    if output_format == "markdown":
        heading = f"# {description}"
        filter_text = f"\n\n{prefix_line}" if prefix_line else ""
        return f"{heading}{filter_text}\n\n```text\n{body}\n```\n"

    lines = [description]
    if prefix_line:
        lines.append(prefix_line)
    lines.extend(("", body))
    return "\n".join(lines) + "\n"


def render(
    value: dict[str, Any],
    output_format: str,
    rows: RowSelection,
    full_path: bool = False,
    full_symbol: bool = False,
) -> str:
    value = enrich_source_paths(value, full_path, full_symbol)
    bounded = limited(value, rows)
    if output_format == "json":
        return json.dumps(bounded, indent=2, ensure_ascii=False) + "\n"
    if "exceptions" in bounded:
        return render_java_stacktraces(bounded, value, output_format, full_path)
    markdown = output_format == "markdown"
    lines = [("# " if markdown else "") + value.get("description", "Telemetry result")]
    metadata = [
        [key, value[key]]
        for key in (
            "metric",
            "unit",
            "start",
            "end",
            "at",
            "count",
            "span_count",
            "exception",
            "likely_origin",
        )
        if key in value
    ]
    if value.get("scope"):
        metadata.append(["scope", value["scope"]])
    if value.get("filters"):
        metadata.append(["filters", value["filters"]])
    if metadata:
        lines += ["", table(["Field", "Value"], metadata, markdown)]
    if "series" in value:
        lines += [
            "",
            "## Summary" if markdown else "SUMMARY",
            table(
                ["Metric", "Unit", "Points", "Minimum", "Maximum", "Latest", "Latest time"],
                [metric_summary(value)],
                markdown,
            ),
        ]
        include_labels = any(series.get("labels") for series in value.get("series", []))
        all_point_rows = [
            [point.get("timestamp"), point.get("value"), point.get("valid"), series.get("labels")]
            for series in value.get("series", [])
            for point in series.get("points", [])
        ]
        point_rows = select_rows(all_point_rows, rows)
        point_headers = ["Timestamp", "Value", "Valid", "Labels"]
        if not include_labels:
            point_rows = [row[:3] for row in point_rows]
            point_headers = point_headers[:3]
        lines += [
            "",
            "## Samples" if markdown else "SAMPLES",
            table(point_headers, point_rows, markdown)
            if point_rows
            else "No samples.",
        ]
        note = selection_note(rows, len(all_point_rows), "samples")
        if note:
            lines.append(f"\n{note}")
    result = bounded.get("results")
    if isinstance(result, list):
        all_results = value.get("results", [])
        selected = columns(all_results)
        lines += [
            "",
            "## Results" if markdown else "RESULTS",
            table(
                [name.replace("_", " ").title() for name in selected],
                [[item.get(name) for name in selected] for item in result],
                markdown,
            )
            if result
            else "No results.",
        ]
        note = selection_note(rows, len(all_results), "results")
        if note:
            lines.append(f"\n{note}")
    if "spans" in bounded:
        spans = bounded.get("spans", [])
        all_spans = value.get("spans", [])
        selected = columns(all_spans)
        lines += [
            "",
            "## Spans" if markdown else "SPANS",
            table(
                [name.replace("_", " ").title() for name in selected],
                [[item.get(name) for name in selected] for item in spans],
                markdown,
            )
            if spans
            else "No spans.",
        ]
        note = selection_note(rows, len(all_spans), "spans")
        if note:
            lines.append(f"\n{note}")
    if "application_frames" in bounded:
        frames = bounded.get("application_frames", [])
        all_frames = value.get("application_frames", [])
        lines += [
            "",
            "## Application frames" if markdown else "APPLICATION FRAMES",
            table(
                ["Symbol", "File", "Line", "Path"],
                [
                    [
                        frame.get("symbol"),
                        frame.get("file"),
                        frame.get("line"),
                        frame.get("path"),
                    ]
                    for frame in frames
                ],
                markdown,
            )
            if frames
            else "No application source frames.",
        ]
        note = selection_note(rows, len(all_frames), "source frames")
        if note:
            lines.append(f"\n{note}")
    return "\n".join(lines) + "\n"


def render_table_detail(
    value: dict[str, Any], output_format: str, rows: RowSelection
) -> str:
    bounded = copy.deepcopy(value)
    for key in ("columns", "indexes", "constraints"):
        bounded[key] = select_rows(value.get(key, []), rows)
    if output_format == "json":
        return json.dumps(bounded, indent=2, ensure_ascii=False) + "\n"

    markdown = output_format == "markdown"
    heading = "# " if markdown else ""
    lines = [heading + value.get("description", "PostgreSQL table detail.")]
    identity = value.get("table", {})
    lines += [
        "",
        "## Table" if markdown else "TABLE",
        table(
            ["Schema", "Name", "Type"],
            [[identity.get("schema_name"), identity.get("table_name"), identity.get("table_type")]],
            markdown,
        ),
        "",
        "## Statistics" if markdown else "STATISTICS",
        table(
            ["Statistic", "Value"],
            [[key.replace("_", " ").title(), item] for key, item in value.get("statistics", {}).items()],
            markdown,
        ),
    ]
    sections = (
        (
            "columns",
            ["Ordinal", "Name", "Data Type", "Nullable", "Default"],
            ("ordinal_position", "name", "data_type", "nullable", "default_value"),
        ),
        (
            "indexes",
            ["Name", "Unique", "Primary", "Method", "Valid", "Ready", "Columns (ordered)", "Predicate"],
            ("index_name", "unique", "primary_key", "method", "valid", "ready", "columns", "predicate"),
        ),
        (
            "constraints",
            ["Name", "Type", "Definition"],
            ("name", "type", "definition"),
        ),
    )
    for key, headers, fields in sections:
        all_items = value.get(key, [])
        items = bounded.get(key, [])
        lines += [
            "",
            f"## {key.title()}" if markdown else key.upper(),
            table(headers, [[item.get(field) for field in fields] for item in items], markdown)
            if items
            else f"No {key}.",
        ]
        note = selection_note(rows, len(all_items), key)
        if note:
            lines.append(f"\n{note}")
    return "\n".join(lines) + "\n"


def render_replay(
    value: dict[str, Any],
    output_format: str,
    rows: RowSelection,
    full_path: bool = False,
    full_symbol: bool = False,
) -> str:
    value = enrich_source_paths(value, full_path, full_symbol)
    bounded = limited(value, rows)
    if output_format == "json":
        return json.dumps(bounded, indent=2, ensure_ascii=False) + "\n"
    markdown = output_format == "markdown"
    lines = [("# " if markdown else "") + value["description"]]
    overview = [
        ["Scope", value["scope"]],
        ["Service", value["service"]],
        ["Correlation ID", value["correlation_id"]],
        ["Logs", value["logs"].get("count")],
        ["Traces", value["traces"].get("count")],
    ]
    lines += ["", table(["Field", "Value"], overview, markdown)]
    if value.get("warnings"):
        lines += ["", "## Warnings" if markdown else "WARNINGS"]
        lines.extend(f"- {warning}" for warning in value["warnings"])
    metrics = [
        [name] + metric_summary(metric)[1:]
        for name, metric in value.get("metrics", {}).items()
    ]
    lines += [
        "",
        "## Metrics" if markdown else "METRICS",
        table(
            ["Name", "Unit", "Points", "Minimum", "Maximum", "Latest", "Latest time"],
            metrics,
            markdown,
        ),
    ]
    for title in ("logs", "traces"):
        section = bounded[title]
        results = section.get("results", [])
        all_results = value[title].get("results", [])
        selected = columns(all_results)
        lines += [
            "",
            f"## {title.title()}" if markdown else title.upper(),
            table(
                [name.replace("_", " ").title() for name in selected],
                [[item.get(name) for name in selected] for item in results],
                markdown,
            )
            if results
            else f"No {title}.",
        ]
        note = selection_note(rows, len(all_results), title)
        if note:
            lines.append(f"\n{note}")
    return "\n".join(lines) + "\n"


def limited(value: Any, rows: RowSelection) -> Any:
    """Apply a row selection to record arrays, including nested JSON output."""
    result = copy.deepcopy(value)
    if not isinstance(result, dict):
        return result
    for series in result.get("series", []):
        series["points"] = select_rows(series.get("points", []), rows)
    for key in ("results", "spans", "application_frames"):
        if isinstance(result.get(key), list):
            result[key] = select_rows(result[key], rows)
    for key, child in list(result.items()):
        if isinstance(child, dict):
            result[key] = limited(child, rows)
        elif isinstance(child, list):
            result[key] = [limited(item, rows) for item in child]
    return result


def render_all(
    value: dict[str, Any],
    output_format: str,
    rows: RowSelection,
    full_path: bool = False,
    full_symbol: bool = False,
) -> str:
    original_value = value
    value = enrich_source_paths(value, full_path, full_symbol)
    bounded = limited(value, rows)
    if output_format == "json":
        return json.dumps(bounded, indent=2, ensure_ascii=False) + "\n"

    markdown = output_format == "markdown"
    lines = [("# " if markdown else "") + value["description"]]
    overview = [
        ["Scope", value.get("scope") or "server default"],
        ["Start", value.get("start") or "server default"],
        ["End", value.get("end") or "now"],
        ["Step", value.get("step")],
        ["Instant", value.get("instant")],
        ["Trace ID", value.get("trace_id")],
    ]
    lines += ["", table(["Field", "Value"], overview, markdown)]

    summary_rows = []
    for group, metrics in value.get("metrics", {}).items():
        for name, metric in metrics.items():
            if "error" in metric:
                summary_rows.append([group, name, "-", 0, None, None, None, metric["error"]])
            else:
                summary = metric_summary(metric)
                summary_rows.append(
                    [group, name, summary[1], summary[2], summary[3], summary[4], summary[5], None]
                )
    lines += [
        "",
        "## Metric summary" if markdown else "METRIC SUMMARY",
        table(
            ["Group", "Name", "Unit", "Points", "Minimum", "Maximum", "Latest", "Error"],
            summary_rows,
            markdown,
        ),
    ]

    for group, metrics in bounded.get("metrics", {}).items():
        for name, metric in metrics.items():
            if "error" in metric:
                continue
            sample_rows = [
                [point.get("timestamp"), point.get("value"), point.get("valid"), series.get("labels")]
                for series in metric.get("series", [])
                for point in series.get("points", [])
            ]
            title = f"{group}.{name}"
            lines += [
                "",
                f"### {title}" if markdown else title.upper(),
                table(["Timestamp", "Value", "Valid", "Labels"], sample_rows, markdown)
                if sample_rows
                else "No samples.",
            ]

    if bounded.get("trace"):
        lines += [
            "",
            "## Trace" if markdown else "TRACE",
            render(
                original_value["trace"],
                output_format,
                rows,
                full_path,
                full_symbol,
            ).rstrip(),
        ]
    if bounded.get("source"):
        lines += [
            "",
            "## Trace source" if markdown else "TRACE SOURCE",
            render(
                original_value["source"],
                output_format,
                rows,
                full_path,
                full_symbol,
            ).rstrip(),
        ]
    return "\n".join(lines) + "\n"


def write_output(content: str, destination: str | None) -> None:
    if destination:
        Path(destination).write_text(content, encoding="utf-8")
        print(f"Wrote {destination}", file=sys.stderr)
    else:
        print(content, end="")


def time_params(args: argparse.Namespace) -> dict[str, Any]:
    return {"since": args.since, "until": args.until}


def metric_params(args: argparse.Namespace) -> dict[str, Any]:
    return {
        **time_params(args),
        "step": args.step,
        "instant": str(args.instant).lower(),
        "scope": args.scope,
    }


def replay(api_url: str, args: argparse.Namespace) -> dict[str, Any]:
    window = time_params(args)
    scope = args.scope
    service = args.service or scope
    trace_response = get_json(
        api_url,
        "/tools/traces/search",
        {
            **window,
            "service": service,
            "scope": scope,
            "correlation_id": args.correlation_id,
            "status": "any",
            "limit": 1000,
        },
    )
    evidence = {
        "description": "Replay telemetry exactly correlated by the replay execution ID.",
        "scope": scope,
        "service": service,
        "correlation_id": args.correlation_id,
        "traces": trace_response,
        "logs": get_json(
            api_url,
            "/tools/logs",
            {
                **window,
                "scope": scope,
                "correlation_id": args.correlation_id,
                "limit": 1000,
            },
        ),
        "metrics": {
            "cpu": get_json(api_url, "/tools/metrics/cpu", {**window, "scope": scope}),
            "container_memory": get_json(
                api_url,
                "/tools/metrics/memory",
                {**window, "scope": scope, "metric": "working_set"},
            ),
            "jvm_heap": get_json(
                api_url,
                "/tools/metrics/jvm",
                {**window, "scope": scope, "metric": "heap_percent"},
            ),
            "database_availability": get_json(
                api_url,
                "/tools/metrics/database",
                {**window, "scope": scope, "metric": "availability"},
            ),
            "database_connections": get_json(
                api_url,
                "/tools/metrics/database",
                {**window, "scope": scope, "metric": "connections"},
            ),
        },
    }
    return evidence


def all_telemetry(api_url: str, args: argparse.Namespace) -> dict[str, Any]:
    get_json(api_url, "/healthz")
    common = metric_params(args)
    metrics: dict[str, dict[str, Any]] = {}
    for group, definition in ALL_METRICS.items():
        metrics[group] = {}
        for name in definition["values"]:
            try:
                metrics[group][name] = get_json(
                    api_url,
                    definition["endpoint"],
                    {**common, definition["parameter"]: name},
                )
            except ClientError as exc:
                metrics[group][name] = {"error": str(exc)}

    result = {
        "description": "All metric variants exposed by the Fineract telemetry API.",
        "scope": args.scope,
        "start": args.since,
        "end": args.until,
        "step": args.step,
        "instant": args.instant,
        "trace_id": args.trace_id,
        "metrics": metrics,
    }
    if args.trace_id:
        result["trace"] = get_json(api_url, f"/tools/traces/{args.trace_id}")
        result["source"] = get_json(
            api_url,
            f"/tools/traces/{args.trace_id}/source",
            {"symbol_prefix": args.symbol_prefix},
        )
    return result


def add_display(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API,
        help=f"telemetry FastAPI server base URL (default: {DEFAULT_API})",
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown", "table"),
        default="table",
        help="output encoding: aligned console table, Markdown tables, or JSON (default: table)",
    )
    parser.add_argument(
        "--output",
        metavar="FILE",
        help="write UTF-8 output to FILE instead of standard output",
    )
    parser.add_argument(
        "--rows",
        type=parse_rows,
        metavar="N|START:END|all",
        help=(
            "records to display: first N, a 1-based inclusive range such as 21:40, "
            "an open range such as 21:, or all returned records (default: first 20)"
        ),
    )
    parser.add_argument(
        "--full_path",
        "--full-path",
        dest="full_path",
        action="store_true",
        help="show complete absolute Java source paths instead of the default three-component form",
    )
    parser.add_argument(
        "--full_symbol",
        "--full-symbol",
        dest="full_symbol",
        action="store_true",
        help="show complete Java symbols instead of retaining only their first three and final components",
    )


def add_time(parser: argparse.ArgumentParser, default_since: str | None = None) -> None:
    parser.add_argument(
        "--since",
        default=default_since,
        metavar="DURATION|TIMESTAMP",
        help=(
            "query start as a duration before now (15m, 1h, 2d) or an RFC 3339 timestamp; "
            + (f"default: {default_since}" if default_since else "the server chooses its default")
        ),
    )
    parser.add_argument(
        "--until",
        metavar="DURATION|TIMESTAMP",
        help="query end as a duration before now (5m, 1h) or an RFC 3339 timestamp (default: now)",
    )


def add_metric(parser: argparse.ArgumentParser) -> None:
    add_time(parser)
    parser.add_argument(
        "--step",
        default="15s",
        metavar="DURATION",
        help="Prometheus range-query sampling interval, for example 15s or 1m (default: 15s)",
    )
    parser.add_argument(
        "--instant",
        action="store_true",
        help="request one Prometheus value at the end time instead of a time series",
    )
    parser.add_argument(
        "--scope",
        help="deployment scope or Kubernetes namespace; omit to use the server-configured default",
    )


def add_symbol_prefix(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--symbol-prefix",
        "--symbol_prefix",
        dest="symbol_prefix",
        action="append",
        metavar="PREFIX",
        help=(
            "include symbols beginning with this literal prefix; repeat to allow multiple prefixes "
            "and omit for no symbol restriction"
        ),
    )


def add_command(
    commands: argparse._SubParsersAction,
    name: str,
    summary: str,
    description: str,
    examples: tuple[str, ...],
) -> argparse.ArgumentParser:
    return commands.add_parser(
        name,
        help=summary,
        description=description,
        epilog="Examples:\n  " + "\n  ".join(examples),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        description="Query Fineract metrics, logs, traces, incidents, and replay evidence.",
        epilog=(
            "Use 'telemetry_api_client.py COMMAND --help' for command-specific options and examples.\n\n"
            "Examples:\n"
            "  python telemetry_api_client.py cpu --since 15m\n"
            "  python telemetry_api_client.py traces --since 1h --http-status 500 --rows all\n"
            "  python telemetry_api_client.py all --since 15m --rows 1:50"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = root.add_subparsers(
        dest="command",
        required=True,
        title="subcommands",
        metavar="COMMAND",
    )

    cpu = add_command(
        commands,
        "cpu",
        "query Fineract container CPU usage",
        "Query container CPU consumption as CPU cores or as a percentage of the configured CPU limit.",
        (
            "python telemetry_api_client.py cpu --since 15m",
            "python telemetry_api_client.py cpu --since 1h --unit cores --rows all",
        ),
    )
    add_display(cpu)
    add_metric(cpu)
    cpu.add_argument(
        "--unit",
        choices=("percent", "cores"),
        default="percent",
        help="report CPU-limit percentage or consumed CPU cores (default: percent)",
    )
    cpu.add_argument(
        "--container",
        help="container name to select; omit to use the server-configured Fineract container",
    )

    memory = add_command(
        commands,
        "memory",
        "query Fineract container memory",
        """Query one container-memory measurement.

Metrics:
  working_set      actively used memory in MiB
  rss              resident anonymous and swap-backed memory in MiB
  cache            filesystem cache in MiB
  limit            configured container memory limit in MiB
  percent_of_limit working set as a percentage of the limit""",
        (
            "python telemetry_api_client.py memory --since 15m",
            "python telemetry_api_client.py memory --metric percent_of_limit --since 1h --rows 1:40",
        ),
    )
    add_display(memory)
    add_metric(memory)
    memory.add_argument(
        "--metric",
        choices=("working_set", "rss", "cache", "limit", "percent_of_limit"),
        default="working_set",
        help="container-memory measurement to query (default: working_set)",
    )
    memory.add_argument(
        "--container",
        help="container name to select; omit to use the server-configured Fineract container",
    )

    jvm = add_command(
        commands,
        "jvm",
        "query Fineract JVM measurements",
        """Query one JVM measurement exported by Fineract.

Metrics:
  heap_used     currently used heap in MiB
  heap_max      maximum heap in MiB
  heap_percent  used heap as a percentage of maximum
  non_heap_used currently used non-heap memory in MiB
  gc_pause_rate garbage-collection pause seconds per second
  threads       live JVM thread count""",
        (
            "python telemetry_api_client.py jvm --since 15m",
            "python telemetry_api_client.py jvm --metric gc_pause_rate --since 1h --rows all",
        ),
    )
    add_display(jvm)
    add_metric(jvm)
    jvm.add_argument(
        "--metric",
        choices=("heap_used", "heap_max", "heap_percent", "non_heap_used", "gc_pause_rate", "threads"),
        default="heap_percent",
        help="JVM measurement to query (default: heap_percent)",
    )
    jvm.add_argument(
        "--job",
        help="Prometheus job label to select; omit to use the server-configured Fineract job",
    )

    database = add_command(
        commands,
        "database",
        "query PostgreSQL measurements",
        """Query one PostgreSQL exporter measurement.

Metrics:
  availability   whether the exporter can reach PostgreSQL
  connections    active database backends
  commits_rate   committed transactions per second
  rollbacks_rate rolled-back transactions per second
  database_size  matching database size in MiB
  seq_scans      sequential scans of the selected table
  index_scans    index scans of the selected table
  rows_seq_read  rows read by sequential scans
  rows_index_fetched rows fetched through index scans""",
        (
            "python telemetry_api_client.py database --since 15m",
            "python telemetry_api_client.py database --metric connections --since 1h --rows all",
        ),
    )
    add_display(database)
    add_metric(database)
    database.add_argument(
        "--metric",
        choices=(
            "availability",
            "connections",
            "commits_rate",
            "rollbacks_rate",
            "database_size",
            "seq_scans",
            "index_scans",
            "rows_seq_read",
            "rows_index_fetched",
        ),
        default="availability",
        help="PostgreSQL measurement to query (default: availability)",
    )
    database.add_argument(
        "--job",
        help="Prometheus job label to select; omit to use the configured PostgreSQL exporter job",
    )
    database.add_argument(
        "--database-pattern",
        default="fineract_.*",
        help="regular expression matched against PostgreSQL database names (default: fineract_.*)",
    )
    database.add_argument(
        "--table",
        default="m_calendar_instance",
        help="table name used by table-scan metric variants (default: m_calendar_instance)",
    )

    table_detail = add_command(
        commands,
        "table-detail",
        "inspect one PostgreSQL table",
        "Show the read-only PostgreSQL catalog definition, ordered index columns, constraints, sizes, and scan statistics for one table.",
        (
            "python telemetry_api_client.py table-detail m_calendar_instance",
            "python telemetry_api_client.py table-detail m_calendar_instance --schema public --format json",
        ),
    )
    add_display(table_detail)
    table_detail.add_argument("table", help="PostgreSQL table name to inspect")
    table_detail.add_argument(
        "--schema",
        default="public",
        help="PostgreSQL schema name (default: public; must be allowed by the server)",
    )

    logs = add_command(
        commands,
        "logs",
        "search Fineract logs in Loki",
        "Search application log records by time, deployment scope, level, text, or trace ID.",
        (
            "python telemetry_api_client.py logs --since 15m --level ERROR --rows all",
            "python telemetry_api_client.py logs --trace-id TRACE_ID --since 1h --limit 1000 --rows 1:100",
        ),
    )
    add_display(logs)
    add_time(logs)
    logs.add_argument("--scope", help="deployment scope or Kubernetes namespace to select")
    logs.add_argument("--container", help="container name to select within the scope")
    logs.add_argument(
        "--level",
        choices=("ERROR", "WARN", "WARNING", "INFO", "DEBUG", "TRACE"),
        help="minimum exact textual log level to match",
    )
    logs.add_argument("--contains", metavar="TEXT", help="case-sensitive text that the log line must contain")
    logs.add_argument("--trace-id", help="return log lines containing this distributed trace ID")
    logs.add_argument(
        "--correlation-id",
        "--correlation_id",
        dest="correlation_id",
        help="return only logs from this replay execution correlation ID",
    )
    logs.add_argument(
        "--direction",
        choices=("backward", "forward"),
        default="backward",
        help="return newest records first (backward) or oldest first (forward); default: backward",
    )
    logs.add_argument(
        "--limit",
        type=int,
        default=200,
        help="maximum records requested from the API (default 200, maximum 1000)",
    )

    traces = add_command(
        commands,
        "traces",
        "search distributed traces in Tempo",
        "Search trace summaries by time, service, span status, HTTP response, method, or route.",
        (
            "python telemetry_api_client.py traces --since 15m --http-status 500 --rows all",
            "python telemetry_api_client.py traces --since 1h --service fineract-replay-unified --limit 1000 --rows 21:40",
        ),
    )
    add_display(traces)
    add_time(traces)
    traces.add_argument("--service", help="OpenTelemetry resource.service.name to match")
    traces.add_argument(
        "--status",
        choices=("any", "error", "ok", "unset"),
        default="any",
        help="span status to match (default: any)",
    )
    traces.add_argument("--http-status", type=int, help="HTTP response status code to match, for example 500")
    traces.add_argument(
        "--http-method",
        choices=("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"),
        help="HTTP request method to match",
    )
    traces.add_argument("--route", help="instrumented HTTP route to match exactly")
    traces.add_argument(
        "--correlation-id",
        "--correlation_id",
        dest="correlation_id",
        help="exactly match spans carrying this replay execution correlation ID",
    )
    traces.add_argument(
        "--scope",
        help="deployment scope used to retrieve logs linked to correlation-matched traces",
    )
    traces.add_argument(
        "--limit",
        type=int,
        default=100,
        help="maximum records requested from the API (default 100, maximum 1000)",
    )

    trace = add_command(
        commands,
        "trace",
        "fetch one complete trace by ID",
        "Fetch a trace directly from Tempo and show its root span and child spans. Time options do not apply.",
        ("python telemetry_api_client.py trace --rows all TRACE_ID",),
    )
    add_display(trace)
    trace.add_argument("trace_id", help="16-to-32-character hexadecimal Tempo trace ID")

    source = add_command(
        commands,
        "source",
        "extract Java source frames from a trace",
        """Extract exception type, message, likely origin, and all conventional Java stack frames from one trace.

There is no package-prefix restriction. A frame receives an absolute local path when its file can be
resolved below the client directory, or FINERACT_SOURCE_ROOT when that environment variable is set.
Table and Markdown formats use Java-native stack traces; JSON preserves structured exception groups.""",
        (
            "python telemetry_api_client.py source --rows all TRACE_ID",
            "python telemetry_api_client.py source --rows all --full_path TRACE_ID",
            "python telemetry_api_client.py source --rows all --full_symbol TRACE_ID",
            "python telemetry_api_client.py source --symbol-prefix org.apache.fineract --symbol_prefix org.springframework TRACE_ID",
        ),
    )
    add_display(source)
    source.add_argument("trace_id", help="16-to-32-character hexadecimal Tempo trace ID")
    add_symbol_prefix(source)

    incidents = add_command(
        commands,
        "incidents",
        "correlate recent HTTP 500 incidents",
        "Find HTTP 500 traces and summarize correlated evidence around each failure window.",
        (
            "python telemetry_api_client.py incidents --since 2h --rows all",
            "python telemetry_api_client.py incidents --service fineract-replay-unified --window 10m --limit 100",
        ),
    )
    add_display(incidents)
    add_time(incidents, "2h")
    incidents.add_argument("--service", help="OpenTelemetry service name to select")
    incidents.add_argument(
        "--limit",
        type=int,
        default=20,
        help="maximum records requested from the API (default 20, maximum 100)",
    )
    incidents.add_argument(
        "--window",
        default="5m",
        metavar="DURATION",
        help="evidence-correlation padding around each trace (default: 5m)",
    )

    replay_parser = add_command(
        commands,
        "replay",
        "collect one replay execution by correlation ID",
        "Collect exact traces and logs for one replay correlation ID, plus contextual infrastructure metrics. No trace ranking or guessing is performed.",
        (
            "python telemetry_api_client.py replay replay-UUID --scope fineract-replay-unified --since 30m --rows all",
            "python telemetry_api_client.py replay replay-UUID --scope fineract-replay-2665 --format markdown --output replay.md",
        ),
    )
    add_display(replay_parser)
    add_time(replay_parser, "2h")
    replay_parser.add_argument(
        "correlation_id",
        help="replay execution correlation ID printed by telemetry_replay_runner.ps1",
    )
    replay_parser.add_argument(
        "--scope",
        help="replay deployment scope or Kubernetes namespace; omit to use server defaults",
    )
    replay_parser.add_argument(
        "--service",
        help="OpenTelemetry service name when it differs from --scope (default: value of --scope)",
    )

    all_parser = add_command(
        commands,
        "all",
        "query every metric variant and optionally one trace",
        "Query all CPU, container-memory, JVM, and PostgreSQL metric variants. If TRACE_ID is supplied, include the complete trace and extracted source frames.",
        (
            "python telemetry_api_client.py all --since 15m --rows all",
            "python telemetry_api_client.py all --since 1h --rows 1:40 TRACE_ID",
            "python telemetry_api_client.py all --symbol-prefix org.apache.fineract TRACE_ID",
        ),
    )
    add_display(all_parser)
    add_metric(all_parser)
    add_symbol_prefix(all_parser)
    all_parser.add_argument(
        "trace_id",
        nargs="?",
        help="optional hexadecimal Tempo trace ID to include with extracted source frames",
    )
    return root


def main() -> int:
    args = parser().parse_args()
    rows = args.rows or DEFAULT_ROWS
    try:
        if args.command == "replay":
            value = replay(args.api_url, args)
            content = render_replay(
                value,
                args.format,
                rows,
                args.full_path,
                args.full_symbol,
            )
        elif args.command == "all":
            value = all_telemetry(args.api_url, args)
            content = render_all(
                value,
                args.format,
                rows,
                args.full_path,
                args.full_symbol,
            )
        elif args.command == "table-detail":
            value = get_json(
                args.api_url,
                f"/tools/database/tables/{urllib.parse.quote(args.table, safe='')}",
                {"schema": args.schema},
            )
            content = render_table_detail(value, args.format, rows)
        else:
            endpoints = {
                "cpu": "/tools/metrics/cpu",
                "memory": "/tools/metrics/memory",
                "jvm": "/tools/metrics/jvm",
                "database": "/tools/metrics/database",
                "logs": "/tools/logs",
                "traces": "/tools/traces/search",
                "incidents": "/tools/incidents/latest",
            }
            if args.command == "trace":
                value = get_json(args.api_url, f"/tools/traces/{args.trace_id}")
            elif args.command == "source":
                value = get_json(
                    args.api_url,
                    f"/tools/traces/{args.trace_id}/source",
                    {"symbol_prefix": args.symbol_prefix},
                )
            else:
                excluded = {
                    "command",
                    "api_url",
                    "format",
                    "output",
                    "rows",
                    "full_path",
                    "full_symbol",
                }
                params = {
                    key: value
                    for key, value in vars(args).items()
                    if key not in excluded and value is not None
                }
                value = get_json(args.api_url, endpoints[args.command], params)
            content = render(
                value,
                args.format,
                rows,
                args.full_path,
                args.full_symbol,
            )
        write_output(content, args.output)
        return 0
    except ClientError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

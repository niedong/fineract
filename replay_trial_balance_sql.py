#!/usr/bin/env python3
"""Exact historical FINERACT-1926 report-query selector for the replay lab."""

from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET


REPORT_NAME = "Trial Balance Summary Report with Asset Owner"
FIXTURE_PREFIX = "R1926-"
ROOT = Path(__file__).resolve().parent
REGRESSION_CHANGELOG = ROOT / "fineract-provider/src/main/resources/db/changelog/tenant/parts/0110_trial_balance_summary_with_asset_owner.xml"
FIXED_CHANGELOG = ROOT / "fineract-provider/src/main/resources/db/changelog/tenant/parts/0140_trial_balance_with_asset_transfer_update.xml"
BASELINE_CHANGELOG = ROOT / "fineract-provider/src/main/resources/db/changelog/tenant/parts/0237_trial_balance_summary_report_update_originator_inline_join.xml"


def _report_sql(changelog: Path, context: str | None = None) -> str:
    root = ET.parse(changelog).getroot()
    for change_set in root:
        if not change_set.tag.endswith("changeSet") or (context and change_set.attrib.get("context") != context):
            continue
        for column in change_set.iter():
            if column.tag.endswith("column") and column.attrib.get("name") == "report_sql":
                value = column.attrib.get("value") or column.text
                if value and value.strip():
                    return value.strip()
    raise RuntimeError(f"report_sql is absent from {changelog}")


def query_for_phase(phase: str) -> str:
    if phase == "regression":
        return _report_sql(REGRESSION_CHANGELOG)
    if phase == "fixed":
        return _report_sql(FIXED_CHANGELOG)
    raise ValueError("phase must be regression or fixed")


def _psql(statement: str, namespace: str, pod: str, container: str, database: str, username: str,
          capture_output: bool = False, dsn: str | None = None) -> str:
    if dsn:
        import psycopg

        with psycopg.connect(dsn, autocommit=True) as connection:
            with connection.cursor() as cursor:
                cursor.execute(statement)
                if capture_output and cursor.description:
                    return "\n".join(str(row[0]) for row in cursor.fetchall()) + "\n"
        return ""
    command = [
        "kubectl", "exec", "-i", "-n", namespace, pod, "-c", container, "--",
        "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", username, "-d", database,
    ]
    completed = subprocess.run(command, input=statement.encode("utf-8"), check=True,
                               stdout=subprocess.PIPE if capture_output else None)
    return completed.stdout.decode("utf-8", errors="replace") if completed.stdout else ""


def apply_phase(phase: str, namespace: str, pod: str, container: str, database: str, username: str,
                dsn: str | None = None) -> None:
    query = query_for_phase(phase)
    quoted_query = query.replace("'", "''")
    quoted_name = REPORT_NAME.replace("'", "''")
    statement = (
        "BEGIN;\n"
        f"UPDATE stretchy_report SET report_sql = '{quoted_query}' WHERE report_name = '{quoted_name}';\n"
        "SELECT report_name, length(report_sql) AS sql_length FROM stretchy_report "
        f"WHERE report_name = '{quoted_name}';\n"
        "COMMIT;\n"
    )
    _psql(statement, namespace, pod, container, database, username, dsn=dsn)


def explain_phase(phase: str, end_date: str, office_id: int, namespace: str, pod: str, container: str, database: str,
                  username: str, dsn: str | None = None) -> str:
    query = query_for_phase(phase).replace("${endDate}", end_date).replace("${officeId}", str(office_id))
    return _psql("EXPLAIN (ANALYZE, BUFFERS) " + query + ";\n", namespace, pod, container, database, username, True, dsn)


def prepare_fixture(rows: int, namespace: str, pod: str, container: str, database: str, username: str,
                    dsn: str | None = None) -> None:
    if rows <= 0 or rows > 200_000:
        raise ValueError("fixture rows must be between 1 and 200000")
    statement = f"""
DELETE FROM acc_gl_journal_entry WHERE transaction_id LIKE '{FIXTURE_PREFIX}%';
INSERT INTO acc_gl_journal_entry
    (account_id, office_id, currency_code, transaction_id, reversed, manual_entry, entry_date,
     type_enum, amount, entity_type_enum, entity_id, created_by, last_modified_by,
     is_running_balance_calculated, office_running_balance, organization_running_balance,
     created_on_utc, last_modified_on_utc, submitted_on_date)
SELECT CASE WHEN g % 2 = 0 THEN 2 ELSE 9 END, 1, 'USD', '{FIXTURE_PREFIX}' || g,
       false, false, CASE WHEN g % 2 = 0 THEN DATE '2022-06-30' ELSE DATE '2022-07-01' END,
       CASE WHEN g % 2 = 0 THEN 2 ELSE 1 END, 1.000000, 1,
       CASE WHEN g % 2 = 0 THEN 1 ELSE 2 END, 1, 1, false, 0, 0,
       clock_timestamp(), clock_timestamp(),
       CASE WHEN g % 2 = 0 THEN DATE '2022-06-30' ELSE DATE '2022-07-01' END
FROM generate_series(1, {rows}) AS g;
ANALYZE acc_gl_journal_entry;
SELECT count(*) AS fixture_rows FROM acc_gl_journal_entry WHERE transaction_id LIKE '{FIXTURE_PREFIX}%';
"""
    _psql(statement, namespace, pod, container, database, username, dsn=dsn)


def cleanup_fixture(namespace: str, pod: str, container: str, database: str, username: str,
                    dsn: str | None = None) -> None:
    statement = f"""
DELETE FROM acc_gl_journal_entry WHERE transaction_id LIKE '{FIXTURE_PREFIX}%';
ANALYZE acc_gl_journal_entry;
"""
    _psql(statement, namespace, pod, container, database, username, dsn=dsn)


def restore_baseline(namespace: str, pod: str, container: str, database: str, username: str,
                     dsn: str | None = None) -> None:
    query = _report_sql(BASELINE_CHANGELOG, "postgresql")
    quoted_query = query.replace("'", "''")
    quoted_name = REPORT_NAME.replace("'", "''")
    statement = f"UPDATE stretchy_report SET report_sql = '{quoted_query}' WHERE report_name = '{quoted_name}';\n"
    _psql(statement, namespace, pod, container, database, username, dsn=dsn)

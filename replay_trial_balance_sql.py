#!/usr/bin/env python3
"""Exact historical FINERACT-1926 report-query selector for the replay lab."""

from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET


REPORT_NAME = "Trial Balance Summary Report with Asset Owner"
ROOT = Path(__file__).resolve().parent
REGRESSION_CHANGELOG = ROOT / "fineract-provider/src/main/resources/db/changelog/tenant/parts/0110_trial_balance_summary_with_asset_owner.xml"
FIXED_CHANGELOG = ROOT / "fineract-provider/src/main/resources/db/changelog/tenant/parts/0140_trial_balance_with_asset_transfer_update.xml"


def _report_sql(changelog: Path) -> str:
    root = ET.parse(changelog).getroot()
    for column in root.iter():
        if column.tag.endswith("column") and column.attrib.get("name") == "report_sql":
            value = column.attrib.get("value")
            if value:
                return value
    raise RuntimeError(f"report_sql is absent from {changelog}")


def query_for_phase(phase: str) -> str:
    if phase == "regression":
        return _report_sql(REGRESSION_CHANGELOG)
    if phase == "fixed":
        return _report_sql(FIXED_CHANGELOG)
    raise ValueError("phase must be regression or fixed")


def apply_phase(phase: str, namespace: str, pod: str, container: str, database: str, username: str) -> None:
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
    command = [
        "kubectl", "exec", "-i", "-n", namespace, pod, "-c", container, "--",
        "psql", "-v", "ON_ERROR_STOP=1", "-U", username, "-d", database,
    ]
    subprocess.run(command, input=statement.encode("utf-8"), check=True)

#!/usr/bin/env python3
"""Run the bounded sixteen-scenario unified replay on the controlled VPS.

The application image contains the full replay catalog. FINERACT-2390 and
FINERACT-1981 are mutually selected at JVM startup; every other scenario runs
with both protective implementations enabled. The script is intended to run
inside a persistent ``screen`` session on the replay VPS.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
from pathlib import Path
import shlex
import signal
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid


ROOT = Path(__file__).resolve().parent
ORDER = ["2390", "2665", "2668", "2111", "1678", "1724", "1981", "2234", "1926", "1495", "1909", "2559", "2348", "2181", "2455", "2081"]
IMAGE = "apache/fineract:replay-unified-v5-selector"
APP_CONTAINER = "fineract-replay-unified-fineract-1"
DB_CONTAINER = "fineract-replay-unified-postgresql-1"
DB_VOLUME = "fineract-replay-unified_postgres-data"
HEALTH_URL = "https://127.0.0.1:8443/fineract-provider/actuator/health"
BUSINESS_WARMUP_URL = "https://127.0.0.1:8443/fineract-provider/api/v1/configurations/name/enable-business-date"
TELEMETRY_URL = "http://127.0.0.1:8787"


SCENARIOS: dict[str, dict[str, object]] = {
    "2390": {"kind": "cucumber", "tags": "@TestRailId:C3960"},
    "2665": {"kind": "cucumber", "tags": "@TestRailId:C4698"},
    "2668": {"kind": "cucumber", "tags": "@FINERACT-2668"},
    "2111": {"script": "replay_loan_transaction_n_plus_one.py", "args": ["--repayments=60"]},
    "1678": {"script": "replay_overdue_cob.py", "args": ["--phase=regression", "--loan-id=1", "--iterations=100"], "ids": ["{base}-regression"]},
    "1724": {"script": "replay_jms_session_leak.py", "args": ["--phase=regression", "--batches=200", "--events-per-batch=4", "--payload-bytes=1024"], "ids": ["{base}-regression"]},
    "1981": {"script": "replay_emi_recomputation.py", "args": ["--phase=regression", "--installments=12", "--repeats=3"], "ids": ["{base}-regression"]},
    "2234": {"script": "replay_transaction_materialization.py", "args": ["--phase=regression", "--loan-id=1", "--iterations=100"], "ids": ["{base}-regression"]},
    "1926": {"script": "replay_trial_balance.py", "args": ["--phase=regression", "--prepare-fixture=50000", "--cleanup-after"], "ids": ["{base}-regression"]},
    "1495": {"script": "replay_savings_interest_persistence.py", "args": ["--phase=regression", "--accounts=20", "--thread-pool-size=2", "--batch-size=10"]},
    "1909": {"script": "replay_command_deadlock.py", "args": ["--phase=regression", "--pairs=5"]},
    "2559": {"script": "replay_redundant_classification_query.py", "args": ["--loan-product-id=1", "--iterations=200"]},
    "2348": {"script": "replay_amortization_indexes.py", "args": ["--rows=250000", "--iterations=3"], "ids": ["{base}-regression", "{base}-fixed"]},
    "2181": {"script": "replay_jdbc_metadata.py", "args": ["--phase=regression", "--max-relations=100"], "ids": ["{base}-regression"]},
    "2455": {"script": "replay_external_event_plan_bloat.py", "phases": ["regression", "fixed"], "args": ["--batch-sizes=1,10,50,100,250"], "ids": ["{base}-regression", "{base}-fixed"]},
    "2081": {"script": "replay_calendar_index.py", "args": ["--rows=5000000", "--requests-per-phase=3", "--observation-seconds=20"], "ids": ["{base}-regression", "{base}-fixed"]},
}


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="milliseconds")


def run(command: list[str], *, capture: bool = False, timeout: int | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    print("+", shlex.join(command), flush=True)
    return subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        timeout=timeout,
        check=False,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
    )


def run_logged(command: list[str], output: Path, timeout: int, env: dict[str, str]) -> tuple[int, bool]:
    print("+", shlex.join(command), flush=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with output.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            command,
            cwd=ROOT,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        assert process.stdout is not None
        def drain() -> None:
            for line in process.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                log.write(line)
                log.flush()

        reader = threading.Thread(target=drain, name="replay-output", daemon=True)
        reader.start()
        try:
            try:
                process.wait(timeout=timeout)
                reader.join(timeout=10)
                return process.returncode, False
            except subprocess.TimeoutExpired:
                elapsed = round(time.monotonic() - started)
                print(f"Replay process exceeded {timeout} seconds after {elapsed} seconds; terminating process group.", flush=True)
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                reader.join(timeout=10)
                return 124, True
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)


def fetch_json(url: str, timeout: int = 20) -> object:
    context = ssl._create_unverified_context() if url.startswith("https://") else None
    with urllib.request.urlopen(url, timeout=timeout, context=context) as response:
        return json.load(response)


def wait_http(url: str, timeout: int) -> None:
    deadline = time.monotonic() + timeout
    error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            fetch_json(url)
            return
        except (OSError, ValueError, urllib.error.URLError) as current:
            error = current
        time.sleep(5)
    raise RuntimeError(f"Timed out waiting for {url}: {error}")


def wait_fineract_business_api(timeout: int = 900) -> None:
    """Wait until Jersey's lazily initialized authenticated API is usable."""
    deadline = time.monotonic() + timeout
    credentials = base64.b64encode(b"mifos:password").decode("ascii")
    error: Exception | None = None
    while time.monotonic() < deadline:
        request = urllib.request.Request(
            BUSINESS_WARMUP_URL,
            headers={
                "Authorization": f"Basic {credentials}",
                "Fineract-Platform-TenantId": "default",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=120, context=ssl._create_unverified_context()) as response:
                if response.status == 200:
                    print("Verified authenticated Fineract business API readiness.", flush=True)
                    return
        except (OSError, ValueError, urllib.error.URLError) as current:
            error = current
        time.sleep(5)
    raise RuntimeError(f"Timed out waiting for authenticated Fineract business API: {error}")


def write_compose_env(selector: str) -> None:
    values = {
        "FINERACT_IMAGE": IMAGE,
        "REPLAY_SCENARIO_ID": selector,
        "REPLAY_IMAGE_NAME": "apache_fineract_replay-unified-v5-selector",
        "REPLAY_SOURCE_COMMIT": "eac65dd0d-plus-runtime-selector",
    }
    (ROOT / ".env").write_text("".join(f"{key}={value}\n" for key, value in values.items()), encoding="utf-8")


def effective_selector() -> str:
    completed = run(["docker", "inspect", APP_CONTAINER, "--format", "{{range .Config.Env}}{{println .}}{{end}}"], capture=True)
    for line in (completed.stdout or "").splitlines():
        if line.startswith("FINERACT_REPLAY_SCENARIO="):
            return line.partition("=")[2]
    raise RuntimeError("FINERACT_REPLAY_SCENARIO is absent from the running container")


def select_mode(selector: str, *, force: bool = False) -> None:
    write_compose_env(selector)
    current = None
    inspected = run(["docker", "inspect", APP_CONTAINER], capture=True)
    if inspected.returncode == 0:
        current = effective_selector()
    if force or current != selector:
        completed = run(["docker", "compose", "up", "-d", "--force-recreate", "--no-deps", "fineract"])
        if completed.returncode != 0:
            raise RuntimeError(f"Unable to recreate Fineract with selector {selector}")
        wait_http(HEALTH_URL, 1200)
    actual = effective_selector()
    if actual != selector:
        raise RuntimeError(f"Selector verification failed: expected {selector}, found {actual}")
    print(f"Verified FINERACT_REPLAY_SCENARIO={actual}", flush=True)
    wait_fineract_business_api()


def fresh_database(first_selector: str) -> None:
    print("Preparing one fresh database for the deterministic V3 sequence.", flush=True)
    write_compose_env(first_selector)
    run(["docker", "compose", "stop", "fineract", "postgres-exporter", "postgresql", "activemq"])
    run(["docker", "compose", "rm", "-f", "-s", "fineract", "postgres-exporter", "postgresql", "activemq"])
    inspected = run(["docker", "volume", "inspect", DB_VOLUME], capture=True)
    if inspected.returncode == 0:
        removed = run(["docker", "volume", "rm", DB_VOLUME], capture=True)
        if removed.returncode != 0:
            raise RuntimeError(f"Unable to remove fresh-sequence database volume: {removed.stdout}")
    if run(["docker", "compose", "up", "-d", "postgresql", "activemq"]).returncode != 0:
        raise RuntimeError("Unable to start PostgreSQL and ActiveMQ")
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        health = run(["docker", "inspect", DB_CONTAINER, "--format", "{{.State.Health.Status}}"], capture=True)
        if health.returncode == 0 and (health.stdout or "").strip() == "healthy":
            break
        time.sleep(5)
    else:
        raise RuntimeError("PostgreSQL did not become healthy")
    if run(["docker", "compose", "up", "-d", "postgres-exporter", "fineract"]).returncode != 0:
        raise RuntimeError("Unable to start Fineract and PostgreSQL exporter")
    wait_http(HEALTH_URL, 1800)
    wait_fineract_business_api()
    if effective_selector() != first_selector:
        raise RuntimeError("First selector was not applied during fresh startup")


def health_snapshot() -> dict[str, object]:
    inspect = run(["docker", "inspect", APP_CONTAINER, "--format", "{{json .}}"], capture=True)
    container = json.loads(inspect.stdout) if inspect.returncode == 0 and inspect.stdout else {}
    state = container.get("State", {})
    targets = fetch_json("http://127.0.0.1:9090/api/v1/targets")
    target_health = {
        item.get("labels", {}).get("job", "unknown"): item.get("health")
        for item in targets.get("data", {}).get("activeTargets", [])
    }
    snapshot = {
        "timestamp": now(),
        "selector": effective_selector(),
        "fineract_health": fetch_json(HEALTH_URL),
        "fineract_restart_count": container.get("RestartCount", 0),
        "fineract_oom_killed": state.get("OOMKilled"),
        "postgres_health": run(["docker", "inspect", DB_CONTAINER, "--format", "{{.State.Health.Status}}"], capture=True).stdout.strip(),
        "prometheus_targets": target_health,
        "tempo_ready": run(["curl", "-fsS", "http://127.0.0.1:3200/ready"], capture=True).returncode == 0,
        "loki_ready": run(["curl", "-fsS", "http://127.0.0.1:3100/ready"], capture=True).returncode == 0,
        "telemetry_health": fetch_json(TELEMETRY_URL + "/healthz"),
    }
    required = {"fineract-replay-unified-server", "postgresql-replay-unified"}
    if any(target_health.get(job) != "up" for job in required):
        raise RuntimeError(f"Required Prometheus target is not up: {target_health}")
    if snapshot["postgres_health"] != "healthy" or snapshot["fineract_oom_killed"]:
        raise RuntimeError(f"Unhealthy application/database state: {snapshot}")
    return snapshot


def runner_env(correlation_id: str, scenario: str, initialization_enabled: bool) -> dict[str, str]:
    env = os.environ.copy()
    env.update({
        "REPLAY_CORRELATION_ID": correlation_id,
        "BASE_URL": "https://localhost:8443",
        "INITIALIZATION_ENABLED": str(initialization_enabled).lower(),
        "TESTDB_HOSTNAME": "127.0.0.1",
        "TESTDB_PORT": "5432",
        "TESTDB_NAME": "fineract_default",
        "TESTDB_USERNAME": "root",
        "TESTDB_PASSWORD": "postgres",
        "CLIENT_READ_TIMEOUT": "3600",
        "E2E_PARALLEL_THREAD_COUNT": "1",
    })
    if scenario == "2668":
        env.update({"REPLAY_2668_CLIENT_COUNT": "300", "REPLAY_2668_ACTIVE_LOAN_COUNT": "30", "REPLAY_2668_DOWNLOAD_COUNT": "4"})
    return env


def python_command(scenario: str, definition: dict[str, object], correlation_id: str, scenario_dir: Path, phase: str | None = None) -> list[str]:
    command = [str(ROOT / ".venv" / "bin" / "python"), str(ROOT / str(definition["script"]))]
    command.extend(str(item) for item in definition.get("args", []))
    if phase:
        command.append(f"--phase={phase}")
    if scenario in {"1926", "1495", "1909", "2348", "2455"}:
        command.append("--db-dsn=postgresql://root:postgres@127.0.0.1:5432/fineract_default")
    command.extend(["--base-url=https://127.0.0.1:8443", f"--correlation-id={correlation_id}"])
    if scenario == "2081":
        command.extend([
            "--database-host=127.0.0.1", "--database-port=5432", "--database-name=fineract_default",
            "--database-user=root", "--database-password=postgres", f"--telemetry-api-url={TELEMETRY_URL}",
            f"--report-directory={scenario_dir / 'calendar-report'}",
        ])
    if scenario in {"1495", "1909", "2348", "2455"}:
        suffix = phase or "comparison"
        command.append(f"--output={scenario_dir / (suffix + '-result.json')}")
    if scenario == "1926":
        command.extend([f"--output={scenario_dir / 'regression-result.json'}", f"--plan-output={scenario_dir / 'regression-plan.txt'}"])
    return command


def collect_evidence(result: dict[str, object], scenario_dir: Path) -> None:
    client = [str(ROOT / ".venv" / "bin" / "python"), str(ROOT / "telemetry_api_client.py")]
    started, ended = str(result["started"]), str(result["ended"])
    queries: dict[str, list[str]] = {
        "cpu.txt": ["cpu", "--since", started, "--until", ended, "--api-url", TELEMETRY_URL],
        "memory.txt": ["memory", "--since", started, "--until", ended, "--api-url", TELEMETRY_URL],
        "jvm.txt": ["jvm", "--since", started, "--until", ended, "--api-url", TELEMETRY_URL],
        "database.txt": ["database", "--since", started, "--until", ended, "--api-url", TELEMETRY_URL],
    }
    for index, correlation_id in enumerate(result["telemetry_correlation_ids"]):
        name = "replay.txt" if len(result["telemetry_correlation_ids"]) == 1 else f"replay-{index + 1}.txt"
        queries[name] = ["replay", str(correlation_id), "--since", started, "--until", ended, "--api-url", TELEMETRY_URL]
    for filename, arguments in queries.items():
        completed = run([*client, *arguments], capture=True, timeout=300)
        (scenario_dir / filename).write_text(completed.stdout or "", encoding="utf-8")


def execute(scenario: str, output_root: Path, timeout: int, initialization_enabled: bool) -> dict[str, object]:
    definition = SCENARIOS[scenario]
    desired_selector = scenario if scenario in {"2390", "1981"} else "none"
    select_mode(desired_selector)
    before = health_snapshot()
    scenario_dir = output_root / scenario
    scenario_dir.mkdir(parents=True, exist_ok=True)
    correlation_id = f"replay-v3-{scenario}-{uuid.uuid4()}"
    started = now()
    print(f"FINERACT-{scenario} started: {started}", flush=True)
    print(f"Correlation ID: {correlation_id}", flush=True)
    commands: list[list[str]] = []
    if definition.get("kind") == "cucumber":
        commands.append([str(ROOT / "replay-e2e-runner" / "run-cucumber.sh"), str(definition["tags"])])
    elif definition.get("phases"):
        for phase in definition["phases"]:
            commands.append(python_command(scenario, definition, f"{correlation_id}-{phase}", scenario_dir, str(phase)))
    else:
        commands.append(python_command(scenario, definition, correlation_id, scenario_dir))
    exit_codes: list[int] = []
    timed_out = False
    env = runner_env(correlation_id, scenario, initialization_enabled)
    for index, command in enumerate(commands, start=1):
        code, command_timed_out = run_logged(command, scenario_dir / f"runner-{index}.txt", timeout, env)
        exit_codes.append(code)
        timed_out = timed_out or command_timed_out
        if code != 0:
            break
    ended = now()
    if scenario in {"2390", "1981"}:
        select_mode("none", force=True)
    after = health_snapshot()
    ids = [str(item).format(base=correlation_id) for item in definition.get("ids", ["{base}"])]
    result: dict[str, object] = {
        "scenario": f"FINERACT-{scenario}", "started": started, "ended": ended,
        "correlation_id": correlation_id, "telemetry_correlation_ids": ids,
        "regression_correlation_id": next((item for item in ids if item.endswith("-regression")), None),
        "fixed_correlation_id": next((item for item in ids if item.endswith("-fixed")), None),
        "selector": desired_selector, "exit_codes": exit_codes, "timed_out": timed_out,
        "runner_commands": commands, "health_before": before, "health_after": after,
    }
    (scenario_dir / "session.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    time.sleep(20)
    collect_evidence(result, scenario_dir)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the unified-selector Fineract replay catalog on the controlled VPS.")
    parser.add_argument("scenario", choices=[*ORDER, "all"])
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--output", default=str(ROOT / "replay-v3-selector-evidence"))
    parser.add_argument("--start-at", choices=ORDER)
    parser.add_argument("--fresh-database", action="store_true", help="replace the replay database volume once before the requested sequence")
    parser.add_argument(
        "--skip-initialization",
        action="store_true",
        help="run Cucumber scenarios against an already initialized replay database",
    )
    args = parser.parse_args()
    requested = ORDER if args.scenario == "all" else [args.scenario]
    if args.start_at:
        if args.scenario != "all":
            parser.error("--start-at requires scenario=all")
        requested = requested[requested.index(args.start_at):]
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    if args.fresh_database:
        first_selector = requested[0] if requested[0] in {"2390", "1981"} else "none"
        fresh_database(first_selector)
    results: list[dict[str, object]] = []
    try:
        for scenario in requested:
            try:
                results.append(execute(scenario, output, args.timeout, not args.skip_initialization))
            except Exception as error:
                failure = {"scenario": f"FINERACT-{scenario}", "orchestration_error": str(error), "ended": now()}
                print(f"FINERACT-{scenario} orchestration failed: {error}", file=sys.stderr, flush=True)
                results.append(failure)
                try:
                    select_mode("none", force=True)
                except Exception as recovery_error:
                    failure["recovery_error"] = str(recovery_error)
            (output / "session-results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    finally:
        select_mode("none", force=True)
        (output / "final-health.json").write_text(json.dumps(health_snapshot(), indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if all("orchestration_error" not in result for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

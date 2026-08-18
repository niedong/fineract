#!/usr/bin/env python3
"""Run a bounded FINERACT-1981 schedule-calculation replay."""

import argparse
import base64
import json
import ssl
import time
import uuid
from datetime import datetime
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


PAYMENT_ORDER = [
    "PAST_DUE_PENALTY", "PAST_DUE_FEE", "PAST_DUE_PRINCIPAL", "PAST_DUE_INTEREST",
    "DUE_PENALTY", "DUE_FEE", "DUE_PRINCIPAL", "DUE_INTEREST",
    "IN_ADVANCE_PENALTY", "IN_ADVANCE_FEE", "IN_ADVANCE_PRINCIPAL", "IN_ADVANCE_INTEREST",
]


def request_json(base_url, method, path, payload, correlation_id, username, password):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(base_url.rstrip("/") + path, data=body, method=method)
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    request.add_header("Authorization", f"Basic {token}")
    request.add_header("Fineract-Platform-TenantId", "default")
    request.add_header("X-Correlation-ID", correlation_id)
    request.add_header("Content-Type", "application/json")
    try:
        with urlopen(request, context=ssl._create_unverified_context(), timeout=300) as response:
            data = response.read()
            return response.status, json.loads(data) if data else {}
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code} {path}: {detail}") from error


def create_fixture(base_url, correlation_id, username, password, installments):
    suffix = uuid.uuid4().hex[:8]
    _, client = request_json(base_url, "POST", "/fineract-provider/api/v1/clients", {
        "officeId": 1, "legalFormId": 1, "firstname": "Replay", "lastname": f"Emi{suffix}",
        "active": True, "activationDate": "18 August 2026", "submittedOnDate": "18 August 2026",
        "dateFormat": "dd MMMM yyyy", "locale": "en",
    }, correlation_id, username, password)
    allocation = [{"order": index + 1, "paymentAllocationRule": rule} for index, rule in enumerate(PAYMENT_ORDER)]
    product_payload = {
        "name": f"FINERACT-1981 {suffix}", "shortName": f"F{suffix[:3]}", "description": "FINERACT-1981 replay",
        "currencyCode": "USD", "digitsAfterDecimal": 2, "inMultiplesOf": 1,
        "principal": 100000, "minPrincipal": 100, "maxPrincipal": 1000000,
        "numberOfRepayments": installments, "repaymentEvery": 1, "repaymentFrequencyType": 2,
        "interestRatePerPeriod": 12, "minInterestRatePerPeriod": 0, "maxInterestRatePerPeriod": 120,
        "interestRateFrequencyType": 3, "amortizationType": 1, "interestType": 0,
        "interestCalculationPeriodType": 1, "transactionProcessingStrategyCode": "advanced-payment-allocation-strategy",
        "paymentAllocation": [{"transactionType": "DEFAULT", "futureInstallmentAllocationRule": "NEXT_INSTALLMENT",
                               "paymentAllocationOrder": allocation}],
        "creditAllocation": [], "loanScheduleType": "PROGRESSIVE", "loanScheduleProcessingType": "HORIZONTAL",
        "daysInMonthType": 30, "daysInYearType": 360, "isInterestRecalculationEnabled": False,
        "accountingRule": 1, "locale": "en",
    }
    _, product = request_json(base_url, "POST", "/fineract-provider/api/v1/loanproducts", product_payload,
                              correlation_id, username, password)
    return client["clientId"], product["resourceId"]


def main():
    parser = argparse.ArgumentParser(description="Run the authentic bounded FINERACT-1981 EMI schedule workload.")
    parser.add_argument("--base-url", default="https://127.0.0.1:10443")
    parser.add_argument("--phase", choices=("regression", "fixed"), required=True)
    parser.add_argument("--correlation-id", default=f"replay-1981-{uuid.uuid4()}")
    parser.add_argument("--installments", type=int, choices=range(4, 361), default=12)
    parser.add_argument("--repeats", type=int, choices=range(1, 21), default=3)
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    args = parser.parse_args()
    phase_id = f"{args.correlation_id}-{args.phase}"
    started = datetime.now().astimezone()
    print(f"Replay started Correlation ID: {phase_id}")
    client_id, product_id = create_fixture(args.base_url, phase_id, args.username, args.password, args.installments)
    payload = {
        "clientId": client_id, "productId": product_id, "loanType": "individual", "principal": 100000,
        "numberOfRepayments": args.installments, "repaymentEvery": 1, "repaymentFrequencyType": 2,
        "loanTermFrequency": args.installments, "loanTermFrequencyType": 2,
        "interestRatePerPeriod": 12, "amortizationType": 1, "interestType": 0,
        "interestCalculationPeriodType": 1, "transactionProcessingStrategyCode": "advanced-payment-allocation-strategy",
        "expectedDisbursementDate": "18 August 2026", "submittedOnDate": "18 August 2026",
        "dateFormat": "dd MMMM yyyy", "locale": "en",
    }
    durations = []
    path = "/fineract-provider/api/v1/loans?" + urlencode({"command": "calculateLoanSchedule"})
    for _ in range(args.repeats):
        before = time.perf_counter()
        status, response = request_json(args.base_url, "POST", path, payload, phase_id, args.username, args.password)
        durations.append(round((time.perf_counter() - before) * 1000, 3))
        if status != 200 or not response.get("periods"):
            raise RuntimeError(f"Unexpected schedule response: HTTP {status} {response}")
    ended = datetime.now().astimezone()
    print(json.dumps({
        "scenario": "FINERACT-1981", "phase": args.phase, "correlation_id": phase_id,
        "start": started.isoformat(timespec="milliseconds"), "end": ended.isoformat(timespec="milliseconds"),
        "client_id": client_id, "product_id": product_id, "installments": args.installments,
        "repeats": args.repeats, "duration_ms": durations, "total_duration_ms": round(sum(durations), 3),
    }, indent=2))


if __name__ == "__main__":
    main()

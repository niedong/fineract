#!/usr/bin/env python3
"""Run a self-contained, bounded FINERACT-2111 N+1 retrieval replay."""

from __future__ import annotations

import argparse
import json
import time
import uuid
from datetime import datetime
from urllib.parse import urlencode

from replay_emi_recomputation import create_fixture, request_json


def create_active_loan(
    base_url: str,
    correlation_id: str,
    username: str,
    password: str,
    client_id: int,
    product_id: int,
    installments: int,
    date: str,
    repayments: int = 0,
) -> int:
    """Create and activate one real loan, optionally adding repayment history."""
    _, created = request_json(
        base_url,
        "POST",
        "/fineract-provider/api/v1/loans",
        {
            "clientId": client_id,
            "productId": product_id,
            "loanType": "individual",
            "principal": 100000,
            "numberOfRepayments": installments,
            "repaymentEvery": 1,
            "repaymentFrequencyType": 2,
            "loanTermFrequency": installments,
            "loanTermFrequencyType": 2,
            "interestRatePerPeriod": 12,
            "amortizationType": 1,
            "interestType": 0,
            "interestCalculationPeriodType": 1,
            "transactionProcessingStrategyCode": "advanced-payment-allocation-strategy",
            "expectedDisbursementDate": date,
            "submittedOnDate": date,
            "dateFormat": "dd MMMM yyyy",
            "locale": "en",
        },
        correlation_id,
        username,
        password,
    )
    loan_id = int(created.get("loanId") or created["resourceId"])
    request_json(
        base_url,
        "POST",
        f"/fineract-provider/api/v1/loans/{loan_id}?command=approve",
        {
            "approvedOnDate": date,
            "expectedDisbursementDate": date,
            "approvedLoanAmount": 100000,
            "dateFormat": "dd MMMM yyyy",
            "locale": "en",
        },
        correlation_id,
        username,
        password,
    )
    request_json(
        base_url,
        "POST",
        f"/fineract-provider/api/v1/loans/{loan_id}?command=disburse",
        {
            "actualDisbursementDate": date,
            "transactionAmount": 100000,
            "dateFormat": "dd MMMM yyyy",
            "locale": "en",
        },
        correlation_id,
        username,
        password,
    )
    for _ in range(repayments):
        request_json(
            base_url,
            "POST",
            f"/fineract-provider/api/v1/loans/{loan_id}/transactions?command=repayment",
            {
                "transactionDate": date,
                "transactionAmount": 1,
                "dateFormat": "dd MMMM yyyy",
                "locale": "en",
            },
            correlation_id,
            username,
            password,
        )
    return loan_id


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay FINERACT-2111 through real loan and transaction APIs.")
    parser.add_argument("--base-url", default="https://127.0.0.1:8443")
    parser.add_argument("--repayments", type=int, choices=range(10, 301), default=60)
    parser.add_argument("--correlation-id", default=f"replay-2111-{uuid.uuid4()}")
    parser.add_argument("--username", default="mifos")
    parser.add_argument("--password", default="password")
    args = parser.parse_args()

    started = datetime.now().astimezone()
    print(f"Replay started Correlation ID: {args.correlation_id}", flush=True)
    fixture_started = time.perf_counter()
    client_id, product_id = create_fixture(
        args.base_url, args.correlation_id, args.username, args.password, args.repayments
    )
    date = "18 August 2026"
    loan_id = create_active_loan(
        args.base_url,
        args.correlation_id,
        args.username,
        args.password,
        client_id,
        product_id,
        args.repayments,
        date,
        args.repayments,
    )
    fixture_duration_ms = round((time.perf_counter() - fixture_started) * 1000, 3)

    query = urlencode({"staffInSelectedOfficeOnly": "false", "associations": "transactions"})
    retrieval_started = time.perf_counter()
    status, loan = request_json(
        args.base_url,
        "GET",
        f"/fineract-provider/api/v1/loans/{loan_id}?{query}",
        None,
        args.correlation_id,
        args.username,
        args.password,
    )
    retrieval_duration_ms = round((time.perf_counter() - retrieval_started) * 1000, 3)
    transaction_count = len(loan.get("transactions") or [])
    if status != 200 or transaction_count < args.repayments:
        raise RuntimeError(
            f"Unexpected loan retrieval: HTTP {status}, transactions={transaction_count}, expected>={args.repayments}"
        )

    ended = datetime.now().astimezone()
    print(
        json.dumps(
            {
                "scenario": "FINERACT-2111",
                "correlation_id": args.correlation_id,
                "start": started.isoformat(timespec="milliseconds"),
                "end": ended.isoformat(timespec="milliseconds"),
                "client_id": client_id,
                "product_id": product_id,
                "loan_id": loan_id,
                "repayments": args.repayments,
                "transactions_returned": transaction_count,
                "fixture_duration_ms": fixture_duration_ms,
                "retrieval_duration_ms": retrieval_duration_ms,
            },
            indent=2,
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

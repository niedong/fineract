# FINERACT-2234 transaction-materialization replay

The scenario commit restores the pre-PR #4770 delinquency calculation that materializes every
`LoanTransaction` attached to the loan and scans the collection in Java. The fixed comparison uses
the repository aggregate query introduced upstream.

Enable the bounded replay endpoint with
`FINERACT_REPLAY_TRANSACTION_MATERIALIZATION_ENABLED=true`, prepare a real loan containing a bounded
large transaction fixture, then run `replay_transaction_materialization.py`. The measured operation is
the real `getEarliestUnpaidInstallmentDate` code path; fixture creation is outside the timed request.

Each phase propagates a distinct `X-Correlation-ID` into logs and the root OpenTelemetry span.

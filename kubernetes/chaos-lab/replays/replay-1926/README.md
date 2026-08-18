# FINERACT-1926 Trial Balance report replay

This replay selects the exact pre-PR #3848 report SQL from Liquibase migration `0110` and the
upstream fixed SQL from migration `0140`. It updates only the named stored report, then invokes the
real `runreports/Trial Balance Summary Report with Asset Owner` API with equivalent parameters.

`replay_trial_balance.py` captures `EXPLAIN (ANALYZE, BUFFERS)` outside the timed HTTP request and
propagates a phase-specific `X-Correlation-ID` into Fineract logs and the root OpenTelemetry span.
The fixture consists of bounded, valid loan journal entries and is prepared before either phase.
Use `--prepare-fixture 50000` on the regression phase; after the fixed phase and evidence capture,
`--cleanup-after` removes only rows whose transaction ID has the replay-specific `R1926-` prefix.
It also restores the current PostgreSQL report definition from migration `0237`, preventing this
historical comparison from contaminating later unified scenarios.

The regression uses two aggregate branches combined by `UNION`; the fixed SQL replaces that
duplication with one `FULL OUTER JOIN` while preserving report semantics.

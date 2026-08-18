# FINERACT-2559 redundant classification-query replay

This standalone replay restores the single discarded
`findAllChargeOffReasonsMappings` call removed by upstream PR #5724. The
bounded replay endpoint repeatedly invokes the real
`fetchClassificationMappingsForLoanProduct` service path so PostgreSQL and
OpenTelemetry expose exactly one additional repository query per iteration in
the regression image.

Enable the replay-only endpoint with:

```text
FINERACT_REPLAY_CLASSIFICATION_MAPPINGS_ENABLED=true
```

Run a bounded phase:

```powershell
python replay_redundant_classification_query.py `
    --base-url https://127.0.0.1:8443 `
    --loan-product-id 1 `
    --iterations 200 `
    --output replay-2559-result.json
```

The historical signal is the correlated count and duration of the discarded
charge-off-reason mapping query. The loan product need not contain mappings:
the redundant repository query is executed before its unused result is
discarded. Compare an otherwise identical fixed image made by removing that
one historical line.

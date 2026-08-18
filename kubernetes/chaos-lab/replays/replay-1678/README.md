# FINERACT-1678 overdue-loan COB query amplification replay

The regression image restores the pre-PR #2542 `ApplyChargeToOverdueLoansBusinessStep`: every invocation for one loan executes the tenant-wide overdue-installment query. The fixed comparator uses the current per-loan in-memory selection.

Enable the bounded replay endpoint with `FINERACT_REPLAY_OVERDUE_COB_ENABLED=true`. Select an existing real loan and use the same base correlation ID for both images:

```powershell
$id = "replay-1678-$([guid]::NewGuid())"
python replay_overdue_cob.py --phase regression --correlation-id $id --loan-id 1
python replay_overdue_cob.py --phase fixed --correlation-id $id --loan-id 1
```

The default 100 calls are bounded. The measured operation remains the real COB business step; no unrelated SQL loop or artificial delay is used.

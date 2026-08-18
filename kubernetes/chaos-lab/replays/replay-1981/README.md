# FINERACT-1981 EMI recomputation replay

This bounded replay restores the pre-PR #4103 `RepaymentPeriod` behavior, where dependent schedule values were recomputed on every access instead of being memoized. The measured request is Fineract's real `calculateLoanSchedule` API using a progressive loan schedule with a configurable number of installments.

Run the same workload against the regression and fixed images with one base correlation ID:

```powershell
$id = "replay-1981-$([guid]::NewGuid())"
python replay_emi_recomputation.py --phase regression --correlation-id $id
python replay_emi_recomputation.py --phase fixed --correlation-id $id
```

The safe default uses 12 installments and repeats the schedule three times. Larger values expose the historical superlinear behavior very quickly: 24 installments can already exceed the five-minute client timeout on the regression image. Every HTTP request carries the phase correlation ID, so Tempo and Loki can be queried exactly without trace ranking.

# FINERACT-2348 amortization-allocation index replay

This bounded lab restores the historical missing-index state from upstream commit `334da61ed`, loads mapping rows tied to a real Fineract loan transaction, and invokes the real Spring Data repository aggregate through an authenticated replay-only endpoint.

The runner captures PostgreSQL plans and table counters before and after applying the three upstream indexes. The endpoint is disabled unless `FINERACT_REPLAY_AMORTIZATION_INDEX_ENABLED=true`.

```powershell
.\replay_amortization_indexes.ps1 -Namespace fineract-replay-2348 -BaseUrl https://127.0.0.1:10443 -Rows 500000
```

The fixture uses two genuine loan transactions: a small target population and a larger non-target population so the historical indexes have realistic selectivity. Run the bounded C47 loan E2E scenario until the tenant contains two loan transactions. Fixture rows are deleted after comparison; the fixed indexes are retained.

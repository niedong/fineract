# FINERACT-2181 pgjdbc metadata replay

This lab compares otherwise identical Fineract images using pgjdbc 42.7.5 (the historical regression) and 42.7.4 (the version pinned by upstream commit `479248433`). The authenticated, bounded endpoint enumerates real tenant foreign-key pairs and calls JDBC `DatabaseMetaData.getCrossReference` for each pair, matching pgjdbc issue #3511.

Enable the endpoint with `FINERACT_REPLAY_JDBC_METADATA_ENABLED=true`, then run one phase per image with the same base correlation ID:

```powershell
python replay_jdbc_metadata.py --phase regression --correlation-id replay-2181-example
python replay_jdbc_metadata.py --phase fixed --correlation-id replay-2181-example
```

The endpoint accepts only a validated schema identifier and a bounded `maxRelations` value; it does not accept SQL.

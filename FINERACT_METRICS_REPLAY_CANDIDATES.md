# Apache Fineract Metrics-Focused Replay Candidate Catalog

## Repository baseline

- Upstream branch: `origin/develop`
- Synchronized commit: `15231ca0bd0463f7c726a1356038a39b3ef58972`
- Commit subject: `Merge pull request #6263`
- Existing replay corpus: FINERACT-2390, FINERACT-2665, FINERACT-2668, FINERACT-2111, and FINERACT-2081 calendar-index replay

The catalog separates an **operator-visible symptom** from the historical source-code cause. Estimated resource figures are replay budgets, not claims about the original production incidents.

## Existing replay inventory

| Scenario | Upstream fix | Fix commit | Principal signature | Standalone branch | In `replay-unified` |
| --- | --- | --- | --- | --- | --- |
| FINERACT-2390 | PR #5108 | `b32837e9b` | CPU saturation and a multi-second/hanging loan-transaction request ending at the loop guard | `replay-2390` | Yes |
| FINERACT-2665 | PR #6059 | `9ceb65fda` | Loan-modification HTTP 500, NPE trace, stable JVM/container health | `replay-2665` | Yes |
| FINERACT-2668 | PR #6071 | `ca99db60b` | Tenant-wide loan-repayment template materialization raises heap, working set, and GC pressure | `replay-2668` | Yes |
| FINERACT-2111 | PR #3997 | `bd19f28cb` | Retrieve-loan transaction SQL amplification and endpoint latency | `replay-2111` | Yes |
| FINERACT-2081 | PR #4390 | `710ba39d9` | `m_calendar_instance` sequential scan versus ordered composite-index scan | `replay-2081-calendar-index` | Yes |

## Sixteen-scenario catalog

| # | Candidate | Issue / PR | Category | Historical root cause | Primary metric signature | Secondary evidence | Expected bounded workload | 1C/2G feasibility | Difficulty | Diagnostic value | Status / tier |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Loan repayment infinite loop | FINERACT-2390 / #5108 | CPU / latency | Progressive EMI balance correction could fail to make progress after a merchant-issued-refund transaction. | One core approaches saturation; transaction request duration rises to seconds/timeout. | Correlated trace enters `ProgressiveEMICalculator`; loop-guard log/exception. | One prepared loan and one bounded transaction request. | Excellent; <1 GiB incremental, <2 min. | Low–medium | Excellent | Mined / A |
| 2 | Omitted schedule-field loan modification | FINERACT-2665 / #6059 | HTTP errors | Modification assembled a nullable schedule enum and dereferenced it instead of preserving the existing value. | HTTP 500/error counter increase. | NPE event and application frames beginning at `InterestMethod.fromInt`. | One loan and one PUT modification request. | Excellent; negligible incremental load. | Low | Good (error-first rather than metric-first) | Mined / A |
| 3 | Loan-repayment XLSX tenant materialization | FINERACT-2668 / #6071 | Heap / GC | Bulk-import template generation loaded loan data for the whole tenant before filtering/streaming it into the workbook. | JVM heap and container working set rise with tenant size; GC rate increases. | Trace identifies template generation; allocation/GC timeline; possible OOM/restart at unsafe scale. | Bounded loan fixture and concurrent template downloads. | Good with fixture/concurrency caps; target <1.6 GiB container. | Medium–high | Excellent | Mined / A |
| 4 | Retrieve-loan transaction amplification | FINERACT-2111 / #3997 | DB queries / latency | Per-transaction detail assembly caused repeated database retrieval rather than one bounded/batched read path. | SQL span count and endpoint latency scale with transaction count. | Repeated transaction queries dominate the correlated trace; PostgreSQL transaction/load counters. | One loan with a bounded transaction history, repeated GET. | Excellent at hundreds of transactions. | Medium | Excellent | Mined / A |
| 5 | Calendar-instance missing composite index | FINERACT-2081 / #4390 | DB scans / I/O | `m_calendar_instance` lacked an index matching `(entity_id, entity_type_enum)`. | `seq_tup_read` and API/SQL duration rise; fixed phase uses index scan. | `EXPLAIN (ANALYZE, BUFFERS)` plus table/index metadata shows exact ordered columns. | Direct deterministic fixture, then real Calendar API; regression/fixed phases. | Good with a scaled fixture; disk-heavy but bounded. | Medium | Excellent | Mined / A |
| 6 | External-event JMS session leak | FINERACT-1724 / #3081 | Heap / resource leak | `JMSMultiExternalEventProducer` created cached JMS sessions per send but did not close them, leaving orphan sessions retained by the caching connection factory. | Heap/working set and live object/session count trend upward over repeated batches; GC cannot return to baseline. | Event-send trace/log rate; producer/session counters if exposed; source path in `JMSMultiExternalEventProducer.sendEvents`. | Small ActiveMQ plus 20–100 bounded event batches, low producer count. | Possible but tight; cap Fineract heap and broker memory. | Medium | Excellent | New / B |
| 7 | EMI calculation recomputation | FINERACT-1981 / #4103 | CPU / HTTP latency | `RepaymentPeriod` repeatedly recomputed dependent rate-factor, interest, and outstanding-balance formulas; PR introduced dependency-aware memoization. | CPU time and loan-schedule latency increase superlinearly with repayment periods/rate changes. | Correlated schedule trace concentrates in `RepaymentPeriod`; regression/fixed wall time. | Generate the same real progressive schedule with 120–360 installments and controlled rate changes. | Excellent; CPU-bound and memory-light. | Medium | Excellent | New / A |
| 8 | Loan-interest-recalculation COB in-memory filtering | FINERACT-2234 / #4770 | CPU / heap / DB | Multiple loan paths loaded full transaction collections and filtered/aggregated in Java instead of using selective repository queries. | COB duration, CPU, and heap grow with transaction history; rows/materialized objects exceed fixed phase. | Repository SQL spans and source path from COB to `LoanTransactionRepository`; heap/GC comparison. | Dozens of loans with hundreds of transactions; run one bounded COB step. | Good after fixture tuning; avoid whole-day COB. | High | Excellent | New / B |
| 9 | Trial Balance with Asset Owner query | FINERACT-1926 / #3848 | DB latency / I/O | The stored report SQL used an inefficient join/aggregation structure for journal entries and asset-owner mappings; the migration rewrote the report query and join predicates. | Report HTTP latency and PostgreSQL CPU/read activity increase with journal-entry count. | SQL trace, query plan, rows scanned, report migration `0140_trial_balance_with_asset_transfer_update.xml`. | Bounded loan/journal fixture and one report invocation. | Good at tens of thousands of entries; fixture is the main cost. | Medium–high | High | New / B |
| 10 | Apply Charge to Overdue Loans COB tenant-wide read | FINERACT-1678 / #2542 | DB / CPU / batch latency | Every per-loan COB invocation retrieved and grouped overdue installments for all loans, repeating tenant-wide work. The fix retrieves only the current loan's overdue installments. | Query count/rows read and COB step duration multiply by loan count. | Repeated identical overdue-installment SQL spans; source bridge to `ApplyChargeToOverdueLoansBusinessStep.execute`. | 50–200 overdue loans with one charge; run only the affected business step. | Excellent with bounded loan count. | Medium | Excellent | New / A |
| 11 | Savings interest posting object-heavy persistence | FINERACT-1495 / #2027 | Heap / DB / batch latency | Interest posting used heavyweight entity/JPA loading and per-account persistence; the fix introduced lean JDBC projections/data objects and a dedicated posting service. | Heap, GC, SQL count, and job duration rise with savings-account count. | Interest-posting trace/job logs; JDBC vs entity materialization; transaction/connection metrics. | 100–500 savings accounts with bounded histories; one posting job. | Feasible but code delta/fixture is large; strict heap cap needed. | High | Excellent | New / B |
| 12 | Command deadlock without retry | FINERACT-1909 / #3589 | Locks / retries / errors | Concurrent commands could surface database deadlock/concurrency failures directly; the fix added bounded command retry and correct transactional command-source handling. | PostgreSQL deadlocks/lock waits and HTTP conflict/5xx rate rise under synchronized conflicting commands. | `pg_locks`, deadlock counter/log, retry attempts, correlated command traces. | Two synchronized requests against one savings/loan resource, bounded retries. | Excellent; tiny fixture and concurrency of two. | Medium–high | Excellent | New / A |
| 13 | External-event update plan-cache bloat | FINERACT-2455 / #5977 | DB planning / job latency | Spring Data expanded `WHERE id IN :ids` into variable-cardinality PostgreSQL SQL. The fix emits stable `id = ANY (?)` JDBC SQL. | The regression SQL form incurs more planning and execution work as batch cardinality varies; PostgreSQL 18 normalizes those forms into one displayed `pg_stat_statements` row. | Correlated asynchronous-event job, SQL text, plan/call counts and time, `m_external_event` status transitions, source path to `markEventsSent`. | Thousands of real external-event rows processed in 20–40 varied bounded batches. | Excellent with no real broker by using the job's no-op lab producer; <10 min. | Medium | Excellent | **Selected / A** |
| 14 | Redundant loan-product classification query | FINERACT-2559 / #5724 | DB query count / latency | `fetchClassificationMappings` executed `findAllChargeOffReasonsMappings`, discarded its result, then performed the useful retrieval. | Exactly one unnecessary SQL span per loan-product detail request; aggregate DB QPS rises at read volume. | Correlated trace shows the discarded query and source line in `ProductToGLAccountMappingReadPlatformServiceImpl`. | One configured product, 100–500 bounded detail reads. | Excellent, but a single request has a weak signal. | Low | Moderate | New / B |
| 15 | Amortization allocation missing indexes | FINERACT-2348 / #5085 | DB scans / latency | Foreign-key/search columns on `m_loan_amortization_allocation_mapping` lacked indexes (`loan_id`, `base_loan_transaction_id`, `amortization_loan_transaction_id`). | Sequential rows read and query latency increase with mapping count; fixed phase uses index scans. | Query plans and table-detail endpoint show index presence/order. | Scaled amortization mapping fixture and the real lookup/update path. | Good with 100k–500k rows and bounded disk. | Medium | High | New / A |
| 16 | PostgreSQL JDBC 42.7.5 performance regression | FINERACT-2181 / #4502 | Driver / DB latency | pgjdbc 42.7.5 introduced an upstream performance regression; Fineract pinned/downgraded to 42.7.4 and prevented Renovate from selecting 42.7.5. | Broad JDBC/endpoint latency and CPU regression without a Fineract-query change. | Same SQL/plan but different driver version; JDBC profiling and upstream pgjdbc #3511. | Two otherwise identical images and a representative bounded API workload. | Technically feasible, but old-driver reproduction is environment-sensitive. | Medium | Moderate; root cause leaves Fineract source | New / C |

## Root-cause bridges and affected code

### Tier A — excellent replay targets

- **FINERACT-1981 / PR #4103 / `f94e293d1`:** `RepaymentPeriod` and the new `Memo` utility. CPU/latency points to schedule generation, then hot frames point to repeated dependent calculations; memoization in the fix supplies a direct regression/fixed contrast.
- **FINERACT-1678 / PR #2542 / `950f6489f`:** `ApplyChargeToOverdueLoansBusinessStep` previously called `retrieveAllLoansWithOverdueInstallments` during each loan's COB execution and grouped the tenant-wide result. The fix calls `retrieveAllOverdueInstallmentsForLoan(loan)` and applies charges only to that loan.
- **FINERACT-1909 / PR #3589 / `ee79c58e1`:** `SynchronousCommandProcessingService`, `CommandSourceService`, and concurrency exception mapping. Lock metrics and retry logs lead directly to command transaction handling.
- **FINERACT-2455 / PR #5977 / fix commit `8edd05ca8` (merge `57fa52e68`):** `ExternalEventRepository` and `CustomExternalEventRepositoryImpl`. The old JPQL collection parameter expanded to cardinality-specific `IN` statements; the fix uses `DatabaseSpecificSQLGenerator.in()` so PostgreSQL receives `id = ANY (?)`.
- **FINERACT-2348 / PR #5085 / `334da61ed`:** Liquibase indexes on `m_loan_amortization_allocation_mapping`; scan metrics and catalog metadata bridge directly to the migration.

### Tier B — strong but costlier or telemetry-dependent

- **FINERACT-1724 / PR #3081 / `f0d2e9326`:** closes every JMS `Session` obtained by `JMSMultiExternalEventProducer`; realistic validation needs a broker and a session/cache metric or heap profile.
- **FINERACT-2234 / PR #4770 / `cb6a15c3d`:** replaces many `Loan#getLoanTransactions()` loops with selective `LoanTransactionRepository` queries. Authentic, but its broad patch makes strict causal isolation more expensive.
- **FINERACT-1926 / PR #3848 / `60b4a618a`:** rewrites the stored Trial Balance with Asset Owner SQL in Liquibase; useful query-plan replay needs a representative accounting fixture.
- **FINERACT-1495 / PR #2027 / `1a9ab1960`:** large JPA-to-JDBC/data-projection refactor for savings interest posting. The symptom is excellent, but reverting the broad historical change on modern source is costly.
- **FINERACT-2559 / PR #5724 / fix commit `ee8d0667e` (merge `39e5d52bf`):** removes one discarded `findAllChargeOffReasonsMappings` call. Deterministic but only becomes metrics-visible under repeated reads.

### Tier C — documented but not prioritized

- **FINERACT-2181 / PR #4502 / `479248433` and merge `83039b498`:** pins pgjdbc from 42.7.5 to 42.7.4 and constrains Renovate. It is real, but the defect is upstream, version-sensitive, and less useful for locating a Fineract source bug.

## Coverage analysis

| Metric family | Scenarios | Count |
| --- | --- | ---: |
| CPU / algorithmic work | 2390, 1981, 2234, 1678 | 4 |
| JVM heap / GC / retained resources | 2668, 1724-JMS, 2234, 1495 | 4 |
| HTTP latency / errors | 2390, 2665, 1981, 1926, 2559, 2181-driver | 6 |
| SQL amplification / transaction rate | 2111, 1678, 2559, 2234 | 4 |
| Scans / indexes / plans | 2081-calendar, 2455, 2348, 1926 | 4 |
| Locks / retries / concurrency | 1909 | 1 |
| Batch/scheduled-job behavior | 2234, 1678, 1495, 2455 | 4 |

The catalog deliberately allows secondary-category overlap, but the root-cause paths differ: calculation, materialization, N+1/tenant-wide retrieval, index absence, plan-shape proliferation, lock retry, connection/session lifecycle, and driver behavior.

## Telemetry coverage and gaps

### Already exposed by the replay telemetry API

- Container CPU in cores or percentage of configured limit.
- Container working set, RSS, cache, limit, and percent-of-limit.
- JVM heap used/max/percent, non-heap used, live threads, and GC-pause rate.
- PostgreSQL availability, connections, commit/rollback rate, database size.
- Per-table sequential scans, index scans, sequential rows read, and index tuples fetched.
- Read-only table detail: columns, ordered indexes, constraints, sizes, and `pg_stat_user_tables` statistics.
- Loki logs and Tempo trace search/detail/source-frame extraction with exact replay correlation IDs.

### Small extensions justified by Tier A scenarios

1. **PostgreSQL statement statistics for FINERACT-2455:** expose a bounded, read-only view over `pg_stat_statements` with normalized query, calls, plans, total/mean plan time, total/mean execution time, and rows. Filter by a safe substring/table name; never accept arbitrary SQL.
2. **HTTP server metrics:** request count, error count, active requests, and duration histogram/percentiles grouped by route/status. These distinguish calculation latency from database latency.
3. **PostgreSQL lock/deadlock diagnostics for FINERACT-1909:** bounded current lock waits plus `pg_stat_database_deadlocks`; no arbitrary query endpoint.
4. **HikariCP metrics:** active, idle, pending, max, acquire time, and timeout count for pool-pressure candidates.
5. **Container lifecycle:** restart count, last termination reason, and OOM-killed state (Kubernetes API or Docker engine collector).

### More expensive diagnostics

- JMS session/cache gauges or a bounded heap histogram are needed to make FINERACT-1724 conclusive without relying only on heap trend.
- Allocation profiling is useful for FINERACT-2668/1495 but should remain an opt-in capture, not a permanently enabled high-cardinality metric.
- PostgreSQL block I/O timing requires `track_io_timing=on`; enable only in the replay database and record its overhead.

## Selected next implementation: FINERACT-2455

FINERACT-2455 provides the most distinct addition to the existing corpus. The first observable signal is database planning/statement-cardinality growth during a real Fineract asynchronous-event job, not a manufactured exception. A troubleshooting agent can follow:

`event-job latency/planning metrics` → `variable-cardinality IN update SQL` → `m_external_event` → `SendAsynchronousEventsTasklet.markEventsAsSent` → `ExternalEventRepository.markEventsSent` → historical PR #5977.

The planned standalone replay uses direct fixture setup only to create bounded queued external events. The measured operation remains Fineract's actual asynchronous-event tasklet and repository update. Regression and fixed phases use the same event counts and batch-cardinality sequence, separate correlation IDs, and reset PostgreSQL statement statistics between phases.

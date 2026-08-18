# Apache Fineract 十六类历史回归回放与遥测分析报告

> 数据来源：受控 VPS `ubuntu@1.14.96.57` 上的 `replay-unified` 实验环境  
> 查询方式：本机经 SSH 隧道访问 `http://127.0.0.1:18787`  
> 回放日期：2026-08-18（Asia/Shanghai）  
> CLI 输出：默认 `table` 格式；默认最多显示前 20 条，本文命令未指定 `--format` 或 `--rows`。

## 1. 执行摘要

本轮在 1 vCPU、约 2 GiB RAM 的 VPS 上按固定顺序执行了 16 个历史回归入口。15 个入口在统一会话中完成；FINERACT-2348 首次因跨平台 Python runner 把字典行当数组读取而失败，修复 runner 后于 17:45:56–17:46:23 单独重跑成功。FINERACT-2390 与 FINERACT-2665 的非零退出码分别是预期的有界超时与预期 HTTP 500，而非部署失败。

| 回放 | 问题类型 | 历史根本原因 | 最强观测证据 | 上游修复 |
| --- | --- | --- | --- | --- |
| FINERACT-2390 | CPU / 挂起请求 | 渐进式 EMI 状态不一致使付款分配无法推进 | 180 s 客户端超时；CPU 44.95%–58.64% | PR #5108 |
| FINERACT-2665 | HTTP 500 / NPE | 稀疏贷款修改把空 `interestType` 传入 `InterestMethod.fromInt` | 6,288 ms 错误 trace；`InterestMethod.java:45` | PR #6059 |
| FINERACT-2668 | Heap / working set | XLSX 模板加载全租户客户及活动贷款 | 8 个并发模板；working set 733.516 MiB | PR #6071 |
| FINERACT-2111 | N+1 SQL / 延迟 | 逐交易读取 relation 与 paid-charge | 180 笔交易；目标 GET 1,657 ms | PR #3997 |
| FINERACT-2081 | 顺序扫描 | 缺少 `(entity_id, entity_type_enum)` 复合索引 | 2,000 万行顺序读取；计划 3311.780 ms→0.615 ms | PR #4390 |
| FINERACT-1678 | 租户级查询放大 | 每笔贷款 COB 都查询全部逾期贷款 | 100 次执行 2,969 ms；提交率 145.092/s | PR #2542 |
| FINERACT-1724 | JMS 资源泄漏 | producer 创建的 JMS `Session` 未关闭 | 28,025 ms trace；working set 峰值 338.145 MiB | PR #3081 |
| FINERACT-1981 | CPU / 算法重算 | `RepaymentPeriod` 重复计算依赖公式 | 3 次共 54,896.585 ms；CPU 升至 56.6516% | PR #4103 |
| FINERACT-2234 | 对象物化 | Java 端反复加载并过滤完整贷款交易集合 | 100 次物化 1,224 ms；trace 1,967 ms | PR #4770 |
| FINERACT-1926 | 报表 SQL / 扫描 | Trial Balance 存储 SQL 的 join/aggregation 结构低效 | API 10,337.634 ms；顺序读取 51,044 行 | PR #3848 |
| FINERACT-1495 | JPA / 批处理延迟 | 重型实体加载与逐账户持久化 | 20 账户 87,923 ms；380 INSERT | PR #2027 |
| FINERACT-1909 | 死锁 / 冲突 | 并发命令缺少有界重试与正确事务处理 | 10 组仅 3 成功；deadlock +18；大量 409 | PR #3589 |
| FINERACT-2559 | 冗余 SQL | 查询结果被丢弃后又执行真正查询 | 200 次读取 trace 1,895 ms | PR #5724 |
| FINERACT-2348 | 缺失索引 | 三个查找/外键列缺少索引 | Seq Scan 98.230 ms→Bitmap Index 0.412 ms | PR #5085 |
| FINERACT-2181 | JDBC 驱动延迟 | pgjdbc 42.7.5 上游性能回归 | metadata 31,034 ms；trace 32,881 ms | PR #4502 |
| FINERACT-2455 | SQL 计划形状 | 可变长度 `IN` 展开导致计划/SQL 形状膨胀 | 5 个 batch size；12 条相关 trace | PR #5977 |

指标只证明运行症状；历史根因和修复依据对应上游 PR/提交，不能由单一资源曲线独立推出。

## 2. 回放标识

| 回放 | 开始 | 结束 | Correlation ID | 代表性 Trace |
| --- | --- | --- | --- | --- |
| 2390 | 16:59:35 | 17:03:43 | `replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae` | 目标请求未形成已完成 trace；45 条相关日志 |
| 2665 | 17:03:54 | 17:06:39 | `replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232` | `42eacb59636419669a009b4f7a5a2ebb` |
| 2668 | 17:06:57 | 17:15:36 | `replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970` | `3ad754b41425277947c21c123372e666` |
| 2111 | 17:19:03 | 17:23:22 | `replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30` | `bac27d46da6aa938f472358a6b3687d1` |
| 1678 | 17:26:39 | 17:26:50 | `replay-1678-4c04a35e-d552-43bd-bb63-2ed76bcdf396-regression` | Tempo 未返回匹配项 |
| 1724 | 17:28:03 | 17:28:33 | `replay-1724-49d4bc9c-9d53-491b-94dd-4b99b6c7b44a-regression` | `7259e4f9722b2c64ddccd91773b9c8c3` |
| 1981 | 17:29:07 | 17:30:16 | `replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression` | `b703198956d863f0d3684c0d7d66c848` |
| 2234 | 17:30:47 | 17:30:50 | `replay-2234-2aed7169-e924-49b2-beb7-ceba3c335cd0-regression` | `b3f153d12f9e821ba8a03147f617728f` |
| 1926 | 17:31:19 | 17:31:51 | `replay-1926-0ddfc372-5206-402c-8eea-331c2739df68-regression` | `ff3ecd8feaf07b498b5801c0f8c0f9c6` |
| 1495 | 17:32:20 | 17:35:04 | `replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788` | `bf4da2c5d9855740b94f99d927263cdf` |
| 1909 | 17:36:44 | 17:37:25 | `replay-1909-c36bc490-b81c-4409-987b-6477b97f712a` | `08bcf329478f8a94509e0a96fb7f7422` |
| 2559 | 17:37:33 | 17:37:35 | `replay-2559-8893345f-5597-4e6e-b636-6b9ff22eade5` | `a802443c12fd450bf2535d960e868e3d` |
| 2348 | 17:45:56 | 17:46:23 | base `replay-2348-538c154a-821f-4998-9394-db9f46c53a22` | 回归 `b37bceed…`；修复 `653a9cce…` |
| 2181 | 17:39:10 | 17:39:44 | `replay-2181-a01a995d-dbe2-4176-8f7b-d77a8d70faa4-regression` | `ad6b714e18103b2f007af66c685cd373` |
| 2455 | 17:40:14 | 17:40:44 | `replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16` | `6f4443c3a14da034157130e26c9d833f` |
| 2081 | 17:40:49 | 17:44:47 | base `replay-2081-261bb509-53bc-4650-aa59-5845d1c3e211` | 回归 `2eb7a4b3…`；修复 `6d74faa6…` |

所有时间均为 2026-08-18 UTC+8。

## 3. 各场景事件分析与真实查询

### 3.1 FINERACT-2390

**问题、根因与修复。** 提前还款后的 Merchant Issued Refund 触发渐进式贷款付款分配；EMI 与 outstanding principal 不一致导致循环无法推进。PR #5108 在 `ProgressiveEMICalculator` 中校正最后未付期 EMI，使状态恢复一致。

```powershell
python telemetry_api_client.py cpu --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --since "2026-08-18T16:59:35+08:00" --until "2026-08-18T17:03:44+08:00" --step 15s
```

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value
------  ---------------------------------------------------------
metric  container_cpu_limit_used
unit    percent
start   2026-08-18T16:59:35.000+08:00
end     2026-08-18T17:03:44.000+08:00
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  17      44.9454  58.6382  58.6382  2026-08-18T17:03:35.000+08:00
```

**实际现象。** 贷款 POST 在 180 秒有界超时后结束测试，CPU 随窗口从约 45% 上升至 58.64%。目标请求未形成可查询的已完成 Tempo trace，因此本次证据边界是 correlation-matched 日志、超时和 CPU 曲线；不能由 CPU 单独证明源代码循环。

### 3.2 FINERACT-2665

**问题、根因与修复。** 贷款修改请求省略 schedule override 字段时，旧代码把 `null` 传入枚举转换。PR #6059 保留既有值并安全处理稀疏修改。

```powershell
python telemetry_api_client.py source 42eacb59636419669a009b4f7a5a2ebb --api-url http://127.0.0.1:18787 --symbol-prefix org.apache.fineract
```

```text
Java source frames extracted from the trace exception and filtered by symbol prefix.
Symbol prefixes: org.apache.fineract

java.lang.NullPointerException: Cannot invoke "java.lang.Integer.intValue()" because "selectedMethod" is null
    at org.apache.fineract...fromInt(InterestMethod.java:45)
    at org.apache.fineract...assembleLoanApplicationTermsFrom(LoanScheduleAssembler.java:238)
    at org.apache.fineract...assembleLoanTerms(LoanScheduleAssembler.java:178)
    at org.apache.fineract...assembleLoanScheduleFrom(LoanScheduleAssembler.java:711)
    at org.apache.fineract...calculateLoanSchedule(LoanScheduleCalculationPlatformServiceImpl.java:79)
    at org.apache.fineract...updateFrom(LoanAssemblerImpl.java:866)
    at org.apache.fineract...modifyApplication(LoanApplicationWritePlatformServiceJpaRepositoryImpl.java:277)
    at org.apache.fineract...processCommand(LoanApplicationModificationCommandHandler.java:41)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
Showing 20 of 27 frames.
```

**实际现象。** PUT `/loans/1` 返回 500，错误 trace 持续 6,288 ms，源码栈直接桥接到 `InterestMethod.java:45`。容器没有重启或 OOM。

### 3.3 FINERACT-2668

**问题、根因与修复。** 还款导入 XLSX 模板在过滤前加载全租户客户和活动贷款。PR #6071 改为更受限的数据获取/生成路径，降低模板请求的对象规模。

```powershell
python telemetry_api_client.py memory --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --since "2026-08-18T17:06:57+08:00" --until "2026-08-18T17:15:37+08:00" --step 15s
```

```text
Fineract container memory actively in use, in MiB.

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   35      399.082  733.516  585.027  2026-08-18T17:15:27.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:06:57.000+08:00  428.988  true
2026-08-18T17:07:42.000+08:00  476.305  true
2026-08-18T17:11:27.000+08:00  556.449  true
Showing 20 of 35 samples.
```

**实际现象。** 800 客户、80 活动贷款 fixture 后，8 个并发模板共传输 13,283,328 bytes，目标 trace 最长约 44.4 s；working set 峰值 733.516 MiB，heap 峰值 57.5673%。无 OOM/restart。

### 3.4 FINERACT-2111

**问题、根因与修复。** 贷款详情组装对每笔交易重复读取 relation/paid-charge。PR #3997 用批量/预取路径消除逐交易查询放大。

```powershell
python telemetry_api_client.py traces --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:19:03+08:00" --until "2026-08-18T17:23:23+08:00" --correlation-id replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30 --http-method GET --route "/fineract-provider/api/v1/loans/{loanId}" --limit 20
```

```text
Distributed traces exactly matched by replay correlation ID.

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:23:15.557+08:00  bac27d46da6aa938f472358a6b3687d1  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}  1657         {}           1
```

**实际现象。** 创建了 180 笔还款，目标贷款读取返回 181 笔交易，runner 测得 1,848 ms；窗口提交率最高 180.369 transactions/s。数据库活动和 trace 延迟与 N+1 症状一致，但根因来自历史代码差异。

### 3.5 FINERACT-1678

**问题、根因与修复。** 每笔贷款的 Apply Charge to Overdue Loans COB 都读取并分组全租户逾期数据。PR #2542 改为只读取当前贷款的逾期期次。

```powershell
python telemetry_api_client.py database --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --metric commits_rate --since "2026-08-18T17:26:39+08:00" --until "2026-08-18T17:26:51+08:00" --step 15s
```

```text
SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  1       145.092  145.092  145.092  2026-08-18T17:26:39.000+08:00
```

**实际现象。** 100 次真实 affected service 调用，服务端耗时 2,969 ms（HTTP 总计 11,009 ms）。Tempo 对该 phase ID 返回 0 项，这是本轮相关性覆盖缺口，不能虚构 trace。

### 3.6 FINERACT-1724

**问题、根因与修复。** `JMSMultiExternalEventProducer` 每次发送取得缓存 session 却不关闭。PR #3081 在发送完成后关闭 session。

```powershell
python telemetry_api_client.py traces --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:28:03+08:00" --until "2026-08-18T17:28:34+08:00" --correlation-id replay-1724-49d4bc9c-9d53-491b-94dd-4b99b6c7b44a-regression
```

```text
RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:28:04.945+08:00  7259e4f9722b2c64ddccd91773b9c8c3  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/jms-session-leak  28025        {}           1
```

**实际现象。** 200×4 个事件耗时 24,609 ms；working set 312.352→338.145→312.441 MiB，heap 最高 70.266%。短窗口内内存能回落，因此只证明资源压力，不证明永久泄漏。

### 3.7 FINERACT-1981

**问题、根因与修复。** `RepaymentPeriod` 多次重算 rate factor、interest 和 outstanding balance。PR #4103 引入依赖感知 memoization。

```powershell
python telemetry_api_client.py cpu --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --since "2026-08-18T17:29:07+08:00" --until "2026-08-18T17:30:17+08:00" --step 15s
```

```text
SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  5       48.3176  56.6516  56.6516  2026-08-18T17:30:07.000+08:00
```

**实际现象。** 12 installments、3 次真实贷款创建分别为 20,333、17,107、17,456 ms，总计 54,896.585 ms；CPU 持续上升，与重复计算一致。

### 3.8 FINERACT-2234

**问题、根因与修复。** 多个路径通过 `Loan#getLoanTransactions()` 物化完整集合再过滤。PR #4770 改用选择性 repository 查询。

```text
2026-08-18T17:30:48.073+08:00  b3f153d12f9e821ba8a03147f617728f  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/transaction-materialization  1967 ms
```

**实际现象。** 100 次物化内部耗时 1,224 ms，HTTP 2,436 ms，working set 采样为 468.426 MiB。它定位对象物化路径，但本轮 fixture 较小，不代表生产峰值。

### 3.9 FINERACT-1926

**问题、根因与修复。** Trial Balance with Asset Owner 的存储报表 SQL join/aggregation 结构低效。PR #3848 通过 Liquibase 更新报表 SQL 和连接谓词。

```powershell
python telemetry_api_client.py database --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --metric rows_seq_read --table acc_gl_journal_entry --since "2026-08-18T17:31:19+08:00" --until "2026-08-18T17:31:52+08:00" --step 15s
```

```text
SUMMARY
Metric                    Unit  Points  Minimum  Maximum  Latest  Latest time
------------------------  ----  ------  -------  -------  ------  -----------------------------
postgresql_rows_seq_read  rows  3       0        51044    51044   2026-08-18T17:31:49.000+08:00
```

**实际现象。** 50,000 行 fixture，报表 HTTP 10,337.634 ms、trace 9,836 ms，顺序读取累计 51,044 行。

### 3.10 FINERACT-1495

**问题、根因与修复。** 历史 interest posting 使用重型 JPA entity 和逐账户 persistence。PR #2027 引入轻量 JDBC projection/data object 与专用 posting service。

```text
2026-08-18T17:33:35.908+08:00  bf4da2c5d9855740b94f99d927263cdf  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/savings-interest  87537 ms
```

**实际现象。** 20 个账户完成时间 87,923.454 ms；`pg_stat_statements` 显示 380 次 `m_savings_account_transaction` INSERT、1,520 次 key-share SELECT，提交率最高 22.5627/s。

### 3.11 FINERACT-1909

**问题、根因与修复。** 同资源的相反批次可造成 PostgreSQL deadlock/并发冲突。PR #3589 为同步命令处理加入有界重试并修正 command-source 事务边界。

```text
opposing_batches=10; successful_batches=3; failed_batches=7
deadlocks_before=0; deadlocks_after=18; deadlocks_delta=18
```

**实际现象。** 10 条 batch trace 多数持续 20–22.5 s，内部结果出现 409 lock/query conflict。Loki 在精确 correlation 下返回 95 条记录（默认展示 20 条，含 ERROR/WARN）。Exporter 的 rollback rate 为 0，说明该单一指标未覆盖内部 savepoint/异常处理，deadlock counter 和日志更有辨识力。

### 3.12 FINERACT-2559

**问题、根因与修复。** `fetchClassificationMappings` 执行并丢弃 `findAllChargeOffReasonsMappings`，随后再执行有效查询。PR #5724 删除无用调用。

```text
2026-08-18T17:37:33.851+08:00  a802443c12fd450bf2535d960e868e3d  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/classification-mappings  1895 ms
```

**实际现象。** 200 次读取在回归镜像中为每次两条相关查询；单请求信号弱，但聚合后表现为确定的额外 SQL 次数。最终 v4 镜像还以新 correlation `replay-2559-8dc88aab-...` 完成路径 smoke（HTTP 200）。

### 3.13 FINERACT-2348

**问题、根因与修复。** `m_loan_amortization_allocation_mapping` 的 `loan_id`、`base_loan_transaction_id`、`amortization_loan_transaction_id` 缺少索引。PR #5085 添加三项索引。

```powershell
python telemetry_api_client.py traces --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:45:56+08:00" --until "2026-08-18T17:46:24+08:00" --correlation-id replay-2348-538c154a-821f-4998-9394-db9f46c53a22-regression
```

```text
2026-08-18T17:46:17.255+08:00  b37bceed7dd5c30dba5137bf3fce3712  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation  2964 ms
```

修复 phase 同命令改用 `...-fixed`：

```text
2026-08-18T17:46:22.588+08:00  653a9cceba35f0f99629cbadcc4e3323  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation  46 ms
```

**实际现象。** 250,000 行中目标 1,000 行；回归计划 `Parallel Seq Scan`，Execution 98.230 ms、API 3,352.013 ms；修复计划 `BitmapAnd` 两个索引，Execution 0.412 ms、API 475.210 ms。

### 3.14 FINERACT-2181

**问题、根因与修复。** pgjdbc 42.7.5 引入上游 metadata 性能退化；Fineract PR #4502 固定回 42.7.4 并约束 Renovate。

```text
2026-08-18T17:39:11.265+08:00  ad6b714e18103b2f007af66c685cd373  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/jdbc-cross-reference  32881 ms
```

**实际现象。** 42.7.5 对 100 relations 返回 188 metadata rows，服务端 31,034 ms、HTTP 33,873 ms。该根因位于上游驱动而非 Fineract query/source。

### 3.15 FINERACT-2455

**问题、根因与修复。** Spring Data 将 `WHERE id IN :ids` 展开为随 cardinality 变化的 SQL；PR #5977 改用稳定的 PostgreSQL `id = ANY (?)` JDBC SQL。

```powershell
python telemetry_api_client.py traces --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:40:14+08:00" --until "2026-08-18T17:40:45+08:00" --correlation-id replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16 --limit 1000
```

```text
Distributed traces exactly matched by replay correlation ID.
count  12

2026-08-18T17:40:41.397+08:00  6f4443c3a14da034157130e26c9d833f  POST /fineract-provider/api/v1/internal/replay/external-events  2228 ms
2026-08-18T17:40:39.023+08:00  312a73aed4ce46f19ea0a3fcde212a7f  POST /fineract-provider/api/v1/internal/replay/external-events  1076 ms
2026-08-18T17:40:35.453+08:00  fedbd90059a139bd231b7728b5058c39  POST /fineract-provider/api/v1/internal/replay/external-events  2107 ms
2026-08-18T17:40:33.731+08:00  e5de2e540bf1073c7f8c96e2d04ef351  POST /fineract-provider/api/v1/internal/replay/external-events  376 ms
2026-08-18T17:40:28.165+08:00  5cc6c8c617db3e80874026c25a6606a1  POST /fineract-provider/api/v1/internal/replay/external-events  4172 ms
```

**实际现象。** batch sizes 1/10/50/100/250，总计 411 events；runner 记录三种归一化 statement shape，计划和执行时间随批次变化。PostgreSQL 18 的归一化会合并部分文本形状，不能仅按显示行数判断计划缓存占用。

### 3.16 FINERACT-2081

**问题、根因与修复。** 这是缺少复合索引，而非物理行顺序改变。PR #4390 的 Liquibase XML 为 `m_calendar_instance(entity_id, entity_type_enum)` 添加 btree 索引。

```powershell
python telemetry_api_client.py database --api-url http://127.0.0.1:18787 --scope fineract-replay-unified --metric rows_seq_read --table m_calendar_instance --since "2026-08-18T17:40:49+08:00" --until "2026-08-18T17:44:48+08:00" --step 15s
```

```text
SUMMARY
Metric                    Unit  Points  Minimum  Maximum   Latest  Latest time
------------------------  ----  ------  -------  --------  ------  -----------------------------
postgresql_rows_seq_read  rows  16      0        20000000  0       2026-08-18T17:44:34.000+08:00
```

```powershell
python telemetry_api_client.py table-detail m_calendar_instance --schema public --api-url http://127.0.0.1:18787
```

```text
INDEXES
Name                                           Unique  Primary  Method  Valid  Ready  Columns (ordered)                 Predicate
---------------------------------------------  ------  -------  ------  -----  -----  --------------------------------  ---------
m_calendar_instance_pkey                       true    true     btree   true   true   ["id"]                            -
FK_m_calendar_m_calendar_instance              false   false    btree   true   true   ["calendar_id"]                   -
idx_m_calendar_instance_entity_id_entity_type  false   false    btree   true   true   ["entity_id","entity_type_enum"]  -
```

**实际现象。** 5,000,000 行 fixture。回归计划 Parallel Seq Scan，过滤约 4,999,999 行，Execution 3311.780 ms；修复后 Index Scan，Execution 0.615 ms。API 三次回归为 11,669.685/2,238.596/2,545.032 ms，修复为 469.423/894.048/962.991 ms。表总大小 575.398 MiB，最终 metadata 明确显示索引有效、ready 且列顺序正确。

## 4. 跨场景可观测性对比

| 回放 | 主异常指标 | 最强二级证据 | 推荐诊断路径 |
| --- | --- | --- | --- |
| 2390 | CPU + 超时 | correlation 日志 | 长请求→循环保护→EMI calculator |
| 2665 | HTTP 500 | NPE source frames | 500 trace→`InterestMethod.fromInt` |
| 2668 | working set / heap | 44 s 模板 trace | 内存上升→模板 endpoint→全租户物化 |
| 2111 | HTTP/SQL 延迟 | 交易数与 trace | 慢贷款 GET→重复 SQL→交易组装 |
| 1678 | DB transaction rate | 100 次 affected call | COB 慢→租户级逾期查询 |
| 1724 | memory / JVM | JMS trace | 批次内存→producer→session 生命周期 |
| 1981 | CPU / latency | 多次贷款创建时间 | schedule 热点→重复公式→memoization |
| 2234 | heap / latency | materialization trace | 对象数→完整集合→selective repository |
| 1926 | rows seq read | 报表 trace | 报表慢→计划/扫描→Liquibase SQL |
| 1495 | job latency / SQL calls | 380 INSERT、1,520 SELECT | 批任务→entity persistence→JDBC fix |
| 1909 | deadlocks / 409 | ERROR/WARN logs | 并发冲突→锁→command retry |
| 2559 | SQL count | 单一读取 trace | 读 QPS→重复 mapping query→丢弃调用 |
| 2348 | seq scan | 回归/修复计划 | 慢 lookup→缺失索引→Bitmap Index |
| 2181 | broad JDBC latency | driver version | 同 SQL/计划→driver 版本 |
| 2455 | planning/statement shape | batch-cardinality traces | job慢→可变 IN→稳定 ANY |
| 2081 | seq rows read | EXPLAIN + table-detail | Calendar API→Seq Scan→复合索引 |

该语料覆盖 CPU、heap/GC、HTTP 5xx、SQL 放大、顺序扫描、计划形状、锁/并发、JMS 资源和 JDBC 驱动。1678/2111/2559 都可能表现为数据库负载升高，仅靠指标难区分，必须结合 endpoint、SQL span 与历史代码。1724 与 2668 都表现为内存压力，但一个是 session 生命周期，另一个是模板对象规模。

## 5. 部署与验证状态

- 回放执行镜像：`apache/fineract:replay-unified-v3-sixteen`，ID `sha256:180da700...`。
- 最终提交后镜像：`apache/fineract:replay-unified-v4-sixteen`，ID/digest `sha256:b8d86d603da741bed3a3a0914e0fe64d6e975831fd9d3cd5665f834e154557ef`，大小 372,060,872 bytes。
- v4 已部署并通过 actuator `UP`；Prometheus 的 Fineract、PostgreSQL exporter、cAdvisor、Prometheus 四个 target 均为 `up=1`。
- PostgreSQL `pg_isready` 正常；Tempo、Loki 为 `ready`；Grafana database 为 `ok`；telemetry API `/healthz` 为 `ok`。
- Fineract v4：0 restart、`OOMKilled=false`。Tempo 历史 restart count 为 1、`OOMKilled=false`，当前 ready。
- v4 上 FINERACT-2559 路径 smoke 返回 HTTP 200，证明 operation-ID 重命名没有改变 replay URL。

## 6. 限制与解释边界

1. 1C/2G VPS 上连续 16 场景会共享 CPU、缓存和数据库状态；窗口值是实测，但不等于独占基准。
2. FINERACT-2390 的目标请求在客户端超时，未得到已完成目标 trace；不得虚构 trace ID。
3. FINERACT-1678 的精确 phase correlation 查询返回 0 trace；服务端返回值和数据库指标仍存在。
4. FINERACT-1724 的短窗口内存回落，不能据此证明长期不可回收；需要更长重复窗口或 session gauge/heap histogram 才能量化泄漏。
5. FINERACT-1909 的 exporter rollback rate 未反映 deadlock；应优先使用 `deadlocks_delta`、409 结果和日志。
6. FINERACT-2348 的统一批次首次失败来自 runner 字典解析错误，修复后同一 VPS 数据库上的回归/修复两阶段均成功；报告采用重跑数据。
7. v4 相比实际回放 v3 仅增加 replay API Java 方法唯一命名与跨平台 runner 修正，不改变 HTTP 路径或历史回归实现；完整 16 场景数据来自 v3，v4 已作实际路径 smoke 和健康验证。


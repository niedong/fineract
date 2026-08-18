# Apache Fineract 十六类历史回归回放与遥测分析报告 V2

> 数据来源：2026-08-18 新执行的完整 16 场景 VPS 回放。所有 correlation ID、Trace ID、时间窗口和 CLI 输出均来自本轮运行；V1 未被覆盖。

## 1. 执行摘要

本轮首先把回放 HTTP client read timeout 与整个 replay process timeout 分别设为 3600 秒。16 个场景均使用新 correlation ID 执行；FINERACT-2390 达到一小时有界上限，其余场景完成或按预期失败。

| 回放 | 本轮主要现象 | 历史根本原因（摘要） | 最强观测证据 | 上游修复（摘要） |
|---|---|---|---|---|
| FINERACT-2390 | 目标 POST 在 3600 秒整段进程上限内仍未返回，runner 以 exit 124 有界终止。CPU 在窗口内最高 77.6933%，JVM heap 最高 78.5672% | 渐进式 EMI 与 outstanding principal 状态不一致，付款横向分配无法取得进展。 | correlation Trace + 场景主指标 | PR #5108 / `b32837e9b` 在 `ProgressiveEMICalculator.calculateLastUnpaidRepaymentPeriodEMI`  |
| FINERACT-2665 | C4698 在 PUT 修改贷款时得到 HTTP 500，回放按预期以 exit 1 结束。Tempo 精确找到 1 条错误 Trace，根请求耗时 1863 ms | 省略的 `interestType` 被读取为 null，最终在 `InterestMethod.fromInt` 自动拆箱时触发 NPE。 | correlation Trace + 场景主指标 | PR #6059 / `9ceb65fda` 在字段缺失时保留既有 schedule 值并安全合并 override。 |
| FINERACT-2668 | 准备了 800 个客户和 80 笔 active loan，随后并发执行 8 次完整模板下载 | 旧模板路径先物化全租户客户与活动贷款，再构建 workbook lookup/VLOOKUP。 | correlation Trace + 场景主指标 | PR #6071 / `ca99db60b` 缩小数据获取与组装范围，避免无条件的全租户对象集合。 |
| FINERACT-2111 | 准备贷款及 180 笔 repayment 后，读取 181 笔交易耗时 1,279 ms。相关 GET Trace 中数据库 span 数量和延迟用于说明逐交易数据读取放大 | 交易 DTO 组装对每笔交易分别查询 relation 与 paid-charge，形成 N+1。 | correlation Trace + 场景主指标 | PR #3997 / `bd19f28cb` 改成批量/预取并按交易关联。 |
| FINERACT-1678 | 回归端点执行 100 次作业式查询，HTTP 200，端到端 4,457.678 ms。该回放以 DB 提交率、Trace 与 runner timing 表示 COB 查询工作量。 | 每笔贷款执行时都调用 `retrieveAllLoansWithOverdueInstallments` 读取并分组全租户数据。 | correlation Trace + 场景主指标 | PR #2542 / `950f6489f` 改用 `retrieveAllOverdueInstallmentsForLoan(loan)`。 |
| FINERACT-1724 | 200 个 batch、每 batch 4 个 event 的处理耗时 9,398 ms（HTTP 9,776.951 ms），heap 从 444,356,128 增至 462,478,432 bytes | `JMSMultiExternalEventProducer` 获取缓存 JMS Session 后未关闭，CachingConnectionFactory 保留孤立资源。 | correlation Trace + 场景主指标 | PR #3081 / `f0d2e9326` 在发送完成后显式关闭 Session。 |
| FINERACT-1981 | 12 期贷款在 3 次累积处理中的耗时分别为 18,193.031、7,625.519、6,202.786 ms，总计 32,021.336 ms | `RepaymentPeriod` 重复计算 rate factor、interest 和 outstanding balance 等依赖公式。 | correlation Trace + 场景主指标 | PR #4103 / `f94e293d1` 引入 `Memo` 与依赖感知缓存。 |
| FINERACT-2234 | 回归 API 执行 100 次循环，HTTP 200、862.736 ms，heap 从 267,466,392 增至 279,667,944 bytes | 多个路径加载完整 `Loan#getLoanTransactions()` 后在 Java 中过滤/聚合。 | correlation Trace + 场景主指标 | PR #4770 / `cb6a15c3d` 以选择性 `LoanTransactionRepository` 查询替代完整集合循环。 |
| FINERACT-1926 | 报表请求 HTTP 200、4,248.464 ms，返回 1 行/1,916 bytes。表顺序读取指标和 Trace 用于定位报表 SQL 路径 | stored report SQL 对 journal entries 与 asset-owner mapping 使用低效 join/aggregation 与谓词。 | correlation Trace + 场景主指标 | PR #3848 / `60b4a618a` 通过 Liquibase migration `0140_trial_balance_with_asset_transfer_upda |
| FINERACT-1495 | 20 个储蓄账户利息处理耗时 2,585.943 ms（服务端 2,390 ms）。pg_stat_statements 显示 380 次交易 INSERT、1,520 次 FK key-share 查询和 20 次账户 UPDATE，形成清晰 SQL 放大证据。 | 旧实现使用重实体/JPA 加载及逐账户持久化。 | correlation Trace + 场景主指标 | PR #2027 / `1a9ab1960` 引入轻量 JDBC projection/data object 与专用 posting service。 |
| FINERACT-1909 | 10 组相反顺序批处理仅 3 组成功、7 组冲突失败，PostgreSQL deadlock 累计增量 19 | 同步命令处理缺少可重试 deadlock 的有界重试，command-source 事务边界也不适合重试。 | correlation Trace + 场景主指标 | PR #3589 / `ee79c58e1` 在 `SynchronousCommandProcessingService` 增加重试并调整事务/异常映射。 |
| FINERACT-2559 | 目标循环执行 200 次，HTTP 200、796.258 ms。DB 提交率与 correlation Trace 表示该路径的重复工作量。 | `fetchClassificationMappings` 调用 `findAllChargeOffReasonsMappings` 后丢弃结果，再执行真正查询。 | correlation Trace + 场景主指标 | PR #5724 / `ee8d0667e`（merge `39e5d52bf`）删除被丢弃的 repository 调用。 |
| FINERACT-2348 | 250,000 行 fixture 下，回归计划为 Parallel Seq Scan，计划执行 48.252 ms | `m_loan_amortization_allocation_mapping` 的 loan 与 transaction 查找列缺少索引。 | correlation Trace + 场景主指标 | PR #5085 / `334da61ed` 用 Liquibase 为三个查找/外键列增加索引。 |
| FINERACT-2181 | 对 100 个 relation 执行 JDBC metadata 读取，返回 188 行，服务端 13,889 ms、HTTP 14,061.26 ms | pgjdbc 42.7.5 存在上游性能回归，根因不在 Fineract 业务查询。 | correlation Trace + 场景主指标 | PR #4502 / `479248433`（merge `83039b498`）固定/降级到 42.7.4 并限制 Renovate。 |
| FINERACT-2455 | 同一真实 external-event 路径按 1/10/50/100/250 batch 执行，100 batch 最慢 3,292.206 ms | Spring Data 将 `WHERE id IN :ids` 展开为随 ids 数量变化的 PostgreSQL SQL。 | correlation Trace + 场景主指标 | PR #5977 / `8edd05ca8`（merge `57fa52e68`）改用稳定的 `id = ANY (?)` 数组参数。 |
| FINERACT-2081 | 5,000,000 行 fixture 下，回归为 Parallel Seq Scan，计划 1,668.632 ms、seq_tup_read=20,000,000 | 表缺少 `(entity_id, entity_type_enum)` 复合索引；这不是物理行顺序改变。 | correlation Trace + 场景主指标 | PR #4390 / `710ba39d9` 的 Liquibase XML 创建 `idx_m_calendar_instance_entity_id_entity_type`， |

## 2. 回放标识

| Replay | 开始时间 | 结束时间 | Correlation ID | Exit | 代表 Trace |
|---|---|---|---|---:|---|
| FINERACT-2390 | 2026-08-18T20:59:25.6496566+08:00 | 2026-08-18T21:59:33.9097764+08:00 | `replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee` | 124 | `无已完成目标 Trace` |
| FINERACT-2665 | 2026-08-18T22:08:35.6257749+08:00 | 2026-08-18T22:13:56.5809274+08:00 | `replay-2665-05f209ef-edc3-481b-ab17-205027004c4d` | 1 | `67d2ab327e6b695e95329ff62c832d6f` |
| FINERACT-2668 | 2026-08-18T22:19:20.8046117+08:00 | 2026-08-18T22:28:08.6551752+08:00 | `replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d` | 0 | `bae641600c69f882ada05c73d1a26a06` |
| FINERACT-2111 | 2026-08-18T22:28:21.2261890+08:00 | 2026-08-18T22:33:07.3813007+08:00 | `replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76` | 0 | `1238e6a19eb626644d8492255a384e26` |
| FINERACT-1678 | 2026-08-18T22:33:34.3156852+08:00 | 2026-08-18T22:33:38.9401083+08:00 | `replay-1678-53e4e3db-db0b-48dc-8973-3efa7e5e4a84` | 0 | `4d85944e0e51f527846f8345ccce98a5` |
| FINERACT-1724 | 2026-08-18T22:33:41.2262459+08:00 | 2026-08-18T22:33:51.1592472+08:00 | `replay-1724-c80ccb94-54d2-4cd7-9388-e8b2240616e6` | 0 | `e79385f013f654dc48859c9feacc6450` |
| FINERACT-1981 | 2026-08-18T22:33:54.8268928+08:00 | 2026-08-18T22:34:33.1072337+08:00 | `replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3` | 0 | `f5b959d0c444c370f2de9831a7bb7cdc` |
| FINERACT-2234 | 2026-08-18T22:34:35.1306706+08:00 | 2026-08-18T22:34:36.1526406+08:00 | `replay-2234-88d6c562-9ef6-4f20-8b79-88f133c2d927` | 0 | `8ff89b14987c553d9d8739fecf9bd953` |
| FINERACT-1926 | 2026-08-18T22:34:38.1689506+08:00 | 2026-08-18T22:34:55.0192831+08:00 | `replay-1926-f9bd4548-e6a7-4e82-8d56-c120a664c811` | 0 | `f3dc88be4e76fd5a2e6c09258161ae39` |
| FINERACT-1495 | 2026-08-18T22:34:57.0057413+08:00 | 2026-08-18T22:35:27.5554874+08:00 | `replay-1495-039291b8-86a9-4a89-8905-06082f954855` | 0 | `d632eef4c3e74be6c95e306ff475035f` |
| FINERACT-1909 | 2026-08-18T22:35:29.5553652+08:00 | 2026-08-18T22:35:46.2738216+08:00 | `replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4` | 0 | `b75b8bf2526128445498a37c5095e0ea` |
| FINERACT-2559 | 2026-08-18T22:35:48.2590749+08:00 | 2026-08-18T22:35:49.2214965+08:00 | `replay-2559-e6d645e2-11ee-46c6-8470-e41c95c169d9` | 0 | `f358b89bd751fc5940b7f554968cb066` |
| FINERACT-2348 | 2026-08-18T22:35:51.2733310+08:00 | 2026-08-18T22:36:06.6655886+08:00 | `replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887` | 0 | `c5513eac09ed7ad55d5ed02d6c9bffbc` |
| FINERACT-2181 | 2026-08-18T22:36:08.6750250+08:00 | 2026-08-18T22:36:22.8962920+08:00 | `replay-2181-27ec2371-b543-4b7e-9436-de7bcbaf39b6` | 0 | `dd75b1e93cb736d5659fcf5d646add31` |
| FINERACT-2455 | 2026-08-18T22:36:24.8670624+08:00 | 2026-08-18T22:36:36.4430896+08:00 | `replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe` | 0 | `0e412aada5bbdd74249e850f56084320` |
| FINERACT-2081 | 2026-08-18T22:36:38.4159477+08:00 | 2026-08-18T22:40:00.1083172+08:00 | `replay-2081-498a834f-76fd-471f-b826-c449034baeec` | 0 | `20e56bdc41a39dcf10149b9bb570a2e3` |

### 3600 秒限制的有效路径

- `telemetry_replay_runner.ps1` 的 `ClientReadTimeoutSeconds` 默认值为 `3600`，运行时导出 `CLIENT_READ_TIMEOUT=3600`。
- `fineract-e2e-tests-core/src/test/resources/fineract-test-application.properties` 将 `CLIENT_READ_TIMEOUT` 映射到 replay/test client。
- `FineractClientConfiguration` 把该值应用到 Feign/HTTP read timeout。
- 同一 runner 的 `TimeoutSeconds` 默认值为 `3600`，控制整个子进程的有界寿命。每个本轮 session 均打印了两项 effective value。

## 3. 分场景证据

## 3.1 FINERACT-2390

### 问题描述

Merchant Issued Refund 在提前还款后的渐进式贷款上长时间不返回并持续占用 CPU。

### 历史根本原因

渐进式 EMI 与 outstanding principal 状态不一致，付款横向分配无法取得进展。

### 上游 PR 如何修复

PR #5108 / `b32837e9b` 在 `ProgressiveEMICalculator.calculateLastUnpaidRepaymentPeriodEMI` 校正最后未付期 EMI，使循环收敛。

### PR 代码变更明细与设计理由

- [PR #5108](https://github.com/apache/fineract/pull/5108) 的生产代码修改集中在 `ProgressiveEMICalculator.calculateLastUnpaidRepaymentPeriodEMI`，并增加 Merchant Issued Refund 回归场景及贷款产品初始化支持。
- 新逻辑先计算 `totalDuePrincipal - totalPaidPrincipal`；若某期 `outstandingPrincipal` 大于该差额，则从 EMI 中扣除超出的 delta，同时保证 EMI 不低于该期已付本金与已付利息之和。
- 这样修改是因为 `LAST_INSTALLMENT` 策略可能造成过量本金已付，但旧 EMI 仍保留较高 outstanding 状态。把 EMI 重新约束到实际未付本金后，横向付款分配每轮都能减少待处理金额，循环才能终止，而不是仅靠超时掩盖问题。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T20:59:25.6496566+08:00`
- 结束：`2026-08-18T21:59:33.9097764+08:00`
- Correlation ID：`replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee`
- Exit code：`124`

### 遥测查询与实际输出

#### CPU

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T20:59:20+08:00 --until 2026-08-18T21:59:38+08:00 --step 15s
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-18T20:59:20.000+08:00                            
end     2026-08-18T21:59:38.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum   Maximum  Latest   Latest time                  
------------------------  -------  ------  --------  -------  -------  -----------------------------
container_cpu_limit_used  percent  242     0.532958  77.7077  75.7688  2026-08-18T21:59:35.000+08:00

SAMPLES
Timestamp                      Value     Valid
-----------------------------  --------  -----
2026-08-18T20:59:20.000+08:00  0.532958  true 
2026-08-18T20:59:35.000+08:00  0.557577  true 
2026-08-18T20:59:50.000+08:00  0.586385  true 
2026-08-18T21:00:05.000+08:00  1.02966   true 
2026-08-18T21:00:20.000+08:00  1.79409   true 
2026-08-18T21:00:35.000+08:00  2.6672    true 
2026-08-18T21:00:50.000+08:00  4.49201   true 
2026-08-18T21:01:05.000+08:00  6.04625   true 
2026-08-18T21:01:20.000+08:00  7.68469   true 
2026-08-18T21:01:35.000+08:00  9.89947   true 
2026-08-18T21:01:50.000+08:00  11.3463   true 
2026-08-18T21:02:05.000+08:00  15.3482   true 
2026-08-18T21:02:20.000+08:00  18.2996   true 
2026-08-18T21:02:35.000+08:00  22.5885   true 
2026-08-18T21:02:50.000+08:00  24.4868   true 
2026-08-18T21:03:05.000+08:00  24.835    true 
2026-08-18T21:03:20.000+08:00  25.2275   true 
2026-08-18T21:03:35.000+08:00  25.6198   true 
2026-08-18T21:03:50.000+08:00  27.7221   true 
2026-08-18T21:04:05.000+08:00  31.28     true 

Showing 20 of 242 samples.
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### 容器内存

```powershell
python telemetry_api_client.py memory --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T20:59:20+08:00 --until 2026-08-18T21:59:38+08:00 --step 15s
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-18T20:59:20.000+08:00                            
end     2026-08-18T21:59:38.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   242     342.023  857.844  393.844  2026-08-18T21:59:35.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T20:59:20.000+08:00  371.883  true 
2026-08-18T20:59:35.000+08:00  376.504  true 
2026-08-18T20:59:50.000+08:00  382.844  true 
2026-08-18T21:00:05.000+08:00  448.926  true 
2026-08-18T21:00:20.000+08:00  472.898  true 
2026-08-18T21:00:35.000+08:00  500.27   true 
2026-08-18T21:00:50.000+08:00  626.059  true 
2026-08-18T21:01:05.000+08:00  676.066  true 
2026-08-18T21:01:20.000+08:00  691.965  true 
2026-08-18T21:01:35.000+08:00  714.043  true 
2026-08-18T21:01:50.000+08:00  721.75   true 
2026-08-18T21:02:05.000+08:00  723.094  true 
2026-08-18T21:02:20.000+08:00  677.094  true 
2026-08-18T21:02:35.000+08:00  618.816  true 
2026-08-18T21:02:50.000+08:00  626.906  true 
2026-08-18T21:03:05.000+08:00  665.184  true 
2026-08-18T21:03:20.000+08:00  745.344  true 
2026-08-18T21:03:35.000+08:00  857.844  true 
2026-08-18T21:03:50.000+08:00  760.973  true 
2026-08-18T21:04:05.000+08:00  720.676  true 

Showing 20 of 242 samples.
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### JVM Heap

```powershell
python telemetry_api_client.py jvm --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T20:59:20+08:00 --until 2026-08-18T21:59:38+08:00 --step 15s
```

实际输出：

```text
Percentage of maximum Fineract JVM heap currently used.

Field   Value                                                                    
------  -------------------------------------------------------------------------
metric  jvm_heap_percent                                                         
unit    percent                                                                  
start   2026-08-18T20:59:20.000+08:00                                            
end     2026-08-18T21:59:38.000+08:00                                            
scope   {"name":"fineract-replay-unified","job":"fineract-replay-unified-server"}

SUMMARY
Metric            Unit     Points  Minimum  Maximum  Latest   Latest time                  
----------------  -------  ------  -------  -------  -------  -----------------------------
jvm_heap_percent  percent  239     31.557   84.9944  68.1896  2026-08-18T21:59:35.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T20:59:20.000+08:00  52.7485  true 
2026-08-18T20:59:35.000+08:00  53.5053  true 
2026-08-18T20:59:50.000+08:00  54.2562  true 
2026-08-18T21:00:05.000+08:00  31.557   true 
2026-08-18T21:00:20.000+08:00  37.7345  true 
2026-08-18T21:00:35.000+08:00  48.9437  true 
2026-08-18T21:00:50.000+08:00  37.4899  true 
2026-08-18T21:01:05.000+08:00  50.0544  true 
2026-08-18T21:01:20.000+08:00  56.8031  true 
2026-08-18T21:01:35.000+08:00  84.9944  true 
2026-08-18T21:01:50.000+08:00  69.296   true 
2026-08-18T21:02:05.000+08:00  61.1211  true 
2026-08-18T21:02:20.000+08:00  71.5468  true 
2026-08-18T21:02:35.000+08:00  63.7828  true 
2026-08-18T21:03:35.000+08:00  42.0067  true 
2026-08-18T21:03:50.000+08:00  51.4762  true 
2026-08-18T21:04:05.000+08:00  52.5679  true 
2026-08-18T21:04:20.000+08:00  34.4756  true 
2026-08-18T21:04:35.000+08:00  48.8175  true 
2026-08-18T21:04:50.000+08:00  42.5291  true 

Showing 20 of 239 samples.
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T20:59:20+08:00 --until 2026-08-18T21:59:38+08:00 --correlation-id replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee --limit 100 --http-method POST --route /fineract-provider/api/v1/loans/{loanId}/transactions
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T20:59:20.000+08:00                                                                                           
end      2026-08-18T21:59:38.000+08:00                                                                                           
count    0                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":"POST","route":"/fineract-provider/api/v1/loans/{loanId}/transaction...

RESULTS
No results.

Showing 0 of 0 results; requested rows start at 1.
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T20:59:20+08:00 --until 2026-08-18T21:59:38+08:00 --correlation-id replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T20:59:20.000+08:00                                                                                           
end      2026-08-18T21:59:38.000+08:00                                                                                           
count    200                                                                                                                     
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T20:59:54.318+08:00  INFO   -         2026-08-18 12:59:54.310 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-18] ...
2026-08-18T20:59:59.332+08:00  INFO   -         2026-08-18 12:59:59.331 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-15] ...
2026-08-18T21:00:01.312+08:00  INFO   -         2026-08-18 13:00:01.312 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-1] ...
2026-08-18T21:00:01.376+08:00  INFO   -         2026-08-18 13:00:01.376 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-14] ...
2026-08-18T21:00:01.456+08:00  INFO   -         2026-08-18 13:00:01.455 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-5] ...
2026-08-18T21:00:01.543+08:00  INFO   -         2026-08-18 13:00:01.543 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-7] ...
2026-08-18T21:00:01.777+08:00  INFO   -         2026-08-18 13:00:01.776 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-8] ...
2026-08-18T21:00:01.878+08:00  INFO   -         2026-08-18 13:00:01.876 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-11] ...
2026-08-18T21:00:01.929+08:00  INFO   -         2026-08-18 13:00:01.929 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-4] ...
2026-08-18T21:00:01.985+08:00  INFO   -         2026-08-18 13:00:01.984 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-18] ...
2026-08-18T21:00:02.069+08:00  INFO   -         2026-08-18 13:00:02.064 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-9] ...
2026-08-18T21:00:02.134+08:00  INFO   -         2026-08-18 13:00:02.133 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-15] ...
2026-08-18T21:00:02.186+08:00  INFO   -         2026-08-18 13:00:02.186 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-1] ...
2026-08-18T21:00:02.240+08:00  INFO   -         2026-08-18 13:00:02.239 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-14] ...
2026-08-18T21:00:02.330+08:00  INFO   -         2026-08-18 13:00:02.329 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-5] ...
2026-08-18T21:00:02.404+08:00  INFO   -         2026-08-18 13:00:02.404 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-7] ...
2026-08-18T21:00:02.474+08:00  INFO   -         2026-08-18 13:00:02.474 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-8] ...
2026-08-18T21:00:02.547+08:00  INFO   -         2026-08-18 13:00:02.546 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-11] ...
2026-08-18T21:00:02.619+08:00  INFO   -         2026-08-18 13:00:02.619 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [nio-8443-exec-4] ...
2026-08-18T21:00:02.714+08:00  INFO   -         2026-08-18 13:00:02.714 - INFO 1 [replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee] [ default] --- [io-8443-exec-18] ...

Showing 20 of 200 results.
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### Java 源码帧

FINERACT-2390 的目标 root span 在 3600 秒上限内仍未完成，因此没有可交给 `source` 的目标 Trace ID。精确查询及真实输出如下：

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T20:59:20+08:00" --until "2026-08-18T21:59:38+08:00" --correlation-id replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee --http-method POST --route "/fineract-provider/api/v1/loans/{loanId}/transactions" --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T20:59:20.000+08:00                                                                                           
end      2026-08-18T21:59:38.000+08:00                                                                                           
count    0                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":"POST","route":"/fineract-provider/api/v1/loans/{loanId}/transaction...

RESULTS
No results.

Showing 0 of 0 results; requested rows start at 1.
```

运行期间使用 `jcmd 1 Thread.print` 检查服务线程，实际活跃调用链包含 `RepaymentPeriod.getCalculatedDueInterest`、`RepaymentPeriod.getUnrecognizedInterest`、`ProgressiveEMICalculator.calculateOutstandingBalance`、`ProgressiveEMICalculator.calculateEMIValueAndRateFactors`、`ProgressiveLoanScheduleGenerator.generate` 与 `LoanScheduleAssembler.assembleLoanScheduleFrom`。这属于运行中 JVM 线程栈，而不是 Tempo exception event，故不伪装成 `telemetry_api_client.py source` 输出。

### 回放中实际观察到的现象

目标 POST 在 3600 秒整段进程上限内仍未返回，runner 以 exit 124 有界终止。CPU 在窗口内最高 77.6933%，JVM heap 最高 78.5672%；目标 route 的已完成 correlation trace 数量仍为 0。运行中 jcmd 线程栈落在 RepaymentPeriod、ProgressiveEMICalculator、ProgressiveLoanScheduleGenerator 与 LoanScheduleAssembler 调用链。之后仅重启 Fineract 服务完成恢复，未发生 OOM。

### 诊断链

场景主指标异常 → `replay-2390-8e0542c9-703c-424e-987c-e623a0c431ee` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.2 FINERACT-2665

### 问题描述

稀疏贷款修改请求返回 HTTP 500，业务修改失败。

### 历史根本原因

省略的 `interestType` 被读取为 null，最终在 `InterestMethod.fromInt` 自动拆箱时触发 NPE。

### 上游 PR 如何修复

PR #6059 / `9ceb65fda` 在字段缺失时保留既有 schedule 值并安全合并 override。

### PR 代码变更明细与设计理由

- [PR #6059](https://github.com/apache/fineract/pull/6059) 修改 `LoanAssemblerImpl` 与 `LoanAccountConfiguration`，并新增 `LoanOverrideFields` 回归测试。
- `LoanAssemblerImpl` 不再把稀疏 PUT JSON 重新交给 `LoanScheduleCalculationPlatformService.calculateLoanSchedule`；它先让 `loan.modifyApplication` 合并已提供字段，再通过 `LoanUtilService.buildScheduleGeneratorDTO` 与 `LoanScheduleService.regenerateRepaymentSchedule` 从贷款当前完整状态重建计划。
- 重建前后各调用一次 `LoanChargeService.recalculateAllCharges`，随后重处理 accrual。原因是省略字段应沿用实体已有值，而不应在解析请求时变成 null；同时百分比费用必须先按新基数更新、再按新计划校正，才能避免修复 NPE 后留下费用不一致。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:08:35.6257749+08:00`
- 结束：`2026-08-18T22:13:56.5809274+08:00`
- Correlation ID：`replay-2665-05f209ef-edc3-481b-ab17-205027004c4d`
- Exit code：`1`

### 遥测查询与实际输出

#### CPU

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:08:30+08:00 --until 2026-08-18T22:14:01+08:00 --step 15s
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-18T22:08:30.000+08:00                            
end     2026-08-18T22:14:01.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  23      11.4586  45.8784  19.4487  2026-08-18T22:14:00.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:08:30.000+08:00  45.8784  true 
2026-08-18T22:08:45.000+08:00  43.1229  true 
2026-08-18T22:09:00.000+08:00  39.8094  true 
2026-08-18T22:09:15.000+08:00  36.1034  true 
2026-08-18T22:09:30.000+08:00  32.3856  true 
2026-08-18T22:09:45.000+08:00  29.8985  true 
2026-08-18T22:10:00.000+08:00  27.0051  true 
2026-08-18T22:10:15.000+08:00  22.6822  true 
2026-08-18T22:10:30.000+08:00  20.3174  true 
2026-08-18T22:10:45.000+08:00  16.9549  true 
2026-08-18T22:11:00.000+08:00  14.9242  true 
2026-08-18T22:11:15.000+08:00  16.292   true 
2026-08-18T22:11:30.000+08:00  15.6175  true 
2026-08-18T22:11:45.000+08:00  14.4031  true 
2026-08-18T22:12:00.000+08:00  11.6879  true 
2026-08-18T22:12:15.000+08:00  11.4586  true 
2026-08-18T22:12:30.000+08:00  11.628   true 
2026-08-18T22:12:45.000+08:00  11.7963  true 
2026-08-18T22:13:00.000+08:00  11.9023  true 
2026-08-18T22:13:15.000+08:00  12.452   true 

Showing 20 of 23 samples.
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:08:30+08:00 --until 2026-08-18T22:14:01+08:00 --correlation-id replay-2665-05f209ef-edc3-481b-ab17-205027004c4d --limit 100 --http-status 500
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:08:30.000+08:00                                                                                           
end      2026-08-18T22:14:01.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":500,"http_method":null,"route":null,"correlation_id":"replay-2665-05f209ef-edc3-481b-ab...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                Duration Ms  Span Status                   Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------  -----------  ----------------------------  ------------------
2026-08-18T22:13:53.056+08:00  67d2ab327e6b695e95329ff62c832d6f  fineract-replay-unified  PUT /fineract-provider/api/v1/loans/{loanId}  1863         {"code":"STATUS_CODE_ERROR"}  1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 67d2ab327e6b695e95329ff62c832d6f --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  79   

SPANS
Start Time                     Service                  Name                                                                    Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ----------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:13:53.056+08:00  fineract-replay-unified  PUT /fineract-provider/api/v1/loans/{loanId}                            1863.39      wk57RPDaAHI=  -             
2026-08-18T22:13:53.057+08:00  fineract-replay-unified  SELECT fineract_tenants                                                 1.83797      /2aOrY6oHCo=  wk57RPDaAHI=  
2026-08-18T22:13:53.060+08:00  fineract-replay-unified  SELECT fineract_default                                                 2.89076      Q3eu99+qVX4=  aT2RmfNDV3c=  
2026-08-18T22:13:53.060+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             6.79016      aT2RmfNDV3c=  wk57RPDaAHI=  
2026-08-18T22:13:53.063+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 1.15715      mdfQe24MLFg=  aT2RmfNDV3c=  
2026-08-18T22:13:53.067+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                                 1.32134      HMlAE6yGXjA=  BAS1l3aFKBU=  
2026-08-18T22:13:53.067+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                          1.84876      BAS1l3aFKBU=  wk57RPDaAHI=  
2026-08-18T22:13:53.071+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.578106     Sq4yMvxrPzQ=  Vl63Pn45OLU=  
2026-08-18T22:13:53.071+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                    5.21144      Vl63Pn45OLU=  wk57RPDaAHI=  
2026-08-18T22:13:53.073+08:00  fineract-replay-unified  SELECT fineract_default                                                 2.52804      g4eHAOo/mGk=  Vl63Pn45OLU=  
2026-08-18T22:13:53.110+08:00  fineract-replay-unified  ProgressiveLoanModelRepository.findLoanIdsRequiringModelRecalculation   51.6935      +C93k9vlaGs=  wk57RPDaAHI=  
2026-08-18T22:13:53.149+08:00  fineract-replay-unified  SELECT fineract_default                                                 12.3909      Hs+siXr2gLU=  +C93k9vlaGs=  
2026-08-18T22:13:53.164+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.887565     1EDCniPqgdM=  g0fedYDe8/Q=  
2026-08-18T22:13:53.164+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             1.40595      g0fedYDe8/Q=  wk57RPDaAHI=  
2026-08-18T22:13:53.170+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             1.68943      KMMAJzMcJwM=  wk57RPDaAHI=  
2026-08-18T22:13:53.172+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.349716     cvXLa6a+N2I=  KMMAJzMcJwM=  
2026-08-18T22:13:53.174+08:00  fineract-replay-unified  SELECT fineract_default.job                                             0.269826     mr5WOHt0KT4=  wk57RPDaAHI=  
2026-08-18T22:13:53.175+08:00  fineract-replay-unified  SELECT fineract_default.m_portfolio_command_source                      18.8435      6tk9foPqprM=  A1QAQUGY6OQ=  
2026-08-18T22:13:53.175+08:00  fineract-replay-unified  CommandSourceRepository.findByActionNameAndEntityNameAndIdempotencyKey  19.4037      A1QAQUGY6OQ=  wk57RPDaAHI=  
2026-08-18T22:13:53.194+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             0.483097     p9qLDBXbqUs=  wk57RPDaAHI=  

Showing 20 of 79 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:08:30+08:00 --until 2026-08-18T22:14:01+08:00 --correlation-id replay-2665-05f209ef-edc3-481b-ab17-205027004c4d --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:08:30.000+08:00                                                                                           
end      2026-08-18T22:14:01.000+08:00                                                                                           
count    200                                                                                                                     
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2665-05f209ef-edc3-481b-ab17-205027004c4d","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:10:58.220+08:00  INFO   -         2026-08-18 14:10:58.219 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-4] ...
2026-08-18T22:10:59.149+08:00  INFO   -         2026-08-18 14:10:59.149 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-10] ...
2026-08-18T22:10:59.588+08:00  INFO   -         2026-08-18 14:10:59.587 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-14] ...
2026-08-18T22:10:59.735+08:00  INFO   -         2026-08-18 14:10:59.735 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-13] ...
2026-08-18T22:10:59.894+08:00  INFO   -         2026-08-18 14:10:59.893 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-5] ...
2026-08-18T22:11:00.065+08:00  INFO   -         2026-08-18 14:11:00.064 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-8] ...
2026-08-18T22:11:00.247+08:00  INFO   -         2026-08-18 14:11:00.247 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-6] ...
2026-08-18T22:11:00.376+08:00  INFO   -         2026-08-18 14:11:00.373 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-12] ...
2026-08-18T22:11:00.456+08:00  INFO   -         2026-08-18 14:11:00.455 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-15] ...
2026-08-18T22:11:00.550+08:00  INFO   -         2026-08-18 14:11:00.550 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-3] ...
2026-08-18T22:11:00.651+08:00  INFO   -         2026-08-18 14:11:00.650 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-2] ...
2026-08-18T22:11:00.986+08:00  INFO   -         2026-08-18 14:11:00.986 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-11] ...
2026-08-18T22:11:01.120+08:00  INFO   -         2026-08-18 14:11:01.118 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-9] ...
2026-08-18T22:11:01.234+08:00  INFO   -         2026-08-18 14:11:01.231 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-7] ...
2026-08-18T22:11:01.370+08:00  INFO   -         2026-08-18 14:11:01.368 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-4] ...
2026-08-18T22:11:01.503+08:00  INFO   -         2026-08-18 14:11:01.502 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-4] ...
2026-08-18T22:11:01.673+08:00  INFO   -         2026-08-18 14:11:01.672 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-10] ...
2026-08-18T22:11:01.785+08:00  INFO   -         2026-08-18 14:11:01.785 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-14] ...
2026-08-18T22:11:01.877+08:00  INFO   -         2026-08-18 14:11:01.877 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [io-8443-exec-13] ...
2026-08-18T22:11:02.010+08:00  INFO   -         2026-08-18 14:11:02.009 - INFO 1 [replay-2665-05f209ef-edc3-481b-ab17-205027004c4d] [ default] --- [nio-8443-exec-5] ...

Showing 20 of 200 results.
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### Java 源码帧

```powershell
python telemetry_api_client.py source --symbol-prefix org.apache.fineract 67d2ab327e6b695e95329ff62c832d6f --api-url http://1.14.96.57:8787
```

实际输出：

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
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:94)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...modifyLoanApplication(LoansApiResource.java:1332)
    at org.apache.fineract...modifyLoanApplication(LoansApiResource.java:603)
    at org.apache.fineract...doFilterInternal(IdempotencyStoreFilter.java:57)
    at org.apache.fineract...proceed(COBApiFilter.java:92)
    at org.apache.fineract...doFilterInternal(COBApiFilter.java:72)
    at org.apache.fineract...proceed(ProgressiveLoanModelCheckerFilter.java:61)
Showing 20 of 27 frames.
```

第一条有效 Fineract 帧给出最直接的源码入口，但根本原因仍以历史 PR/修复 diff 为准。

### 回放中实际观察到的现象

C4698 在 PUT 修改贷款时得到 HTTP 500，回放按预期以 exit 1 结束。Tempo 精确找到 1 条错误 Trace，根请求耗时 1863 ms；source 从 InterestMethod.fromInt(InterestMethod.java:45) 开始返回 27 个 Fineract 帧。

### 诊断链

场景主指标异常 → `replay-2665-05f209ef-edc3-481b-ab17-205027004c4d` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.3 FINERACT-2668

### 问题描述

贷款还款 XLSX 模板在大租户上变慢并抬高 JVM/container 内存。

### 历史根本原因

旧模板路径先物化全租户客户与活动贷款，再构建 workbook lookup/VLOOKUP。

### 上游 PR 如何修复

PR #6071 / `ca99db60b` 缩小数据获取与组装范围，避免无条件的全租户对象集合。

### PR 代码变更明细与设计理由

- [PR #6071](https://github.com/apache/fineract/pull/6071) 新增 `LookupMode`，扩展 `LoansApiResource.getLoanRepaymentTemplate` 的 `includeLookups` 参数，并修改 `BulkImportWorkbookPopulatorServiceImpl` 与 `LoanRepaymentWorkbookPopulator`。
- `LookupMode.EXCLUDE` 生成 lean workbook：保留固定列位置和小型 Extras sheet，但跳过 tenant-wide office/client/loan lookup sheets、级联下拉框及 VLOOKUP；用户直接输入贷款 account number。默认 `INCLUDE` 仍保持兼容行为。
- 导入处理器本来就按固定列及 account number 解析，并不读取这些大型 lookup sheets。因此按需省略 lookup 能从源头避免抓取、物化并写入全租户对象，而不是在 JVM 已分配大集合后才尝试释放内存。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:19:20.8046117+08:00`
- 结束：`2026-08-18T22:28:08.6551752+08:00`
- Correlation ID：`replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d`
- Exit code：`0`

### 遥测查询与实际输出

#### Working Set

```powershell
python telemetry_api_client.py memory --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:19:15+08:00 --until 2026-08-18T22:28:13+08:00 --step 15s
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-18T22:19:15.000+08:00                            
end     2026-08-18T22:28:13.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   36      391.918  786.816  439.191  2026-08-18T22:28:00.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:19:15.000+08:00  394.434  true 
2026-08-18T22:19:30.000+08:00  391.918  true 
2026-08-18T22:19:45.000+08:00  398.617  true 
2026-08-18T22:20:00.000+08:00  449.742  true 
2026-08-18T22:20:15.000+08:00  561.047  true 
2026-08-18T22:20:30.000+08:00  663.945  true 
2026-08-18T22:20:45.000+08:00  675.527  true 
2026-08-18T22:21:00.000+08:00  723.699  true 
2026-08-18T22:21:15.000+08:00  735.578  true 
2026-08-18T22:21:30.000+08:00  786.816  true 
2026-08-18T22:21:45.000+08:00  753.203  true 
2026-08-18T22:22:00.000+08:00  672.602  true 
2026-08-18T22:22:15.000+08:00  711.758  true 
2026-08-18T22:22:30.000+08:00  726.391  true 
2026-08-18T22:22:45.000+08:00  631.184  true 
2026-08-18T22:23:00.000+08:00  752.52   true 
2026-08-18T22:23:15.000+08:00  739.395  true 
2026-08-18T22:23:30.000+08:00  678.117  true 
2026-08-18T22:23:45.000+08:00  632.945  true 
2026-08-18T22:24:00.000+08:00  523.742  true 

Showing 20 of 36 samples.
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### JVM Heap

```powershell
python telemetry_api_client.py jvm --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:19:15+08:00 --until 2026-08-18T22:28:13+08:00 --step 15s
```

实际输出：

```text
Percentage of maximum Fineract JVM heap currently used.

Field   Value                                                                    
------  -------------------------------------------------------------------------
metric  jvm_heap_percent                                                         
unit    percent                                                                  
start   2026-08-18T22:19:15.000+08:00                                            
end     2026-08-18T22:28:13.000+08:00                                            
scope   {"name":"fineract-replay-unified","job":"fineract-replay-unified-server"}

SUMMARY
Metric            Unit     Points  Minimum  Maximum  Latest   Latest time                  
----------------  -------  ------  -------  -------  -------  -----------------------------
jvm_heap_percent  percent  27      29.6787  83.95    54.1324  2026-08-18T22:28:00.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:19:15.000+08:00  60.8447  true 
2026-08-18T22:19:30.000+08:00  61.7548  true 
2026-08-18T22:19:45.000+08:00  62.6705  true 
2026-08-18T22:20:00.000+08:00  68.5717  true 
2026-08-18T22:20:15.000+08:00  52.9018  true 
2026-08-18T22:20:30.000+08:00  83.95    true 
2026-08-18T22:21:45.000+08:00  45.4268  true 
2026-08-18T22:22:00.000+08:00  59.1988  true 
2026-08-18T22:23:00.000+08:00  44.6985  true 
2026-08-18T22:23:15.000+08:00  39.1337  true 
2026-08-18T22:23:30.000+08:00  39.2457  true 
2026-08-18T22:23:45.000+08:00  57.7351  true 
2026-08-18T22:24:00.000+08:00  54.8308  true 
2026-08-18T22:24:15.000+08:00  59.0802  true 
2026-08-18T22:24:30.000+08:00  46.7003  true 
2026-08-18T22:24:45.000+08:00  55.4004  true 
2026-08-18T22:25:30.000+08:00  29.6787  true 
2026-08-18T22:25:45.000+08:00  40.8804  true 
2026-08-18T22:26:00.000+08:00  49.577   true 
2026-08-18T22:26:15.000+08:00  30.8034  true 

Showing 20 of 27 samples.
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:19:15+08:00 --until 2026-08-18T22:28:13+08:00 --correlation-id replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d --limit 100 --http-method GET --route /fineract-provider/api/v1/loans/repayments/downloadtemplate
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:19:15.000+08:00                                                                                           
end      2026-08-18T22:28:13.000+08:00                                                                                           
count    8                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":"GET","route":"/fineract-provider/api/v1/loans/repayments/downloadte...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:26:44.370+08:00  b3de3bf4a3f18db79dded234a7bfd511  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59379        {}           1                 
2026-08-18T22:26:44.370+08:00  0b1d3161e191b7cc5f7da9e64b0773c2  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59378        {}           1                 
2026-08-18T22:26:44.369+08:00  1bc5f43eae85aaf1ce3bcd388212e08e  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59380        {}           1                 
2026-08-18T22:26:44.361+08:00  e5c32a634111621f215e2e99499ccae0  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59389        {}           1                 
2026-08-18T22:26:44.353+08:00  eaaafb38fa096f5f9a36cff7b8d56bb1  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59396        {}           1                 
2026-08-18T22:26:44.338+08:00  4a6859c9a626dca0856bd281dd84e196  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59412        {}           1                 
2026-08-18T22:26:44.316+08:00  dd452b0c26584701f70e69952a5d6c93  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59434        {}           1                 
2026-08-18T22:26:44.224+08:00  bae641600c69f882ada05c73d1a26a06  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59524        {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace bae641600c69f882ada05c73d1a26a06 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  517  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:26:44.224+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  59524.6      n92Wv8qk2Fw=  -             
2026-08-18T22:26:44.227+08:00  fineract-replay-unified  SELECT fineract_tenants                                          1.20955      VXKUhQbowQM=  n92Wv8qk2Fw=  
2026-08-18T22:26:44.228+08:00  fineract-replay-unified  SELECT fineract_default                                          1.74343      DsynUYBV6Q0=  ifN/EmsMnpw=  
2026-08-18T22:26:44.228+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      2.745        ifN/EmsMnpw=  n92Wv8qk2Fw=  
2026-08-18T22:26:44.230+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.537789     65RvECC4mVE=  ifN/EmsMnpw=  
2026-08-18T22:26:44.231+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                          3.40864      u9Pi3F5ibcs=  7UbdMGS+YvE=  
2026-08-18T22:26:44.231+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                   3.60391      7UbdMGS+YvE=  n92Wv8qk2Fw=  
2026-08-18T22:26:44.235+08:00  fineract-replay-unified  SELECT fineract_default                                          5.68748      Ru31QPI5j1w=  Qyp0YJIuRSk=  
2026-08-18T22:26:44.235+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             12.9405      Qyp0YJIuRSk=  n92Wv8qk2Fw=  
2026-08-18T22:26:44.241+08:00  fineract-replay-unified  SELECT fineract_default                                          6.59816      uWZ+IpxG32s=  Qyp0YJIuRSk=  
2026-08-18T22:26:50.491+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      2.25953      KpoGDB1OI7w=  n92Wv8qk2Fw=  
2026-08-18T22:26:50.491+08:00  fineract-replay-unified  SELECT fineract_default                                          0.929145     i/B+yF4Ds7g=  KpoGDB1OI7w=  
2026-08-18T22:26:50.492+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          1.27219      3m1EiqqW43w=  KpoGDB1OI7w=  
2026-08-18T22:26:50.539+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.757623     KPzh4qQzoVU=  n92Wv8qk2Fw=  
2026-08-18T22:26:50.539+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.722677     31oZ/cnMr5Y=  KPzh4qQzoVU=  
2026-08-18T22:26:50.541+08:00  fineract-replay-unified  SELECT fineract_default.m_fund                                   0.977605     DJ8IWdl+r5U=  n92Wv8qk2Fw=  
2026-08-18T22:26:50.549+08:00  fineract-replay-unified  PaymentTypeRepository.findAllByOrderByPositionAsc                7.14645      j2oCo6zem1A=  n92Wv8qk2Fw=  
2026-08-18T22:26:50.555+08:00  fineract-replay-unified  SELECT fineract_default.m_payment_type                           1.10375      vcVwj5xinq4=  j2oCo6zem1A=  
2026-08-18T22:26:50.583+08:00  fineract-replay-unified  SELECT fineract_default.m_currency                               10.0615      lwQWyzARKVk=  n92Wv8qk2Fw=  
2026-08-18T22:26:50.740+08:00  fineract-replay-unified  SELECT fineract_default                                          3.97493      6TDo6JQy5Pk=  n92Wv8qk2Fw=  

Showing 20 of 517 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:19:15+08:00 --until 2026-08-18T22:28:13+08:00 --correlation-id replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:19:15.000+08:00                                                                                           
end      2026-08-18T22:28:13.000+08:00                                                                                           
count    200                                                                                                                     
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:19:44.586+08:00  INFO   -         2026-08-18 14:19:44.584 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-12] ...
2026-08-18T22:19:45.944+08:00  INFO   -         2026-08-18 14:19:45.944 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-5] ...
2026-08-18T22:19:46.570+08:00  INFO   -         2026-08-18 14:19:46.570 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-24] ...
2026-08-18T22:19:46.861+08:00  INFO   -         2026-08-18 14:19:46.860 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-6] ...
2026-08-18T22:19:47.117+08:00  INFO   -         2026-08-18 14:19:47.116 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-20] ...
2026-08-18T22:19:47.292+08:00  INFO   -         2026-08-18 14:19:47.291 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-3] ...
2026-08-18T22:19:47.382+08:00  INFO   -         2026-08-18 14:19:47.382 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-7] ...
2026-08-18T22:19:47.518+08:00  INFO   -         2026-08-18 14:19:47.516 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-17] ...
2026-08-18T22:19:47.683+08:00  INFO   -         2026-08-18 14:19:47.683 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-18] ...
2026-08-18T22:19:47.895+08:00  INFO   -         2026-08-18 14:19:47.894 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-19] ...
2026-08-18T22:19:48.121+08:00  INFO   -         2026-08-18 14:19:48.119 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-8] ...
2026-08-18T22:19:48.254+08:00  INFO   -         2026-08-18 14:19:48.254 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-12] ...
2026-08-18T22:19:48.401+08:00  INFO   -         2026-08-18 14:19:48.400 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-23] ...
2026-08-18T22:19:48.471+08:00  INFO   -         2026-08-18 14:19:48.470 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-5] ...
2026-08-18T22:19:48.560+08:00  INFO   -         2026-08-18 14:19:48.559 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-24] ...
2026-08-18T22:19:48.634+08:00  INFO   -         2026-08-18 14:19:48.633 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-6] ...
2026-08-18T22:19:48.740+08:00  INFO   -         2026-08-18 14:19:48.739 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-20] ...
2026-08-18T22:19:48.824+08:00  INFO   -         2026-08-18 14:19:48.823 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-3] ...
2026-08-18T22:19:48.909+08:00  INFO   -         2026-08-18 14:19:48.909 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [nio-8443-exec-7] ...
2026-08-18T22:19:48.981+08:00  INFO   -         2026-08-18 14:19:48.980 - INFO 1 [replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d] [ default] --- [io-8443-exec-17] ...

Showing 20 of 200 results.
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

准备了 800 个客户和 80 笔 active loan，随后并发执行 8 次完整模板下载；并发阶段耗时 79,514 ms，总响应 13,918,208 bytes。内存、heap 与长 GET trace 共同描述模板物化压力，容器未 OOM/重启。

### 诊断链

场景主指标异常 → `replay-2668-0c157129-f7b5-4668-ba3d-11d21c54e79d` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.4 FINERACT-2111

### 问题描述

读取含长交易历史的贷款时 SQL 数和 HTTP 延迟随交易数增长。

### 历史根本原因

交易 DTO 组装对每笔交易分别查询 relation 与 paid-charge，形成 N+1。

### 上游 PR 如何修复

PR #3997 / `bd19f28cb` 改成批量/预取并按交易关联。

### PR 代码变更明细与设计理由

- [PR #3997](https://github.com/apache/fineract/pull/3997) 新增 `LoanChargePaidByMapper`、`LoanChargePaidByReadService`、`LoanTransactionReadService` 与 `LoanTransactionRelationReadService`，并重写 `LoanReadPlatformServiceImpl` 的交易装配路径。
- 旧代码在 `for (LoanTransactionData transaction ...)` 中逐笔读取 transaction relations 与 charge-paid-by。新代码先收集所有 transaction IDs，以两次集合查询批量取回关系和费用，再在内存中按 transaction ID 关联。
- 查询次数因此从随交易数增长的约 `2N` 次降为固定数量的批量查询。修改直接消除 N+1 的数据库往返与重复 SQL 解析，所以长交易历史的 API 延迟和 SQL span 数会同步下降。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:28:21.2261890+08:00`
- 结束：`2026-08-18T22:33:07.3813007+08:00`
- Correlation ID：`replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76`
- Exit code：`0`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --metric commits_rate --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:28:16+08:00 --until 2026-08-18T22:33:12+08:00 --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T22:28:16.000+08:00                                                                                           
end     2026-08-18T22:33:12.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  20      47.2169  181.495  165.769  2026-08-18T22:33:01.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:28:16.000+08:00  181.495  true 
2026-08-18T22:28:31.000+08:00  168.885  true 
2026-08-18T22:28:46.000+08:00  152.803  true 
2026-08-18T22:29:01.000+08:00  138.2    true 
2026-08-18T22:29:16.000+08:00  123.688  true 
2026-08-18T22:29:31.000+08:00  104.031  true 
2026-08-18T22:29:46.000+08:00  102.146  true 
2026-08-18T22:30:01.000+08:00  102.464  true 
2026-08-18T22:30:16.000+08:00  102.464  true 
2026-08-18T22:30:31.000+08:00  101.661  true 
2026-08-18T22:30:46.000+08:00  97.7898  true 
2026-08-18T22:31:01.000+08:00  87.6542  true 
2026-08-18T22:31:16.000+08:00  73.7288  true 
2026-08-18T22:31:31.000+08:00  56.0475  true 
2026-08-18T22:31:46.000+08:00  47.2169  true 
2026-08-18T22:32:01.000+08:00  56.6983  true 
2026-08-18T22:32:16.000+08:00  81.0814  true 
2026-08-18T22:32:31.000+08:00  89.3864  true 
2026-08-18T22:32:46.000+08:00  115.878  true 
2026-08-18T22:33:01.000+08:00  165.769  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:28:16+08:00 --until 2026-08-18T22:33:12+08:00 --correlation-id replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76 --limit 100 --http-method GET --route /fineract-provider/api/v1/loans/{loanId}
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:28:16.000+08:00                                                                                           
end      2026-08-18T22:33:12.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":"GET","route":"/fineract-provider/api/v1/loans/{loanId}","correlatio...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:33:03.377+08:00  1238e6a19eb626644d8492255a384e26  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}  1189         {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 1238e6a19eb626644d8492255a384e26 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  393  

SPANS
Start Time                     Service                  Name                                                                                                                     Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  -----------------------------------------------------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:33:03.377+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}                                                                             1189.01      g5eR4gCN3+c=  -             
2026-08-18T22:33:03.378+08:00  fineract-replay-unified  SELECT fineract_tenants                                                                                                  0.213551     Dg4mcbU3Aig=  g5eR4gCN3+c=  
2026-08-18T22:33:03.379+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.120867     DUjinYi6Gw4=  NczhNnoMkAE=  
2026-08-18T22:33:03.379+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                                                                                  0.083157     2tBTKedo7ns=  ZxKny2kN7iM=  
2026-08-18T22:33:03.379+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  0.204563     yNiOrJWGPhQ=  U9R+dcbzbKs=  
2026-08-18T22:33:03.379+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.22377      NczhNnoMkAE=  g5eR4gCN3+c=  
2026-08-18T22:33:03.379+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                                                                           0.226265     ZxKny2kN7iM=  g5eR4gCN3+c=  
2026-08-18T22:33:03.379+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                                                                     0.560121     U9R+dcbzbKs=  g5eR4gCN3+c=  
2026-08-18T22:33:03.380+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  0.197421     r03D4lYZckE=  U9R+dcbzbKs=  
2026-08-18T22:33:03.442+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.230072     AIvSTnH0ks8=  N41MuiF/+m8=  
2026-08-18T22:33:03.442+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.430027     N41MuiF/+m8=  g5eR4gCN3+c=  
2026-08-18T22:33:03.443+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.09544      44Kq/zz1npk=  wtFu0em/jNY=  
2026-08-18T22:33:03.443+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.131508     wtFu0em/jNY=  g5eR4gCN3+c=  
2026-08-18T22:33:03.444+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  1.17353      v1tQ+cAooTM=  g5eR4gCN3+c=  
2026-08-18T22:33:03.445+08:00  fineract-replay-unified  LoanRepository.getReferenceById                                                                                          24.6172      eebaG7GMILA=  g5eR4gCN3+c=  
2026-08-18T22:33:03.470+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_delinquency_tag_history                                                                   0.26601      7q2IVCBrkCk=  ec/fUJBLWFY=  
2026-08-18T22:33:03.470+08:00  fineract-replay-unified  LoanDelinquencyTagHistoryRepository.findByLoanAndLiftedOnDate                                                            0.664227     ec/fUJBLWFY=  g5eR4gCN3+c=  
2026-08-18T22:33:03.477+08:00  fineract-replay-unified  LoanRepaymentScheduleInstallmentRepository.countLoanRepaymentScheduleInstallmentsByLoan_IdAndAdditionalAndIsDownPayment  48.4947      yG8G8yZvJnM=  g5eR4gCN3+c=  
2026-08-18T22:33:03.504+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  1.1842       xF8JyxlN5DM=  yG8G8yZvJnM=  
2026-08-18T22:33:03.527+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.326163     A3/0L/RqDsA=  g5eR4gCN3+c=  

Showing 20 of 393 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:28:16+08:00 --until 2026-08-18T22:33:12+08:00 --correlation-id replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:28:16.000+08:00                                                                                           
end      2026-08-18T22:33:12.000+08:00                                                                                           
count    200                                                                                                                     
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:28:42.201+08:00  INFO   -         2026-08-18 14:28:42.200 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [nio-8443-exec-8] ...
2026-08-18T22:28:42.319+08:00  INFO   -         2026-08-18 14:28:42.318 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-12] ...
2026-08-18T22:28:42.488+08:00  INFO   -         2026-08-18 14:28:42.487 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-24] ...
2026-08-18T22:28:42.554+08:00  INFO   -         2026-08-18 14:28:42.553 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-30] ...
2026-08-18T22:28:42.621+08:00  INFO   -         2026-08-18 14:28:42.620 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-26] ...
2026-08-18T22:28:42.685+08:00  INFO   -         2026-08-18 14:28:42.684 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [nio-8443-exec-3] ...
2026-08-18T22:28:42.724+08:00  INFO   -         2026-08-18 14:28:42.723 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-28] ...
2026-08-18T22:28:42.764+08:00  INFO   -         2026-08-18 14:28:42.762 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-27] ...
2026-08-18T22:28:42.807+08:00  INFO   -         2026-08-18 14:28:42.807 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [nio-8443-exec-5] ...
2026-08-18T22:28:42.849+08:00  INFO   -         2026-08-18 14:28:42.848 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-23] ...
2026-08-18T22:28:42.892+08:00  INFO   -         2026-08-18 14:28:42.892 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [nio-8443-exec-6] ...
2026-08-18T22:28:42.922+08:00  INFO   -         2026-08-18 14:28:42.921 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-29] ...
2026-08-18T22:28:43.009+08:00  INFO   -         2026-08-18 14:28:43.009 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-17] ...
2026-08-18T22:28:43.048+08:00  INFO   -         2026-08-18 14:28:43.047 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-18] ...
2026-08-18T22:28:43.094+08:00  INFO   -         2026-08-18 14:28:43.093 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-25] ...
2026-08-18T22:28:43.137+08:00  INFO   -         2026-08-18 14:28:43.137 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-20] ...
2026-08-18T22:28:43.165+08:00  INFO   -         2026-08-18 14:28:43.165 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [nio-8443-exec-8] ...
2026-08-18T22:28:43.202+08:00  INFO   -         2026-08-18 14:28:43.202 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-12] ...
2026-08-18T22:28:43.245+08:00  INFO   -         2026-08-18 14:28:43.245 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-24] ...
2026-08-18T22:28:43.296+08:00  INFO   -         2026-08-18 14:28:43.296 - INFO 1 [replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76] [ default] --- [io-8443-exec-30] ...

Showing 20 of 200 results.
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

准备贷款及 180 笔 repayment 后，读取 181 笔交易耗时 1,279 ms。相关 GET Trace 中数据库 span 数量和延迟用于说明逐交易数据读取放大；回放正常退出。

### 诊断链

场景主指标异常 → `replay-2111-73811b6a-2242-4059-b63f-a797f7c56c76` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.5 FINERACT-1678

### 问题描述

Apply Charge to Overdue Loans 的 per-loan COB 步骤随租户总贷款数放大。

### 历史根本原因

每笔贷款执行时都调用 `retrieveAllLoansWithOverdueInstallments` 读取并分组全租户数据。

### 上游 PR 如何修复

PR #2542 / `950f6489f` 改用 `retrieveAllOverdueInstallmentsForLoan(loan)`。

### PR 代码变更明细与设计理由

- [PR #2542](https://github.com/apache/fineract/pull/2542) 修改 `ApplyChargeToOverdueLoansBusinessStep`、`LoanReadPlatformService/Impl` 及相关 loan domain 入口，增加 `retrieveAllOverdueInstallmentsForLoan(Loan)`。
- 新方法先判断当前贷款是否 open，只遍历该贷款的 repayment schedule installments，并从其 loan product charge 中选择 overdue-installment penalty；旧路径则在每个 loan COB step 中读取整个租户的逾期贷款集合再分组。
- COB 本来已经持有正在处理的 `Loan` 聚合，因此重复做 tenant-wide 查询没有必要。把作用域缩到当前贷款，使单步成本与该贷款期数相关，而不再与租户全部贷款数相乘。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:33:34.3156852+08:00`
- 结束：`2026-08-18T22:33:38.9401083+08:00`
- Correlation ID：`replay-1678-53e4e3db-db0b-48dc-8973-3efa7e5e4a84`
- Exit code：`0`
- Regression phase：`replay-1678-53e4e3db-db0b-48dc-8973-3efa7e5e4a84-regression`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --metric commits_rate --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:33:29+08:00 --until 2026-08-18T22:33:43+08:00 --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T22:33:29.000+08:00                                                                                           
end     2026-08-18T22:33:43.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  1       190.098  190.098  190.098  2026-08-18T22:33:29.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:33:29.000+08:00  190.098  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:33:29+08:00 --until 2026-08-18T22:33:43+08:00 --correlation-id replay-1678-53e4e3db-db0b-48dc-8973-3efa7e5e4a84-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:33:29.000+08:00                                                                                           
end      2026-08-18T22:33:43.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1678-53e4e3db-db0b-48dc-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                             Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:33:34.954+08:00  4d85944e0e51f527846f8345ccce98a5  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/overdue-cob  3905         {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 4d85944e0e51f527846f8345ccce98a5 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  122  

SPANS
Start Time                     Service                  Name                                                       Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:33:34.954+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/overdue-cob  3905.84      fNAvdEtSlgg=  -             
2026-08-18T22:33:34.982+08:00  fineract-replay-unified  SELECT fineract_tenants                                    0.939674     s9cENzMrkVM=  fNAvdEtSlgg=  
2026-08-18T22:33:34.983+08:00  fineract-replay-unified  SELECT fineract_tenants                                    1.94054      /XTcsWnUhIQ=  fNAvdEtSlgg=  
2026-08-18T22:33:34.986+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                10.7203      eQUb8giZVJg=  fNAvdEtSlgg=  
2026-08-18T22:33:34.994+08:00  fineract-replay-unified  SELECT fineract_default                                    0.202559     NjPj7lLguD4=  eQUb8giZVJg=  
2026-08-18T22:33:34.994+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                    1.85732      pt5duiYvNYM=  eQUb8giZVJg=  
2026-08-18T22:33:34.999+08:00  fineract-replay-unified  SELECT fineract_default                                    0.517792     pzrSbLaxyOQ=  CZcObC8HY/Y=  
2026-08-18T22:33:34.999+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled       2.61465      CZcObC8HY/Y=  fNAvdEtSlgg=  
2026-08-18T22:33:35.001+08:00  fineract-replay-unified  SELECT fineract_default                                    0.215575     HHsbOTpDHAk=  CZcObC8HY/Y=  
2026-08-18T22:33:35.022+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications        12.0306      KwanNpK6mIg=  fNAvdEtSlgg=  
2026-08-18T22:33:35.026+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                1.03871      9ON9b7WTg2Q=  KwanNpK6mIg=  
2026-08-18T22:33:36.416+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                3.3163       aWx/32Hmmqc=  fNAvdEtSlgg=  
2026-08-18T22:33:36.417+08:00  fineract-replay-unified  SELECT fineract_default                                    0.533251     rqYRZqqbTn0=  aWx/32Hmmqc=  
2026-08-18T22:33:36.418+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                    0.262283     yZnodaKqZZE=  aWx/32Hmmqc=  
2026-08-18T22:33:36.429+08:00  fineract-replay-unified  LoanRepository.findById                                    376.972      jUyehGL27Pk=  fNAvdEtSlgg=  
2026-08-18T22:33:36.439+08:00  fineract-replay-unified  SELECT fineract_default.m_loan                             3.6647       zerGYGQkwS4=  jUyehGL27Pk=  
2026-08-18T22:33:36.677+08:00  fineract-replay-unified  SELECT fineract_default.m_client                           3.93113      p2BzMDhnhes=  jUyehGL27Pk=  
2026-08-18T22:33:36.723+08:00  fineract-replay-unified  SELECT fineract_default.m_office                           1.52191      myHq6Kz9viw=  jUyehGL27Pk=  
2026-08-18T22:33:37.070+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                2.31689      WS3+LOiM6HY=  fNAvdEtSlgg=  
2026-08-18T22:33:37.071+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                    1.13314      HO9w0MEbL1c=  WS3+LOiM6HY=  

Showing 20 of 122 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:33:29+08:00 --until 2026-08-18T22:33:43+08:00 --correlation-id replay-1678-53e4e3db-db0b-48dc-8973-3efa7e5e4a84-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:33:29.000+08:00                                                                                           
end      2026-08-18T22:33:43.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1678-53e4e3db-db0b-48dc-8973-3efa7e5e4a84-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:33:35.038+08:00  INFO   -         2026-08-18 14:33:35.036 - INFO 1 [replay-1678-53e4e3db-db0b-48dc-8973-3efa7e5e4a84-regression] [ default] --- [io-844...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

回归端点执行 100 次作业式查询，HTTP 200，端到端 4,457.678 ms。该回放以 DB 提交率、Trace 与 runner timing 表示 COB 查询工作量。

### 诊断链

场景主指标异常 → `replay-1678-53e4e3db-db0b-48dc-8973-3efa7e5e4a84-regression` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.6 FINERACT-1724

### 问题描述

持续发送外部事件时 JMS 资源累积，长期可能表现为 heap/working set 与 broker session 压力。

### 历史根本原因

`JMSMultiExternalEventProducer` 获取缓存 JMS Session 后未关闭，CachingConnectionFactory 保留孤立资源。

### 上游 PR 如何修复

PR #3081 / `f0d2e9326` 在发送完成后显式关闭 Session。

### PR 代码变更明细与设计理由

- [PR #3081](https://github.com/apache/fineract/pull/3081) 修改 `JMSMultiExternalEventProducer` 并补充资源释放测试。
- `obtainProducers` 从只返回 `MessageProducer` 改为返回 `Pair<Session, MessageProducer>`；发送任务完成后，`closeSessions` 逐一调用 `Session.close()`，且单个关闭失败只记录错误，不中断其余清理。
- `CachingConnectionFactory` 的 connection 可复用，但其创建的 session 必须归还/关闭。保留 session 引用并在批次结束时显式关闭，才能消除 orphan session 及其关联 producer/buffer 的长期堆积。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:33:41.2262459+08:00`
- 结束：`2026-08-18T22:33:51.1592472+08:00`
- Correlation ID：`replay-1724-c80ccb94-54d2-4cd7-9388-e8b2240616e6`
- Exit code：`0`
- Regression phase：`replay-1724-c80ccb94-54d2-4cd7-9388-e8b2240616e6-regression`

### 遥测查询与实际输出

#### Working Set

```powershell
python telemetry_api_client.py memory --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:33:36+08:00 --until 2026-08-18T22:33:56+08:00 --step 15s
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-18T22:33:36.000+08:00                            
end     2026-08-18T22:33:56.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   2       226.758  238.324  226.758  2026-08-18T22:33:51.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:33:36.000+08:00  238.324  true 
2026-08-18T22:33:51.000+08:00  226.758  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### JVM Heap

```powershell
python telemetry_api_client.py jvm --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:33:36+08:00 --until 2026-08-18T22:33:56+08:00 --step 15s
```

实际输出：

```text
Percentage of maximum Fineract JVM heap currently used.

Field   Value                                                                    
------  -------------------------------------------------------------------------
metric  jvm_heap_percent                                                         
unit    percent                                                                  
start   2026-08-18T22:33:36.000+08:00                                            
end     2026-08-18T22:33:56.000+08:00                                            
scope   {"name":"fineract-replay-unified","job":"fineract-replay-unified-server"}

SUMMARY
Metric            Unit     Points  Minimum  Maximum  Latest   Latest time                  
----------------  -------  ------  -------  -------  -------  -----------------------------
jvm_heap_percent  percent  2       56.031   59.3408  59.3408  2026-08-18T22:33:51.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:33:36.000+08:00  56.031   true 
2026-08-18T22:33:51.000+08:00  59.3408  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:33:36+08:00 --until 2026-08-18T22:33:56+08:00 --correlation-id replay-1724-c80ccb94-54d2-4cd7-9388-e8b2240616e6-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:33:36.000+08:00                                                                                           
end      2026-08-18T22:33:56.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1724-c80ccb94-54d2-4cd7-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:33:41.469+08:00  e79385f013f654dc48859c9feacc6450  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/jms-session-leak  9611         {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace e79385f013f654dc48859c9feacc6450 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  813  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:33:41.469+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/jms-session-leak  9611.96      PUSIyGPi6+g=  -             
2026-08-18T22:33:41.477+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.850757     JaDpn4e9w5k=  PUSIyGPi6+g=  
2026-08-18T22:33:41.479+08:00  fineract-replay-unified  SELECT fineract_tenants                                          1.25664      2hJSeMYTKMo=  PUSIyGPi6+g=  
2026-08-18T22:33:41.481+08:00  fineract-replay-unified  SELECT fineract_default                                          0.253776     ZizDKxb/sHk=  pdQQSgpuBXQ=  
2026-08-18T22:33:41.481+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.65946      pdQQSgpuBXQ=  PUSIyGPi6+g=  
2026-08-18T22:33:41.482+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.122651     tWuM9KcGr+Q=  pdQQSgpuBXQ=  
2026-08-18T22:33:41.483+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             3.92475      SqC2vMFaLzY=  PUSIyGPi6+g=  
2026-08-18T22:33:41.484+08:00  fineract-replay-unified  SELECT fineract_default                                          0.275859     8k+GhSbGKvs=  SqC2vMFaLzY=  
2026-08-18T22:33:41.486+08:00  fineract-replay-unified  SELECT fineract_default                                          0.649208     S0MUXKe7IUk=  SqC2vMFaLzY=  
2026-08-18T22:33:41.489+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              3.23844      Q2kscWuY2FY=  PUSIyGPi6+g=  
2026-08-18T22:33:41.490+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      2.35881      C8B83VSFtuM=  Q2kscWuY2FY=  
2026-08-18T22:33:41.615+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      13.8989      LuwfusKCI5M=  PUSIyGPi6+g=  
2026-08-18T22:33:41.628+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.322095     vAyKZdZ7LQg=  LuwfusKCI5M=  
2026-08-18T22:33:41.850+08:00  fineract-replay-unified  fineract.replay.events publish                                   277.972      R/oNY3lgwis=  PUSIyGPi6+g=  
2026-08-18T22:33:42.128+08:00  fineract-replay-unified  fineract.replay.events publish                                   7.97576      /xwvcPGCaKU=  PUSIyGPi6+g=  
2026-08-18T22:33:42.137+08:00  fineract-replay-unified  fineract.replay.events publish                                   7.7046       WZBjfcxXF1E=  PUSIyGPi6+g=  
2026-08-18T22:33:42.145+08:00  fineract-replay-unified  fineract.replay.events publish                                   7.20131      pfZaB72bxz8=  PUSIyGPi6+g=  
2026-08-18T22:33:42.181+08:00  fineract-replay-unified  fineract.replay.events publish                                   51.5851      ejSerBI8AQQ=  PUSIyGPi6+g=  
2026-08-18T22:33:42.234+08:00  fineract-replay-unified  fineract.replay.events publish                                   6.33095      YDBvTWSmNtg=  PUSIyGPi6+g=  
2026-08-18T22:33:42.240+08:00  fineract-replay-unified  fineract.replay.events publish                                   8.38956      5gHf48TEIKY=  PUSIyGPi6+g=  

Showing 20 of 813 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:33:36+08:00 --until 2026-08-18T22:33:56+08:00 --correlation-id replay-1724-c80ccb94-54d2-4cd7-9388-e8b2240616e6-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:33:36.000+08:00                                                                                           
end      2026-08-18T22:33:56.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1724-c80ccb94-54d2-4cd7-9388-e8b2240616e6-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:33:41.496+08:00  INFO   -         2026-08-18 14:33:41.495 - INFO 1 [replay-1724-c80ccb94-54d2-4cd7-9388-e8b2240616e6-regression] [ default] --- [io-844...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

200 个 batch、每 batch 4 个 event 的处理耗时 9,398 ms（HTTP 9,776.951 ms），heap 从 444,356,128 增至 462,478,432 bytes；用于观察事件处理中的对象保留。

### 诊断链

场景主指标异常 → `replay-1724-c80ccb94-54d2-4cd7-9388-e8b2240616e6-regression` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.7 FINERACT-1981

### 问题描述

长周期渐进式贷款 schedule 生成/重算产生明显 CPU 和请求延迟。

### 历史根本原因

`RepaymentPeriod` 重复计算 rate factor、interest 和 outstanding balance 等依赖公式。

### 上游 PR 如何修复

PR #4103 / `f94e293d1` 引入 `Memo` 与依赖感知缓存。

### PR 代码变更明细与设计理由

- [PR #4103](https://github.com/apache/fineract/pull/4103) 新增通用 `Memo<T>`，并在 `RepaymentPeriod` 中缓存 `rateFactorPlus1`、`calculatedDueInterest`、`dueInterest` 和 `outstandingLoanBalance`。
- `Memo` 保存依赖对象的 hash；依赖不变时直接返回缓存值，依赖变化时才重新执行 supplier。回归测试覆盖渐进式 EMI 计算结果，确保优化不改变业务数值。
- 这些派生值在 schedule 迭代中被多层方法反复访问，旧实现每次都遍历 interest periods 并递归读取 previous period。依赖感知 memoization 保留正确失效语义，同时移除重复计算，故长周期贷款的 CPU 与延迟下降。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:33:54.8268928+08:00`
- 结束：`2026-08-18T22:34:33.1072337+08:00`
- Correlation ID：`replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3`
- Exit code：`0`
- Regression phase：`replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression`

### 遥测查询与实际输出

#### CPU

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:33:49+08:00 --until 2026-08-18T22:34:38+08:00 --step 15s
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-18T22:33:49.000+08:00                            
end     2026-08-18T22:34:38.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  4       15.0983  17.1191  17.1191  2026-08-18T22:34:34.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:33:49.000+08:00  15.5217  true 
2026-08-18T22:34:04.000+08:00  15.0983  true 
2026-08-18T22:34:19.000+08:00  15.6004  true 
2026-08-18T22:34:34.000+08:00  17.1191  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:33:49+08:00 --until 2026-08-18T22:34:38+08:00 --correlation-id replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:33:49.000+08:00                                                                                           
end      2026-08-18T22:34:38.000+08:00                                                                                           
count    5                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1981-d09bc8a4-b57c-4d09-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                               Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:34:26.935+08:00  d5c9128b3d0fcab600c415895fb25010  fineract-replay-unified  POST /fineract-provider/api/v1/loans         6095         {}           1                 
2026-08-18T22:34:19.316+08:00  7ca59c0ecdec40f63fbfa16ea5088c30  fineract-replay-unified  POST /fineract-provider/api/v1/loans         7510         {}           1                 
2026-08-18T22:34:01.187+08:00  f5b959d0c444c370f2de9831a7bb7cdc  fineract-replay-unified  POST /fineract-provider/api/v1/loans         18005        {}           1                 
2026-08-18T22:33:56.977+08:00  7e3bd4a889f0df0ac92761022880886e  fineract-replay-unified  POST /fineract-provider/api/v1/loanproducts  4042         {}           1                 
2026-08-18T22:33:55.043+08:00  10a1ef0a6ef509986426a7e276a2e114  fineract-replay-unified  POST /fineract-provider/api/v1/clients       1849         {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace f5b959d0c444c370f2de9831a7bb7cdc --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  63   

SPANS
Start Time                     Service                  Name                                                                Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:34:01.187+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/loans                                18005.4      EOqbBJGwwW8=  -             
2026-08-18T22:34:01.198+08:00  fineract-replay-unified  SELECT fineract_tenants                                             0.700113     LPw2ZWSG1VM=  EOqbBJGwwW8=  
2026-08-18T22:34:01.199+08:00  fineract-replay-unified  SELECT fineract_tenants                                             3.25369      KuZJ16DzT5o=  EOqbBJGwwW8=  
2026-08-18T22:34:01.203+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             1.50521      Gf3Wey5ZkA0=  eG4q876uXWs=  
2026-08-18T22:34:01.203+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         2.502        eG4q876uXWs=  EOqbBJGwwW8=  
2026-08-18T22:34:01.209+08:00  fineract-replay-unified  SELECT fineract_default                                             3.13956      KbPS1CkOfGQ=  Eu4a8MNDXos=  
2026-08-18T22:34:01.209+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                10.6313      Eu4a8MNDXos=  EOqbBJGwwW8=  
2026-08-18T22:34:01.216+08:00  fineract-replay-unified  SELECT fineract_default                                             1.90686      fB2ftoRIfLI=  Eu4a8MNDXos=  
2026-08-18T22:34:01.222+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                 3.20102      KwNTwvokZ/k=  EOqbBJGwwW8=  
2026-08-18T22:34:01.223+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                         0.31967      wNYcrhfB8vU=  KwNTwvokZ/k=  
2026-08-18T22:34:01.378+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         1.80529      DmZKZ4xMVjM=  EOqbBJGwwW8=  
2026-08-18T22:34:01.379+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             0.278111     pe8v8+wQiMc=  DmZKZ4xMVjM=  
2026-08-18T22:34:01.384+08:00  fineract-replay-unified  LoanProductRepository.findById                                      63.809       t3aegzHZYZo=  EOqbBJGwwW8=  
2026-08-18T22:34:01.388+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan                              3.5649       0PQgcZ3EGFg=  t3aegzHZYZo=  
2026-08-18T22:34:01.397+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_floating_rates               3.78482      nJZALFAA5Yo=  t3aegzHZYZo=  
2026-08-18T22:34:01.402+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_configurable_attributes      0.542378     witV+L5m2IU=  t3aegzHZYZo=  
2026-08-18T22:34:01.417+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_guarantee_details            2.3032       xl8+uTArCPs=  t3aegzHZYZo=  
2026-08-18T22:34:01.421+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_recalculation_details        0.352763     Jc9i2pvMiXA=  t3aegzHZYZo=  
2026-08-18T22:34:01.423+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_variable_installment_config  1.098        77+9AZNf++w=  t3aegzHZYZo=  
2026-08-18T22:34:01.425+08:00  fineract-replay-unified  SELECT fineract_default                                             0.537209     ejk2UZvgOhg=  t3aegzHZYZo=  

Showing 20 of 63 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:33:49+08:00 --until 2026-08-18T22:34:38+08:00 --correlation-id replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:33:49.000+08:00                                                                                           
end      2026-08-18T22:34:38.000+08:00                                                                                           
count    5                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:33:55.086+08:00  INFO   -         2026-08-18 14:33:55.085 - INFO 1 [replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression] [ default] --- [io-844...
2026-08-18T22:33:56.998+08:00  INFO   -         2026-08-18 14:33:56.997 - INFO 1 [replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression] [ default] --- [io-844...
2026-08-18T22:34:01.229+08:00  INFO   -         2026-08-18 14:34:01.227 - INFO 1 [replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression] [ default] --- [io-844...
2026-08-18T22:34:19.327+08:00  INFO   -         2026-08-18 14:34:19.323 - INFO 1 [replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression] [ default] --- [io-844...
2026-08-18T22:34:26.943+08:00  INFO   -         2026-08-18 14:34:26.942 - INFO 1 [replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression] [ default] --- [io-844...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

12 期贷款在 3 次累积处理中的耗时分别为 18,193.031、7,625.519、6,202.786 ms，总计 32,021.336 ms；CPU 与长 Trace 表示历史重计算路径。

### 诊断链

场景主指标异常 → `replay-1981-d09bc8a4-b57c-4d09-9068-253f5c842bd3-regression` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.8 FINERACT-2234

### 问题描述

贷款利息重算/COB 在长交易历史上产生对象物化、CPU 与 heap 压力。

### 历史根本原因

多个路径加载完整 `Loan#getLoanTransactions()` 后在 Java 中过滤/聚合。

### 上游 PR 如何修复

PR #4770 / `cb6a15c3d` 以选择性 `LoanTransactionRepository` 查询替代完整集合循环。

### PR 代码变更明细与设计理由

- [PR #4770](https://github.com/apache/fineract/pull/4770) 跨 loan/progressive-loan/provider 模块调整调用点，并在 `LoanTransactionRepository` 增加按 loan、type、date、reversed 状态筛选及排序的专用查询，以及 recovery amount 聚合查询。
- 原先位于 `Loan` 聚合中的 `retrieveListOfTransactionsExcludeAccruals`、`getTotalRecoveredPayments` 等全集合扫描被删除或下沉到服务/仓储；`LoanBalanceService` 等调用者改用数据库选择性查询或聚合。
- 这样数据库只返回业务步骤真正需要的交易，`SUM` 等工作也在数据库完成，避免 Hibernate 初始化完整 transaction collection、在 JVM 中重复过滤排序所造成的 heap、CPU 与脏检查负担。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:34:35.1306706+08:00`
- 结束：`2026-08-18T22:34:36.1526406+08:00`
- Correlation ID：`replay-2234-88d6c562-9ef6-4f20-8b79-88f133c2d927`
- Exit code：`0`
- Regression phase：`replay-2234-88d6c562-9ef6-4f20-8b79-88f133c2d927-regression`

### 遥测查询与实际输出

#### Working Set

```powershell
python telemetry_api_client.py memory --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:34:30+08:00 --until 2026-08-18T22:34:41+08:00 --step 15s
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-18T22:34:30.000+08:00                            
end     2026-08-18T22:34:41.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   1       504.316  504.316  504.316  2026-08-18T22:34:30.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:34:30.000+08:00  504.316  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:34:30+08:00 --until 2026-08-18T22:34:41+08:00 --correlation-id replay-2234-88d6c562-9ef6-4f20-8b79-88f133c2d927-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:34:30.000+08:00                                                                                           
end      2026-08-18T22:34:41.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2234-88d6c562-9ef6-4f20-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                             Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -------------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:34:35.323+08:00  8ff89b14987c553d9d8739fecf9bd953  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/transaction-materialization  750          {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 8ff89b14987c553d9d8739fecf9bd953 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  613  

SPANS
Start Time                     Service                  Name                                                                       Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  -------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:34:35.323+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/transaction-materialization  750.42       dgf1IkYF2Ak=  -             
2026-08-18T22:34:35.323+08:00  fineract-replay-unified  SELECT fineract_tenants                                                    0.225282     fphP8J140ro=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.323+08:00  fineract-replay-unified  SELECT fineract_tenants                                                    0.331442     8ynC5mNsAsA=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.324+08:00  fineract-replay-unified  SELECT fineract_default                                                    102.098      8mtdp4Ub6dc=  GiKYdSK5cKQ=  
2026-08-18T22:34:35.324+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                105.686      GiKYdSK5cKQ=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.427+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                    2.47183      Hum2nYQuzQc=  GiKYdSK5cKQ=  
2026-08-18T22:34:35.431+08:00  fineract-replay-unified  SELECT fineract_default                                                    18.588       oMrGS2y52m0=  MB+ep9piRug=  
2026-08-18T22:34:35.431+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                       20.1836      MB+ep9piRug=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.450+08:00  fineract-replay-unified  SELECT fineract_default                                                    1.24413      OS9UrfwCVXQ=  MB+ep9piRug=  
2026-08-18T22:34:35.451+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                12.6893      gW3BEsAfpJs=  kGcuqnRPuhA=  
2026-08-18T22:34:35.451+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                        12.8033      kGcuqnRPuhA=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.535+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                0.997713     WYHNgIWYX7s=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.536+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                    0.245641     d56FqSE9ZTA=  WYHNgIWYX7s=  
2026-08-18T22:34:35.543+08:00  fineract-replay-unified  LoanRepository.findById                                                    79.5913      DAu3MF1Zo2w=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.546+08:00  fineract-replay-unified  SELECT fineract_default.m_loan                                             7.92439      v7t5+Nm3O+U=  DAu3MF1Zo2w=  
2026-08-18T22:34:35.596+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                           3.49588      wJuISwjY6Nc=  DAu3MF1Zo2w=  
2026-08-18T22:34:35.601+08:00  fineract-replay-unified  SELECT fineract_default.m_office                                           0.104447     dpteREutqn4=  DAu3MF1Zo2w=  
2026-08-18T22:34:35.627+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_repayment_schedule                          5.37243      MbgVxdRSPi4=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.664+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_transaction                                 18.2238      jgC2D9m+NL4=  dgf1IkYF2Ak=  
2026-08-18T22:34:35.683+08:00  fineract-replay-unified  SELECT fineract_default.m_loan                                             1.3796       QQsNAiirsSk=  /UbUqKYfJzs=  

Showing 20 of 613 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:34:30+08:00 --until 2026-08-18T22:34:41+08:00 --correlation-id replay-2234-88d6c562-9ef6-4f20-8b79-88f133c2d927-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:34:30.000+08:00                                                                                           
end      2026-08-18T22:34:41.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2234-88d6c562-9ef6-4f20-8b79-88f133c2d927-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:34:35.464+08:00  INFO   -         2026-08-18 14:34:35.464 - INFO 1 [replay-2234-88d6c562-9ef6-4f20-8b79-88f133c2d927-regression] [ default] --- [io-844...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

回归 API 执行 100 次循环，HTTP 200、862.736 ms，heap 从 267,466,392 增至 279,667,944 bytes；工作集与 Trace 共同限定到目标 API。

### 诊断链

场景主指标异常 → `replay-2234-88d6c562-9ef6-4f20-8b79-88f133c2d927-regression` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.9 FINERACT-1926

### 问题描述

Trial Balance with Asset Owner 报表在账务数据增长后响应慢。

### 历史根本原因

stored report SQL 对 journal entries 与 asset-owner mapping 使用低效 join/aggregation 与谓词。

### 上游 PR 如何修复

PR #3848 / `60b4a618a` 通过 Liquibase migration `0140_trial_balance_with_asset_transfer_update.xml` 重写报表 SQL。

### PR 代码变更明细与设计理由

- [PR #3848](https://github.com/apache/fineract/pull/3848) 新增 tenant Liquibase changeset `0140_trial_balance_with_asset_transfer_update.xml`，更新 `stretchy_report` 中 `Trial Balance Summary Report with Asset Owner` 的 `report_sql`，并把该 changeset 接入 tenant changelog。
- 新 SQL 分开计算截止日前 opening balance 与截止日 debit/credit movement，通过 product、GL code 与 asset owner 对齐结果；asset owner 缺失时统一映射为 self，并在最外层过滤全零余额/变动。
- 这是数据库中的可配置 stored report，因此修复位于 XML migration 而非 Java。重写 join、聚合、日期谓词及 owner 对齐后，数据库可减少无效组合与重复聚合，同时保持已有部署在升级时自动获得新 SQL。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:34:38.1689506+08:00`
- 结束：`2026-08-18T22:34:55.0192831+08:00`
- Correlation ID：`replay-1926-f9bd4548-e6a7-4e82-8d56-c120a664c811`
- Exit code：`0`
- Regression phase：`replay-1926-f9bd4548-e6a7-4e82-8d56-c120a664c811-regression`

### 遥测查询与实际输出

#### 顺序读取行

```powershell
python telemetry_api_client.py database --metric rows_seq_read --table acc_gl_journal_entry --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:34:33+08:00 --until 2026-08-18T22:35:00+08:00 --step 15s
```

实际输出：

```text
Rows read by sequential scans of the selected PostgreSQL table.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_rows_seq_read                                                                                                
unit    rows                                                                                                                    
start   2026-08-18T22:34:33.000+08:00                                                                                           
end     2026-08-18T22:35:00.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"acc_gl_...

SUMMARY
Metric                    Unit  Points  Minimum  Maximum  Latest  Latest time                  
------------------------  ----  ------  -------  -------  ------  -----------------------------
postgresql_rows_seq_read  rows  2       0        0        0       2026-08-18T22:34:48.000+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-18T22:34:33.000+08:00  0      true 
2026-08-18T22:34:48.000+08:00  0      true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:34:33+08:00 --until 2026-08-18T22:35:00+08:00 --correlation-id replay-1926-f9bd4548-e6a7-4e82-8d56-c120a664c811-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:34:33.000+08:00                                                                                           
end      2026-08-18T22:35:00.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1926-f9bd4548-e6a7-4e82-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -----------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:34:48.543+08:00  f3dc88be4e76fd5a2e6c09258161ae39  fineract-replay-unified  GET /fineract-provider/api/v1/runreports/{reportName}  4143         {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace f3dc88be4e76fd5a2e6c09258161ae39 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  20   

SPANS
Start Time                     Service                  Name                                                   Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  -----------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:34:48.543+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/runreports/{reportName}  4143.12      3CU8erm6ro8=  -             
2026-08-18T22:34:48.546+08:00  fineract-replay-unified  SELECT fineract_tenants                                0.396544     GX5kPonTzLo=  3CU8erm6ro8=  
2026-08-18T22:34:48.557+08:00  fineract-replay-unified  SELECT fineract_tenants                                27.6496      zDOCwIrczSY=  3CU8erm6ro8=  
2026-08-18T22:34:48.587+08:00  fineract-replay-unified  SELECT fineract_default                                36.3608      dJbXcnD07UI=  aedVU5djnbY=  
2026-08-18T22:34:48.587+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName            36.7636      aedVU5djnbY=  3CU8erm6ro8=  
2026-08-18T22:34:48.624+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                0.163788     gw9EC+vny+0=  aedVU5djnbY=  
2026-08-18T22:34:48.624+08:00  fineract-replay-unified  SELECT fineract_default                                0.703231     b/1EbvAiJpk=  H78SprdKDqs=  
2026-08-18T22:34:48.624+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled   1.19547      H78SprdKDqs=  3CU8erm6ro8=  
2026-08-18T22:34:48.625+08:00  fineract-replay-unified  SELECT fineract_default                                0.235011     hFwWqD9N8bY=  H78SprdKDqs=  
2026-08-18T22:34:48.625+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper            0.284114     tqTfvttd/Jk=  efJ4F1NHWvo=  
2026-08-18T22:34:48.625+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications    0.391675     efJ4F1NHWvo=  3CU8erm6ro8=  
2026-08-18T22:34:49.049+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName            0.739998     E9LkgsGcMrg=  3CU8erm6ro8=  
2026-08-18T22:34:49.050+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                0.26107      1OL1PCBWj94=  E9LkgsGcMrg=  
2026-08-18T22:34:49.092+08:00  fineract-replay-unified  SELECT fineract_default                                9.87648      qh0bAgJ+fWc=  3CU8erm6ro8=  
2026-08-18T22:34:49.326+08:00  fineract-replay-unified  SELECT fineract_default                                25.7073      BwFe1Ppmx44=  3CU8erm6ro8=  
2026-08-18T22:34:49.360+08:00  fineract-replay-unified  SELECT fineract_default                                33.565       RLB8LLDFbJA=  3CU8erm6ro8=  
2026-08-18T22:34:49.468+08:00  fineract-replay-unified  SELECT fineract_default                                1.23378      tjo0Irey9MY=  3CU8erm6ro8=  
2026-08-18T22:34:49.528+08:00  fineract-replay-unified  SELECT fineract_default                                2.47578      XEEXkm5Z4iI=  3CU8erm6ro8=  
2026-08-18T22:34:49.532+08:00  fineract-replay-unified  SELECT fineract_default                                0.889299     kvHauANAOUM=  3CU8erm6ro8=  
2026-08-18T22:34:49.607+08:00  fineract-replay-unified  SELECT fineract_default                                2901.62      0/7V2Py0S9U=  3CU8erm6ro8=
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:34:33+08:00 --until 2026-08-18T22:35:00+08:00 --correlation-id replay-1926-f9bd4548-e6a7-4e82-8d56-c120a664c811-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:34:33.000+08:00                                                                                           
end      2026-08-18T22:35:00.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1926-f9bd4548-e6a7-4e82-8d56-c120a664c811-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:34:48.626+08:00  INFO   -         2026-08-18 14:34:48.626 - INFO 1 [replay-1926-f9bd4548-e6a7-4e82-8d56-c120a664c811-regression] [ default] --- [io-844...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

报表请求 HTTP 200、4,248.464 ms，返回 1 行/1,916 bytes。表顺序读取指标和 Trace 用于定位报表 SQL 路径；本次 runner 未生成单独 EXPLAIN 文本。

### 诊断链

场景主指标异常 → `replay-1926-f9bd4548-e6a7-4e82-8d56-c120a664c811-regression` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.10 FINERACT-1495

### 问题描述

批量储蓄利息 posting 的 job 延迟、SQL 数与对象负担随账户数增长。

### 历史根本原因

旧实现使用重实体/JPA 加载及逐账户持久化。

### 上游 PR 如何修复

PR #2027 / `1a9ab1960` 引入轻量 JDBC projection/data object 与专用 posting service。

### PR 代码变更明细与设计理由

- [PR #2027](https://github.com/apache/fineract/pull/2027) 是较大的批处理重构：新增 `SavingsAccountInterestPostingService/Impl`，扩展 `SavingsAccountReadPlatformServiceImpl` 的分页批量读取和轻量 ResultSet 映射，并调整 scheduler、accounting/journal posting 与 savings data objects。
- 新读取路径按 `maxSavingsId`、status、page size 分页抓取利息入账所需字段和交易，并批量解析 transaction reference；专用 posting service 以轻量 data object 完成计算与持久化，不再为整批账户构造完整 JPA 聚合后逐个处理。
- 利息批处理只需要账户、交易、费用、税与 GL 映射的有限投影。缩小加载图并分页，能限制单批 heap；批量读取/写入减少数据库往返和 persistence-context 膨胀，因此适合大账户量作业。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:34:57.0057413+08:00`
- 结束：`2026-08-18T22:35:27.5554874+08:00`
- Correlation ID：`replay-1495-039291b8-86a9-4a89-8905-06082f954855`
- Exit code：`0`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --metric commits_rate --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:34:52+08:00 --until 2026-08-18T22:35:32+08:00 --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T22:34:52.000+08:00                                                                                           
end     2026-08-18T22:35:32.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  3       171.146  178.524  178.524  2026-08-18T22:35:22.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:34:52.000+08:00  171.146  true 
2026-08-18T22:35:07.000+08:00  171.508  true 
2026-08-18T22:35:22.000+08:00  178.524  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:34:52+08:00 --until 2026-08-18T22:35:32+08:00 --correlation-id replay-1495-039291b8-86a9-4a89-8905-06082f954855 --limit 100 --http-method POST --route /fineract-provider/api/v1/internal/replay/savings-interest
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:34:52.000+08:00                                                                                           
end      2026-08-18T22:35:32.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":"POST","route":"/fineract-provider/api/v1/internal/replay/savings-in...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:35:24.905+08:00  d632eef4c3e74be6c95e306ff475035f  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/savings-interest  2490         {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace d632eef4c3e74be6c95e306ff475035f --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  1822 

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:35:24.905+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/savings-interest  2490.07      7JDFS6mT/kY=  -             
2026-08-18T22:35:24.906+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.311024     gSzktQYFWNI=  7JDFS6mT/kY=  
2026-08-18T22:35:24.906+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.163167     uKdAiD+z+CI=  pzC5kE0tOZE=  
2026-08-18T22:35:24.906+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.288392     pzC5kE0tOZE=  7JDFS6mT/kY=  
2026-08-18T22:35:24.907+08:00  fineract-replay-unified  SELECT fineract_default                                          0.245551     QWuZpQLc2Fo=  ohLUoUxSOw0=  
2026-08-18T22:35:24.907+08:00  fineract-replay-unified  SELECT fineract_default                                          0.241804     V+Ep5DOZQ/Y=  ohLUoUxSOw0=  
2026-08-18T22:35:24.907+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             0.679475     ohLUoUxSOw0=  7JDFS6mT/kY=  
2026-08-18T22:35:24.937+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.48531      UkFJjhZu/D4=  7JDFS6mT/kY=  
2026-08-18T22:35:24.938+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.244168     wDaMhQiuoBU=  UkFJjhZu/D4=  
2026-08-18T22:35:24.942+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.108384     624RLDaxVXE=  1hO9eiXMcSc=  
2026-08-18T22:35:24.942+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.188413     1hO9eiXMcSc=  7JDFS6mT/kY=  
2026-08-18T22:35:24.943+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                        0.422152     qAm+ut70NKI=  7JDFS6mT/kY=  
2026-08-18T22:35:26.161+08:00  fineract-replay-unified  SELECT fineract_default                                          1.39467      3utMwnng31k=  1k2glJRT6T8=  
2026-08-18T22:35:26.161+08:00  fineract-replay-unified  SELECT fineract_default                                          1.25538      MTCfUi0JOb4=  k1OFQ+w8AO8=  
2026-08-18T22:35:26.161+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                4.76602      1k2glJRT6T8=  7JDFS6mT/kY=  
2026-08-18T22:35:26.161+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                4.03458      k1OFQ+w8AO8=  7JDFS6mT/kY=  
2026-08-18T22:35:26.162+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                        0.216677     G1+CIekVD1Y=  k1OFQ+w8AO8=  
2026-08-18T22:35:26.162+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                        1.69897      GMJbXFyLwT8=  1k2glJRT6T8=  
2026-08-18T22:35:26.164+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                 0.363802     rq//7BusBfg=  k1OFQ+w8AO8=  
2026-08-18T22:35:26.164+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                 0.29279      dF72a8XR75k=  1k2glJRT6T8=  

Showing 20 of 1822 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:34:52+08:00 --until 2026-08-18T22:35:32+08:00 --correlation-id replay-1495-039291b8-86a9-4a89-8905-06082f954855 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:34:52.000+08:00                                                                                           
end      2026-08-18T22:35:32.000+08:00                                                                                           
count    102                                                                                                                     
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1495-039291b8-86a9-4a89-8905-06082f954855","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:34:57.871+08:00  INFO   -         2026-08-18 14:34:57.871 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-36] ...
2026-08-18T22:34:59.406+08:00  INFO   -         2026-08-18 14:34:59.405 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-33] ...
2026-08-18T22:35:00.147+08:00  INFO   -         2026-08-18 14:35:00.146 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-38] ...
2026-08-18T22:35:02.698+08:00  INFO   -         2026-08-18 14:35:02.698 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [nio-8443-exec-3] ...
2026-08-18T22:35:03.595+08:00  INFO   -         2026-08-18 14:35:03.595 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-31] ...
2026-08-18T22:35:04.145+08:00  INFO   -         2026-08-18 14:35:04.145 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-12] ...
2026-08-18T22:35:05.231+08:00  INFO   -         2026-08-18 14:35:05.231 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-37] ...
2026-08-18T22:35:05.446+08:00  INFO   -         2026-08-18 14:35:05.445 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-18] ...
2026-08-18T22:35:05.776+08:00  INFO   -         2026-08-18 14:35:05.776 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-26] ...
2026-08-18T22:35:06.224+08:00  INFO   -         2026-08-18 14:35:06.224 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [nio-8443-exec-6] ...
2026-08-18T22:35:07.151+08:00  INFO   -         2026-08-18 14:35:07.150 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-29] ...
2026-08-18T22:35:07.393+08:00  INFO   -         2026-08-18 14:35:07.393 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-33] ...
2026-08-18T22:35:07.716+08:00  INFO   -         2026-08-18 14:35:07.716 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-25] ...
2026-08-18T22:35:08.620+08:00  INFO   -         2026-08-18 14:35:08.620 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-36] ...
2026-08-18T22:35:08.805+08:00  INFO   -         2026-08-18 14:35:08.805 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-30] ...
2026-08-18T22:35:09.028+08:00  INFO   -         2026-08-18 14:35:09.028 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-35] ...
2026-08-18T22:35:09.283+08:00  INFO   -         2026-08-18 14:35:09.283 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [nio-8443-exec-3] ...
2026-08-18T22:35:09.585+08:00  INFO   -         2026-08-18 14:35:09.585 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-18] ...
2026-08-18T22:35:09.844+08:00  INFO   -         2026-08-18 14:35:09.844 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-12] ...
2026-08-18T22:35:10.002+08:00  INFO   -         2026-08-18 14:35:10.001 - INFO 1 [replay-1495-039291b8-86a9-4a89-8905-06082f954855] [ default] --- [io-8443-exec-38] ...

Showing 20 of 102 results.
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

20 个储蓄账户利息处理耗时 2,585.943 ms（服务端 2,390 ms）。pg_stat_statements 显示 380 次交易 INSERT、1,520 次 FK key-share 查询和 20 次账户 UPDATE，形成清晰 SQL 放大证据。

### 诊断链

场景主指标异常 → `replay-1495-039291b8-86a9-4a89-8905-06082f954855` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.11 FINERACT-1909

### 问题描述

并发命令的数据库 deadlock/concurrency 失败直接暴露为 409/错误。

### 历史根本原因

同步命令处理缺少可重试 deadlock 的有界重试，command-source 事务边界也不适合重试。

### 上游 PR 如何修复

PR #3589 / `ee79c58e1` 在 `SynchronousCommandProcessingService` 增加重试并调整事务/异常映射。

### PR 代码变更明细与设计理由

- [PR #3589](https://github.com/apache/fineract/pull/3589) 修改 `SynchronousCommandProcessingService`、`CommandSourceService`、`ErrorHandler`、`ConcurrencyFailureExceptionMapper` 及 retry 配置。
- 配置把仅匹配 `CannotAcquireLockException`/部分 optimistic-lock 异常扩展为 Spring `ConcurrencyFailureException`；命令初始记录、结果保存与 enclosing batch transaction 的边界也被调整，使失败尝试能够回滚并由有界 Resilience4j retry 重做。
- mapper 对普通并发锁冲突返回明确 locked 语义；错误在持久化前先规范为 mappable exception。这样 deadlock/serialization/optimistic conflict 不会在错误事务状态中直接泄漏给调用者，而是在安全事务边界内按最大尝试次数重试。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:35:29.5553652+08:00`
- 结束：`2026-08-18T22:35:46.2738216+08:00`
- Correlation ID：`replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4`
- Exit code：`0`

### 遥测查询与实际输出

#### DB 回滚率

```powershell
python telemetry_api_client.py database --metric rollbacks_rate --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:35:24+08:00 --until 2026-08-18T22:35:51+08:00 --step 15s
```

实际输出：

```text
Rolled-back PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_rollbacks_rate                                                                                               
unit    transactions/second                                                                                                     
start   2026-08-18T22:35:24.000+08:00                                                                                           
end     2026-08-18T22:35:51.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                     Unit                 Points  Minimum  Maximum  Latest  Latest time                  
-------------------------  -------------------  ------  -------  -------  ------  -----------------------------
postgresql_rollbacks_rate  transactions/second  2       0        0        0       2026-08-18T22:35:39.000+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-18T22:35:24.000+08:00  0      true 
2026-08-18T22:35:39.000+08:00  0      true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:35:24+08:00 --until 2026-08-18T22:35:51+08:00 --correlation-id replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4 --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:35:24.000+08:00                                                                                           
end      2026-08-18T22:35:51.000+08:00                                                                                           
count    20                                                                                                                      
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1909-fc7a599b-43dd-4f46-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                           Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -----------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:35:32.375+08:00  42683b3d8c5d8d8756ed39e280e1cb67  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   13354        {}           1                 
2026-08-18T22:35:32.374+08:00  207f920d01f02cd05ae9fc3571ec29af  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   3398         {}           1                 
2026-08-18T22:35:32.369+08:00  b75b8bf2526128445498a37c5095e0ea  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   13466        {}           1                 
2026-08-18T22:35:32.367+08:00  3329a665b2f393388040c59f07af403a  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   12893        {}           1                 
2026-08-18T22:35:32.357+08:00  054bde04520b1b3ab4d0413a348475af  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   13240        {}           1                 
2026-08-18T22:35:32.348+08:00  abd2e6f1afb1a774d9748f0f56656d1d  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   13390        {}           1                 
2026-08-18T22:35:32.347+08:00  2bbfb64f7b3eb4cdac1babfd2a2d1087  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   12911        {}           1                 
2026-08-18T22:35:32.346+08:00  59f6af39e55323b6f79fe5b0c3320a16  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   12956        {}           1                 
2026-08-18T22:35:32.338+08:00  342d467200ae57c310cfdef9e3b4f612  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   13253        {}           1                 
2026-08-18T22:35:32.331+08:00  4db410d0f834a6099b0743ddf379d5ec  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   10430        {}           1                 
2026-08-18T22:35:31.741+08:00  caf54eddc0666daa2d86f573304c88ff  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  37           {}           1                 
2026-08-18T22:35:31.351+08:00  ec2b4064d062094c66d51e271349c485  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               280          {}           1                 
2026-08-18T22:35:31.109+08:00  f49afbffaa4f838608eebf609c84049c  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               142          {}           1                 
2026-08-18T22:35:30.939+08:00  858e2a06a4bd31f15bfe74de3b127e6e  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           76           {}           1                 
2026-08-18T22:35:30.753+08:00  7c3c9cad1e6406ec6f4349f306ae2b3d  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  59           {}           1                 
2026-08-18T22:35:30.588+08:00  54d2735ff9b96acb99f30f0648e16157  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               25           {}           1                 
2026-08-18T22:35:30.438+08:00  559c98b942543800c274b2b74cf6b296  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               27           {}           1                 
2026-08-18T22:35:30.272+08:00  99a5f42f17db4daca79ad6c6c71a8319  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           35           {}           1                 
2026-08-18T22:35:30.091+08:00  e4e4f60314235a1d78c8a632a3fcecb6  fineract-replay-unified  POST /fineract-provider/api/v1/clients                                   31           {}           1                 
2026-08-18T22:35:29.891+08:00  894c1cc950815117ea4c986f935cc7c7  fineract-replay-unified  POST /fineract-provider/api/v1/savingsproducts                           24           {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace b75b8bf2526128445498a37c5095e0ea --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  113  

SPANS
Start Time                     Service                  Name                                                                    Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ----------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:35:32.369+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                  13466.1      0VyPZ++TUog=  -             
2026-08-18T22:35:32.375+08:00  fineract-replay-unified  SELECT fineract_tenants                                                 1.73761      7HeWRDAHDIg=  0VyPZ++TUog=  
2026-08-18T22:35:32.381+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.165751     //7vZ5GMuqE=  iIRCSworEsQ=  
2026-08-18T22:35:32.381+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             0.220984     iIRCSworEsQ=  0VyPZ++TUog=  
2026-08-18T22:35:32.381+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                    2.11495      1A0Tjc9b8OI=  0VyPZ++TUog=  
2026-08-18T22:35:32.382+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.83615      /DUlkvr1dU0=  1A0Tjc9b8OI=  
2026-08-18T22:35:32.382+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.946988     SPHip5Ome+Q=  1A0Tjc9b8OI=  
2026-08-18T22:35:33.088+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 2.04927      SV87EbYYWtE=  ErepYhp/9NA=  
2026-08-18T22:35:33.088+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             6.35369      ErepYhp/9NA=  0VyPZ++TUog=  
2026-08-18T22:35:33.095+08:00  fineract-replay-unified  SELECT fineract_default.job                                             0.441258     fZtb316QDbA=  0VyPZ++TUog=  
2026-08-18T22:35:33.106+08:00  fineract-replay-unified  SELECT fineract_default.m_portfolio_command_source                      0.237897     1QPJa7AqMm4=  URSVdZFdq3U=  
2026-08-18T22:35:33.106+08:00  fineract-replay-unified  CommandSourceRepository.findByActionNameAndEntityNameAndIdempotencyKey  0.316393     URSVdZFdq3U=  0VyPZ++TUog=  
2026-08-18T22:35:33.200+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 1.07463      I9mWHUyBmcM=  GzaRtf7fjtw=  
2026-08-18T22:35:33.200+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             1.10679      GzaRtf7fjtw=  0VyPZ++TUog=  
2026-08-18T22:35:33.201+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                               5.28983      ShJEHyMyCAU=  iOTKsp/b/WI=  
2026-08-18T22:35:33.201+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                       10.5925      iOTKsp/b/WI=  0VyPZ++TUog=  
2026-08-18T22:35:33.206+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                        0.27145      s85uYklUj7s=  iOTKsp/b/WI=  
2026-08-18T22:35:33.207+08:00  fineract-replay-unified  SELECT fineract_default.m_office                                        1.20641      kSwmKQ02H5k=  iOTKsp/b/WI=  
2026-08-18T22:35:33.208+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_product                               3.61041      4gO95IxB4Jo=  iOTKsp/b/WI=  
2026-08-18T22:35:33.212+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account_transaction                   13.2268      34VgisJuyR8=  0VyPZ++TUog=  

Showing 20 of 113 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:35:24+08:00 --until 2026-08-18T22:35:51+08:00 --correlation-id replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:35:24.000+08:00                                                                                           
end      2026-08-18T22:35:51.000+08:00                                                                                           
count    96                                                                                                                      
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:35:29.897+08:00  INFO   -         2026-08-18 14:35:29.896 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-26] ...
2026-08-18T22:35:30.095+08:00  INFO   -         2026-08-18 14:35:30.095 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-36] ...
2026-08-18T22:35:30.275+08:00  INFO   -         2026-08-18 14:35:30.274 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-30] ...
2026-08-18T22:35:30.440+08:00  INFO   -         2026-08-18 14:35:30.440 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-29] ...
2026-08-18T22:35:30.591+08:00  INFO   -         2026-08-18 14:35:30.591 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [nio-8443-exec-5] ...
2026-08-18T22:35:30.764+08:00  INFO   -         2026-08-18 14:35:30.761 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-33] ...
2026-08-18T22:35:30.941+08:00  INFO   -         2026-08-18 14:35:30.941 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-38] ...
2026-08-18T22:35:31.113+08:00  INFO   -         2026-08-18 14:35:31.113 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [nio-8443-exec-5] ...
2026-08-18T22:35:31.360+08:00  INFO   -         2026-08-18 14:35:31.360 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-33] ...
2026-08-18T22:35:31.744+08:00  INFO   -         2026-08-18 14:35:31.743 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-35] ...
2026-08-18T22:35:32.370+08:00  INFO   -         2026-08-18 14:35:32.370 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-20] ...
2026-08-18T22:35:32.374+08:00  INFO   -         2026-08-18 14:35:32.374 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-29] ...
2026-08-18T22:35:32.375+08:00  INFO   -         2026-08-18 14:35:32.373 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-36] ...
2026-08-18T22:35:32.376+08:00  INFO   -         2026-08-18 14:35:32.372 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [nio-8443-exec-5] ...
2026-08-18T22:35:32.380+08:00  INFO   -         2026-08-18 14:35:32.380 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [nio-8443-exec-3] ...
2026-08-18T22:35:32.383+08:00  INFO   -         2026-08-18 14:35:32.380 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-25] ...
2026-08-18T22:35:32.384+08:00  INFO   -         2026-08-18 14:35:32.384 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-37] ...
2026-08-18T22:35:32.384+08:00  INFO   -         2026-08-18 14:35:32.384 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-33] ...
2026-08-18T22:35:32.385+08:00  INFO   -         2026-08-18 14:35:32.384 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [nio-8443-exec-6] ...
2026-08-18T22:35:32.532+08:00  INFO   -         2026-08-18 14:35:32.532 - INFO 1 [replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4] [ default] --- [io-8443-exec-38] ...

Showing 20 of 96 results.
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### Java 源码帧

```powershell
python telemetry_api_client.py source --symbol-prefix org.apache.fineract b75b8bf2526128445498a37c5095e0ea --api-url http://1.14.96.57:8787
```

实际输出：

```text
Java source frames extracted from the trace exception and filtered by symbol prefix.
Symbol prefixes: org.apache.fineract

org.springframework.orm.jpa.JpaSystemException: Exception [EclipseLink-4002] (Eclipse Persistence Services - 4.0.9.v202601021151-061974965b9a70b72fdcb96dae36a4d6ef5df9ce): org.eclipse.persistence.exceptions.DatabaseException
Internal Exception: org.postgresql.util.PSQLException: ERROR: deadlock detected
  Detail: Process 41086 waits for ShareLock on transaction 83305; blocked by process 40560.
Process 40560 waits for ShareLock on transaction 83309; blocked by process 42852.
Process 42852 waits for ExclusiveLock on tuple (3,7) of relation 18652 of database 16387; blocked by process 41086.
  Hint: See server log for query details.
  Where: while updating tuple (3,7) in relation "m_savings_account"
Error Code: 0
Call: UPDATE "m_savings_account" SET "total_deposits_derived" = ?, "account_balance_derived" = ?, "last_modified_on_utc" = ?, "version" = ? WHERE (("id" = ?) AND ("version" = ?))
	bind => [6 parameters bound]
Query: UpdateObjectQuery(org.apache.fineract.portfolio.savings.domain.SavingsAccount@eca572c)
    at org.apache.fineract...saveTransactionToGenerateTransactionId(SavingsAccountDomainServiceJpa.java:256)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:215)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:165)
    at org.apache.fineract...deposit(SavingsAccountWritePlatformServiceJpaRepositoryImpl.java:312)
    at org.apache.fineract...processCommand(DepositSavingsAccountCommandHandler.java:40)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:94)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 38 frames.

org.postgresql.util.PSQLException: ERROR: deadlock detected
  Detail: Process 41086 waits for ShareLock on transaction 83305; blocked by process 40560.
Process 40560 waits for ShareLock on transaction 83309; blocked by process 42852.
Process 42852 waits for ExclusiveLock on tuple (3,7) of relation 18652 of database 16387; blocked by process 41086.
  Hint: See server log for query details.
  Where: while updating tuple (3,7) in relation "m_savings_account"
    at org.apache.fineract...saveTransactionToGenerateTransactionId(SavingsAccountDomainServiceJpa.java:256)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:215)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:165)
    at org.apache.fineract...deposit(SavingsAccountWritePlatformServiceJpaRepositoryImpl.java:312)
    at org.apache.fineract...processCommand(DepositSavingsAccountCommandHandler.java:40)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:94)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 38 frames.

org.postgresql.util.PSQLException: ERROR: current transaction is aborted, commands ignored until end of transaction block
    at org.apache.fineract...saveTransactionToGenerateTransactionId(SavingsAccountDomainServiceJpa.java:256)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:215)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:165)
    at org.apache.fineract...deposit(SavingsAccountWritePlatformServiceJpaRepositoryImpl.java:312)
    at org.apache.fineract...processCommand(DepositSavingsAccountCommandHandler.java:40)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:94)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 38 frames.

org.springframework.orm.jpa.JpaSystemException: Exception [EclipseLink-4002] (Eclipse Persistence Services - 4.0.9.v202601021151-061974965b9a70b72fdcb96dae36a4d6ef5df9ce): org.eclipse.persistence.exceptions.DatabaseException
Internal Exception: org.postgresql.util.PSQLException: ERROR: current transaction is aborted, commands ignored until end of transaction block
Error Code: 0
Call: UPDATE "m_savings_account" SET "total_deposits_derived" = ?, "account_balance_derived" = ?, "last_modified_on_utc" = ?, "version" = ? WHERE (("id" = ?) AND ("version" = ?))
	bind => [6 parameters bound]
Query: UpdateObjectQuery(org.apache.fineract.portfolio.savings.domain.SavingsAccount@eca572c)
    at org.apache.fineract...findOneByNameWithNotFoundDetection(GlobalConfigurationRepositoryWrapper.java:46)
    at org.apache.fineract...getGlobalConfigurationPropertyData(ConfigurationDomainServiceJpa.java:392)
    at org.apache.fineract...isPasswordForcedResetEnable(ConfigurationDomainServiceJpa.java:159)
    at org.apache.fineract...doesPasswordHasToBeRenewed(SpringSecurityPlatformSecurityContext.java:156)
    at org.apache.fineract...authenticatedUser(SpringSecurityPlatformSecurityContext.java:124)
    at org.apache.fineract...publishHookEvent(SynchronousCommandProcessingService.java:389)
    at org.apache.fineract...publishHookErrorEvent(SynchronousCommandProcessingService.java:234)
    at org.apache.fineract...persistFinalErrorResult(SynchronousCommandProcessingService.java:210)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:99)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 47 frames.

org.postgresql.util.PSQLException: ERROR: current transaction is aborted, commands ignored until end of transaction block
    at org.apache.fineract...findOneByNameWithNotFoundDetection(GlobalConfigurationRepositoryWrapper.java:46)
    at org.apache.fineract...getGlobalConfigurationPropertyData(ConfigurationDomainServiceJpa.java:392)
    at org.apache.fineract...isPasswordForcedResetEnable(ConfigurationDomainServiceJpa.java:159)
    at org.apache.fineract...doesPasswordHasToBeRenewed(SpringSecurityPlatformSecurityContext.java:156)
    at org.apache.fineract...authenticatedUser(SpringSecurityPlatformSecurityContext.java:124)
    at org.apache.fineract...publishHookEvent(SynchronousCommandProcessingService.java:389)
    at org.apache.fineract...publishHookErrorEvent(SynchronousCommandProcessingService.java:234)
    at org.apache.fineract...persistFinalErrorResult(SynchronousCommandProcessingService.java:210)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:99)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 47 frames.

org.postgresql.util.PSQLException: ERROR: current transaction is aborted, commands ignored until end of transaction block
    at org.apache.fineract...findOneByNameWithNotFoundDetection(GlobalConfigurationRepositoryWrapper.java:46)
    at org.apache.fineract...getGlobalConfigurationPropertyData(ConfigurationDomainServiceJpa.java:392)
    at org.apache.fineract...isPasswordForcedResetEnable(ConfigurationDomainServiceJpa.java:159)
    at org.apache.fineract...doesPasswordHasToBeRenewed(SpringSecurityPlatformSecurityContext.java:156)
    at org.apache.fineract...authenticatedUser(SpringSecurityPlatformSecurityContext.java:124)
    at org.apache.fineract...publishHookEvent(SynchronousCommandProcessingService.java:389)
    at org.apache.fineract...publishHookErrorEvent(SynchronousCommandProcessingService.java:234)
    at org.apache.fineract...persistFinalErrorResult(SynchronousCommandProcessingService.java:210)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:99)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 47 frames.

org.springframework.orm.jpa.JpaSystemException: Exception [EclipseLink-4002] (Eclipse Persistence Services - 4.0.9.v202601021151-061974965b9a70b72fdcb96dae36a4d6ef5df9ce): org.eclipse.persistence.exceptions.DatabaseException
Internal Exception: org.postgresql.util.PSQLException: ERROR: deadlock detected
  Detail: Process 41086 waits for ExclusiveLock on tuple (3,12) of relation 18652 of database 16387; blocked by process 43805.
Process 43805 waits for ShareLock on transaction 83318; blocked by process 40558.
Process 40558 waits for ExclusiveLock on tuple (2,45) of relation 18652 of database 16387; blocked by process 43806.
Process 43806 waits for ShareLock on transaction 83317; blocked by process 42264.
Process 42264 waits for ExclusiveLock on tuple (3,12) of relation 18652 of database 16387; blocked by process 41086.
  Hint: See server log for query details.
Error Code: 0
Call: UPDATE "m_savings_account" SET "total_deposits_derived" = ?, "total_withdrawals_derived" = ?, "account_balance_derived" = ?, "last_modified_on_utc" = ?, "version" = ? WHERE (("id" = ?) AND ("version" = ?))
	bind => [7 parameters bound]
Query: UpdateObjectQuery(org.apache.fineract.portfolio.savings.domain.SavingsAccount@76ea5853)
    at org.apache.fineract...saveTransactionToGenerateTransactionId(SavingsAccountDomainServiceJpa.java:256)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:215)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:165)
    at org.apache.fineract...deposit(SavingsAccountWritePlatformServiceJpaRepositoryImpl.java:312)
    at org.apache.fineract...processCommand(DepositSavingsAccountCommandHandler.java:40)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:94)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 38 frames.

org.postgresql.util.PSQLException: ERROR: deadlock detected
  Detail: Process 41086 waits for ExclusiveLock on tuple (3,12) of relation 18652 of database 16387; blocked by process 43805.
Process 43805 waits for ShareLock on transaction 83318; blocked by process 40558.
Process 40558 waits for ExclusiveLock on tuple (2,45) of relation 18652 of database 16387; blocked by process 43806.
Process 43806 waits for ShareLock on transaction 83317; blocked by process 42264.
Process 42264 waits for ExclusiveLock on tuple (3,12) of relation 18652 of database 16387; blocked by process 41086.
  Hint: See server log for query details.
    at org.apache.fineract...saveTransactionToGenerateTransactionId(SavingsAccountDomainServiceJpa.java:256)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:215)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:165)
    at org.apache.fineract...deposit(SavingsAccountWritePlatformServiceJpaRepositoryImpl.java:312)
    at org.apache.fineract...processCommand(DepositSavingsAccountCommandHandler.java:40)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:94)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 38 frames.

org.postgresql.util.PSQLException: ERROR: current transaction is aborted, commands ignored until end of transaction block
    at org.apache.fineract...saveTransactionToGenerateTransactionId(SavingsAccountDomainServiceJpa.java:256)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:215)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:165)
    at org.apache.fineract...deposit(SavingsAccountWritePlatformServiceJpaRepositoryImpl.java:312)
    at org.apache.fineract...processCommand(DepositSavingsAccountCommandHandler.java:40)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:94)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 38 frames.

org.springframework.orm.jpa.JpaOptimisticLockingFailureException: Exception [EclipseLink-5006] (Eclipse Persistence Services - 4.0.9.v202601021151-061974965b9a70b72fdcb96dae36a4d6ef5df9ce): org.eclipse.persistence.exceptions.OptimisticLockException
Exception Description: The object [org.apache.fineract.portfolio.savings.domain.SavingsAccount@1fd97437] cannot be updated because it has changed or been deleted since it was last read. 
Class> org.apache.fineract.portfolio.savings.domain.SavingsAccount Primary Key> 43
    at org.apache.fineract...findOneByNameWithNotFoundDetection(GlobalConfigurationRepositoryWrapper.java:46)
    at org.apache.fineract...getGlobalConfigurationPropertyData(ConfigurationDomainServiceJpa.java:392)
    at org.apache.fineract...isReversalTransactionAllowed(ConfigurationDomainServiceJpa.java:450)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:205)
    at org.apache.fineract...handleDeposit(SavingsAccountDomainServiceJpa.java:165)
    at org.apache.fineract...deposit(SavingsAccountWritePlatformServiceJpaRepositoryImpl.java:312)
    at org.apache.fineract...processCommand(DepositSavingsAccountCommandHandler.java:40)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:94)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
Showing 20 of 40 frames.

org.springframework.orm.jpa.JpaOptimisticLockingFailureException: Exception [EclipseLink-5006] (Eclipse Persistence Services - 4.0.9.v202601021151-061974965b9a70b72fdcb96dae36a4d6ef5df9ce): org.eclipse.persistence.exceptions.OptimisticLockException
Exception Description: The object [org.apache.fineract.portfolio.savings.domain.SavingsAccount@1fd97437] cannot be updated because it has changed or been deleted since it was last read. 
Class> org.apache.fineract.portfolio.savings.domain.SavingsAccount Primary Key> 43
    at org.apache.fineract...findOneByNameWithNotFoundDetection(GlobalConfigurationRepositoryWrapper.java:46)
    at org.apache.fineract...getGlobalConfigurationPropertyData(ConfigurationDomainServiceJpa.java:392)
    at org.apache.fineract...isPasswordForcedResetEnable(ConfigurationDomainServiceJpa.java:159)
    at org.apache.fineract...doesPasswordHasToBeRenewed(SpringSecurityPlatformSecurityContext.java:156)
    at org.apache.fineract...authenticatedUser(SpringSecurityPlatformSecurityContext.java:124)
    at org.apache.fineract...publishHookEvent(SynchronousCommandProcessingService.java:389)
    at org.apache.fineract...publishHookErrorEvent(SynchronousCommandProcessingService.java:234)
    at org.apache.fineract...persistFinalErrorResult(SynchronousCommandProcessingService.java:210)
    at org.apache.fineract...executeWithRetry(SynchronousCommandProcessingService.java:99)
    at org.apache.fineract...executeCommand(SynchronousCommandProcessingService.java:107)
    at org.apache.fineract...logCommandSource(PortfolioCommandSourceWritePlatformServiceImpl.java:81)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:321)
    at org.apache.fineract...transaction(SavingsAccountTransactionsApiResource.java:290)
    at org.apache.fineract...execute(SavingsAccountTransactionCommandStrategy.java:53)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:39)
    at org.apache.fineract...doFilter(IdempotencyStoreBatchFilter.java:44)
    at org.apache.fineract...serviceCall(BatchCallHandler.java:43)
    at org.apache.fineract...executeRequest(BatchApiServiceImpl.java:262)
    at org.apache.fineract...callRequestRecursive(BatchApiServiceImpl.java:215)
    at org.apache.fineract...handleRequestNodes(BatchApiServiceImpl.java:195)
Showing 20 of 38 frames.
```

第一条有效 Fineract 帧给出最直接的源码入口，但根本原因仍以历史 PR/修复 diff 为准。

### 回放中实际观察到的现象

10 组相反顺序批处理仅 3 组成功、7 组冲突失败，PostgreSQL deadlock 累计增量 19；单批最长约 13.6 秒，嵌套响应包含 HTTP 409 lock/query conflict。

### 诊断链

场景主指标异常 → `replay-1909-fc7a599b-43dd-4f46-8c79-d01c733887d4` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.12 FINERACT-2559

### 问题描述

高频贷款产品详情读取包含一条无业务作用的额外 classification query。

### 历史根本原因

`fetchClassificationMappings` 调用 `findAllChargeOffReasonsMappings` 后丢弃结果，再执行真正查询。

### 上游 PR 如何修复

PR #5724 / `ee8d0667e`（merge `39e5d52bf`）删除被丢弃的 repository 调用。

### PR 代码变更明细与设计理由

- [PR #5724](https://github.com/apache/fineract/pull/5724) 的生产修改只有一行：从 `ProductToGLAccountMappingReadPlatformServiceImpl.fetchClassificationMappings` 删除 `findAllChargeOffReasonsMappings(...)`。
- 方法真正返回的是 capitalized-income 或 buy-down-fee classification mappings；被删除查询的结果既未赋值也未参与后续映射，是纯额外数据库往返。
- 删除这行不会改变 API 数据语义，却消除每次贷款产品详情读取的一条 classification SELECT。该 PR 的局部性也使回放中的查询计数差异能直接归因于这一调用。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:35:48.2590749+08:00`
- 结束：`2026-08-18T22:35:49.2214965+08:00`
- Correlation ID：`replay-2559-e6d645e2-11ee-46c6-8470-e41c95c169d9`
- Exit code：`0`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --metric commits_rate --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:35:43+08:00 --until 2026-08-18T22:35:54+08:00 --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T22:35:43.000+08:00                                                                                           
end     2026-08-18T22:35:54.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  1       185.898  185.898  185.898  2026-08-18T22:35:43.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:35:43.000+08:00  185.898  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:35:43+08:00 --until 2026-08-18T22:35:54+08:00 --correlation-id replay-2559-e6d645e2-11ee-46c6-8470-e41c95c169d9 --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:35:43.000+08:00                                                                                           
end      2026-08-18T22:35:54.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2559-e6d645e2-11ee-46c6-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:35:48.451+08:00  f358b89bd751fc5940b7f554968cb066  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/classification-mappings  690          {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace f358b89bd751fc5940b7f554968cb066 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  813  

SPANS
Start Time                     Service                  Name                                                                                 Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  -----------------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:35:48.451+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/classification-mappings                690.129      7QZGiFLm28c=  -             
2026-08-18T22:35:48.452+08:00  fineract-replay-unified  SELECT fineract_tenants                                                              0.492815     FVL+lLlSGkg=  7QZGiFLm28c=  
2026-08-18T22:35:48.453+08:00  fineract-replay-unified  SELECT fineract_tenants                                                              0.38914      ySzQBpT9qGo=  7QZGiFLm28c=  
2026-08-18T22:35:48.454+08:00  fineract-replay-unified  SELECT fineract_default                                                              0.326363     6VFfSTM9jGA=  7bLCFgivU4Q=  
2026-08-18T22:35:48.454+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                              0.179967     HdEZV+qJXe4=  7bLCFgivU4Q=  
2026-08-18T22:35:48.454+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                          0.816481     7bLCFgivU4Q=  7QZGiFLm28c=  
2026-08-18T22:35:48.455+08:00  fineract-replay-unified  SELECT fineract_default                                                              0.409578     d83pAFLJ9ZI=  MAb29mSdsA4=  
2026-08-18T22:35:48.455+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                                 1.69615      MAb29mSdsA4=  7QZGiFLm28c=  
2026-08-18T22:35:48.456+08:00  fineract-replay-unified  SELECT fineract_default                                                              0.415811     f3lqLeirC0g=  MAb29mSdsA4=  
2026-08-18T22:35:48.458+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                          0.613211     vBZfeiUdyrw=  +bVED2sTmGg=  
2026-08-18T22:35:48.458+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                                  0.921309     +bVED2sTmGg=  7QZGiFLm28c=  
2026-08-18T22:35:48.480+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                              0.34046      zweRlfE6fVg=  bp9phtAYd5E=  
2026-08-18T22:35:48.480+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                          0.918895     bp9phtAYd5E=  7QZGiFLm28c=  
2026-08-18T22:35:48.497+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllCapitalizedIncomeClassificationsMappings  402.206      0ntJGbzH790=  7QZGiFLm28c=  
2026-08-18T22:35:48.887+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          5.78528      gseqiqj4+T8=  0ntJGbzH790=  
2026-08-18T22:35:48.901+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllChargeOffReasonsMappings                  5.45815      6n0s3eSrhrY=  7QZGiFLm28c=  
2026-08-18T22:35:48.905+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          0.550012     W1iK3WBzzHc=  6n0s3eSrhrY=  
2026-08-18T22:35:48.906+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          0.227057     VaH1U/LCQo4=  e55ygaZ9nU8=  
2026-08-18T22:35:48.906+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllCapitalizedIncomeClassificationsMappings  0.498596     e55ygaZ9nU8=  7QZGiFLm28c=  
2026-08-18T22:35:48.907+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          0.298952     CfNHYELa5RE=  Tx/TtWPUsIo=  

Showing 20 of 813 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:35:43+08:00 --until 2026-08-18T22:35:54+08:00 --correlation-id replay-2559-e6d645e2-11ee-46c6-8470-e41c95c169d9 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:35:43.000+08:00                                                                                           
end      2026-08-18T22:35:54.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2559-e6d645e2-11ee-46c6-8470-e41c95c169d9","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:35:48.460+08:00  INFO   -         2026-08-18 14:35:48.460 - INFO 1 [replay-2559-e6d645e2-11ee-46c6-8470-e41c95c169d9] [ default] --- [io-8443-exec-31] ...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

目标循环执行 200 次，HTTP 200、796.258 ms。DB 提交率与 correlation Trace 表示该路径的重复工作量。

### 诊断链

场景主指标异常 → `replay-2559-e6d645e2-11ee-46c6-8470-e41c95c169d9` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.13 FINERACT-2348

### 问题描述

摊销 allocation mapping 大表按贷款/交易外键查询时退化为顺序扫描。

### 历史根本原因

`m_loan_amortization_allocation_mapping` 的 loan 与 transaction 查找列缺少索引。

### 上游 PR 如何修复

PR #5085 / `334da61ed` 用 Liquibase 为三个查找/外键列增加索引。

### PR 代码变更明细与设计理由

- [PR #5085](https://github.com/apache/fineract/pull/5085) 修改 `0195_create_loan_amortization_allocation_mapping.xml`，为 `loan_id`、`base_loan_transaction_id`、`amortization_loan_transaction_id` 分别增加索引及 `indexExists` 前置检查。
- PostgreSQL 路径使用 `CREATE INDEX CONCURRENTLY` 并设置 `runInTransaction=false`，索引名分别为 `idx_m_loan_am_all_map_base_loan_id`、`idx_m_loan_am_all_map_base_loan_txn_id`、`idx_m_loan_am_all_map_amort_loan_txn_id`。
- 这些列既是业务查找条件也是外键关联键；没有索引时数据量增大便只能 Seq Scan。并发建索引减少升级期间写锁影响，前置检查则保证迁移可安全重复/兼容已有手工索引。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:35:51.2733310+08:00`
- 结束：`2026-08-18T22:36:06.6655886+08:00`
- Correlation ID：`replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887`
- Exit code：`0`
- Regression phase：`replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-regression`
- Fixed phase：`replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-fixed`

### 遥测查询与实际输出

#### 表顺序读取

```powershell
python telemetry_api_client.py database --metric rows_seq_read --table m_loan_transaction --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:35:46+08:00 --until 2026-08-18T22:36:11+08:00 --step 15s
```

实际输出：

```text
Rows read by sequential scans of the selected PostgreSQL table.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_rows_seq_read                                                                                                
unit    rows                                                                                                                    
start   2026-08-18T22:35:46.000+08:00                                                                                           
end     2026-08-18T22:36:11.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_loan_...

SUMMARY
Metric                    Unit  Points  Minimum  Maximum  Latest  Latest time                  
------------------------  ----  ------  -------  -------  ------  -----------------------------
postgresql_rows_seq_read  rows  2       4896     4896     4896    2026-08-18T22:36:01.000+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-18T22:35:46.000+08:00  4896   true 
2026-08-18T22:36:01.000+08:00  4896   true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Regression Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:35:46+08:00 --until 2026-08-18T22:36:11+08:00 --correlation-id replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:35:46.000+08:00                                                                                           
end      2026-08-18T22:36:11.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2348-f17f6c38-9f39-473d-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:36:04.501+08:00  c5513eac09ed7ad55d5ed02d6c9bffbc  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation  451          {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### Regression 完整 Trace

```powershell
python telemetry_api_client.py trace c5513eac09ed7ad55d5ed02d6c9bffbc --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  19   

SPANS
Start Time                     Service                  Name                                                                         Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:36:04.501+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation        451.908      XqQr+vCoaMI=  -             
2026-08-18T22:36:04.504+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      1.67723      p9YrYvUYiAk=  XqQr+vCoaMI=  
2026-08-18T22:36:04.506+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      0.592853     uTGmcL6BFRQ=  XqQr+vCoaMI=  
2026-08-18T22:36:04.506+08:00  fineract-replay-unified  SELECT fineract_default                                                      60.0836      ikY+pyqPd8w=  3/3yK0Vt8kI=  
2026-08-18T22:36:04.506+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  63.3116      3/3yK0Vt8kI=  XqQr+vCoaMI=  
2026-08-18T22:36:04.567+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      3.03608      lgsrtFbUAWA=  3/3yK0Vt8kI=  
2026-08-18T22:36:04.570+08:00  fineract-replay-unified  SELECT fineract_default                                                      31.1106      x1swqbvgKAQ=  ycqD6kAJ7aA=  
2026-08-18T22:36:04.570+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                         32.138       ycqD6kAJ7aA=  XqQr+vCoaMI=  
2026-08-18T22:36:04.602+08:00  fineract-replay-unified  SELECT fineract_default                                                      0.624892     Jwg2YyO3sM8=  ycqD6kAJ7aA=  
2026-08-18T22:36:04.603+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                  11.3252      uL4vRx+cl6U=  Erdiu1wTXZ4=  
2026-08-18T22:36:04.603+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                          11.4672      Erdiu1wTXZ4=  XqQr+vCoaMI=  
2026-08-18T22:36:04.640+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      0.416582     69lI4umYqzY=  os6r3lCc/hw=  
2026-08-18T22:36:04.640+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  0.692841     os6r3lCc/hw=  XqQr+vCoaMI=  
2026-08-18T22:36:04.645+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  243.107      rwmmrSuWhCA=  XqQr+vCoaMI=  
2026-08-18T22:36:04.837+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               47.3838      pwrAKMmKy3c=  rwmmrSuWhCA=  
2026-08-18T22:36:04.888+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               27.29        2s672YUx9Wg=  1l9B05IihtQ=  
2026-08-18T22:36:04.888+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  27.5376      1l9B05IihtQ=  XqQr+vCoaMI=  
2026-08-18T22:36:04.916+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               26.9583      DgkLWAm0UMA=  9y1TuO4ZzbI=  
2026-08-18T22:36:04.916+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  27.1967      9y1TuO4ZzbI=  XqQr+vCoaMI=
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Fixed Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:35:46+08:00 --until 2026-08-18T22:36:11+08:00 --correlation-id replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-fixed --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:35:46.000+08:00                                                                                           
end      2026-08-18T22:36:11.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2348-f17f6c38-9f39-473d-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:36:05.655+08:00  f287ed2c0e3da70cafbcf32046acf894  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation  271          {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### Fixed 完整 Trace

```powershell
python telemetry_api_client.py trace f287ed2c0e3da70cafbcf32046acf894 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  17   

SPANS
Start Time                     Service                  Name                                                                         Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:36:05.655+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation        271.858      bPXyRL0i+y4=  -             
2026-08-18T22:36:05.665+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      1.44909      594mJab3hjk=  bPXyRL0i+y4=  
2026-08-18T22:36:05.670+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      0.241082     00dGApZW+pY=  bPXyRL0i+y4=  
2026-08-18T22:36:05.671+08:00  fineract-replay-unified  SELECT fineract_default                                                      164.355      2opCVBGmhsw=  0RbmwDwhAeE=  
2026-08-18T22:36:05.671+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  167.424      0RbmwDwhAeE=  bPXyRL0i+y4=  
2026-08-18T22:36:05.835+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      2.23777      xYgoUQuhkCQ=  0RbmwDwhAeE=  
2026-08-18T22:36:05.839+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                         25.9584      hzOtfJ6wvEM=  bPXyRL0i+y4=  
2026-08-18T22:36:05.840+08:00  fineract-replay-unified  SELECT fineract_default                                                      20.3089      7Sp9/d5gvy0=  hzOtfJ6wvEM=  
2026-08-18T22:36:05.862+08:00  fineract-replay-unified  SELECT fineract_default                                                      2.27659      LaGXgYrOD5E=  hzOtfJ6wvEM=  
2026-08-18T22:36:05.877+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      0.291097     60bHLEhN6hY=  pzpwX5h1j6E=  
2026-08-18T22:36:05.877+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  1.14611      pzpwX5h1j6E=  bPXyRL0i+y4=  
2026-08-18T22:36:05.878+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  36.3228      WbacWtRnjVo=  bPXyRL0i+y4=  
2026-08-18T22:36:05.879+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               34.385       66jpIGXAK0w=  WbacWtRnjVo=  
2026-08-18T22:36:05.914+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  4.65254      6TjL6f89Dpw=  bPXyRL0i+y4=  
2026-08-18T22:36:05.915+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               3.51489      VainyVaRqoE=  6TjL6f89Dpw=  
2026-08-18T22:36:05.919+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  2.4112       TD906VJV+2w=  bPXyRL0i+y4=  
2026-08-18T22:36:05.920+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               1.65922      UsFtpqrno74=  TD906VJV+2w=
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:35:46+08:00 --until 2026-08-18T22:36:11+08:00 --correlation-id replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:35:46.000+08:00                                                                                           
end      2026-08-18T22:36:11.000+08:00                                                                                           
count    2                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:36:04.615+08:00  INFO   -         2026-08-18 14:36:04.614 - INFO 1 [replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-regression] [ default] --- [io-844...
2026-08-18T22:36:05.868+08:00  INFO   -         2026-08-18 14:36:05.867 - INFO 1 [replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-fixed] [ default] --- [io-8443-exe...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

#### EXPLAIN 与 API 对照

```json
{
  "scenario": "FINERACT-2348",
  "start": "2026-08-18T22:35:51.558+08:00",
  "end": "2026-08-18T22:36:06.628+08:00",
  "correlation_id": "replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887",
  "regression_correlation_id": "replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-regression",
  "fixed_correlation_id": "replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-fixed",
  "fixture_rows": 250000,
  "target_rows": 1000,
  "loan_id": 2,
  "base_transaction_id": 1,
  "regression_plan": "Finalize Aggregate  (cost=6047.13..6047.14 rows=1 width=32) (actual time=35.813..48.218 rows=1.00 loops=1)\n  Buffers: shared hit=2841\n  ->  Gather  (cost=6046.90..6047.11 rows=2 width=32) (actual time=26.332..48.207 rows=2.00 loops=1)\n        Workers Planned: 1\n        Workers Launched: 1\n        Buffers: shared hit=2841\n        ->  Partial Aggregate  (cost=5046.90..5046.91 rows=1 width=32) (actual time=10.696..10.697 rows=1.00 loops=2)\n              Buffers: shared hit=2841\n              ->  Parallel Seq Scan on m_loan_amortization_allocation_mapping  (cost=0.00..5046.88 rows=2 width=12) (actual time=0.005..10.513 rows=500.00 loops=2)\n                    Filter: ((base_loan_transaction_id = '1'::smallint) AND (loan_id = '2'::smallint))\n                    Rows Removed by Filter: 124500\n                    Buffers: shared hit=2841\nPlanning:\n  Buffers: shared hit=47\nPlanning Time: 0.199 ms\nExecution Time: 48.252 ms",
  "fixed_plan": "Aggregate  (cost=33.51..33.52 rows=1 width=32) (actual time=7.697..7.698 rows=1.00 loops=1)\n  Buffers: shared hit=15 read=6\n  ->  Bitmap Heap Scan on m_loan_amortization_allocation_mapping  (cost=21.72..33.47 rows=3 width=12) (actual time=7.380..7.470 rows=1000.00 loops=1)\n        Recheck Cond: ((base_loan_transaction_id = '1'::smallint) AND (loan_id = '2'::smallint))\n        Heap Blocks: exact=12\n        Buffers: shared hit=15 read=6\n        ->  BitmapAnd  (cost=21.72..21.72 rows=3 width=0) (actual time=7.369..7.369 rows=0.00 loops=1)\n              Buffers: shared hit=3 read=6\n              ->  Bitmap Index Scan on idx_m_loan_am_all_map_base_loan_txn_id  (cost=0.00..10.73 rows=842 width=0) (actual time=3.022..3.022 rows=1000.00 loops=1)\n                    Index Cond: (base_loan_transaction_id = '1'::smallint)\n                    Index Searches: 1\n                    Buffers: shared hit=3 read=3\n              ->  Bitmap Index Scan on idx_m_loan_am_all_map_base_loan_id  (cost=0.00..10.73 rows=842 width=0) (actual time=4.344..4.345 rows=1000.00 loops=1)\n                    Index Cond: (loan_id = '2'::smallint)\n                    Index Searches: 1\n                    Buffers: shared read=3\nPlanning:\n  Buffers: shared hit=14 read=3\nPlanning Time: 3.900 ms\nExecution Time: 7.722 ms",
  "regression_table_stats": {
    "seq_scan": 4,
    "idx_scan": 0,
    "seq_tup_read": 281688,
    "idx_tup_fetch": 0,
    "live_rows": 0
  },
  "fixed_table_stats": {
    "seq_scan": 0,
    "idx_scan": 0,
    "seq_tup_read": 0,
    "idx_tup_fetch": 0,
    "live_rows": 0
  },
  "requests": [
    {
      "http_status": 200,
      "duration_ms": 553.394,
      "correlation_id": "replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-regression",
      "response": {
        "iterations": 3,
        "baseTransactionId": 1,
        "amount": 2348000.001,
        "loanId": 2
      }
    },
    {
      "http_status": 200,
      "duration_ms": 381.475,
      "correlation_id": "replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887-fixed",
      "response": {
        "iterations": 3,
        "baseTransactionId": 1,
        "amount": 2348000.001,
        "loanId": 2
      }
    }
  ]
}
```

### 回放中实际观察到的现象

250,000 行 fixture 下，回归计划为 Parallel Seq Scan，计划执行 48.252 ms；修复后 BitmapAnd 使用两个索引，执行 7.722 ms。API 从 553.394 ms 改善到 381.475 ms。

### 诊断链

场景主指标异常 → `replay-2348-f17f6c38-9f39-473d-912d-0d3770ec4887` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.14 FINERACT-2181

### 问题描述

升级 pgjdbc 后 metadata/普通 JDBC 路径普遍变慢，而 SQL/计划没有对应变化。

### 历史根本原因

pgjdbc 42.7.5 存在上游性能回归，根因不在 Fineract 业务查询。

### 上游 PR 如何修复

PR #4502 / `479248433`（merge `83039b498`）固定/降级到 42.7.4 并限制 Renovate。

### PR 代码变更明细与设计理由

- [PR #4502](https://github.com/apache/fineract/pull/4502) 在 `org.apache.fineract.dependencies.gradle` 将 `org.postgresql:postgresql` 从 `42.7.5` 降回 `42.7.4`，并在注释中关联 pgjdbc #3511 性能问题；同时限制自动升级避免立即重新引入该版本。
- Fineract 的 SQL、schema 与业务调用没有修改，因为退化发生在 JDBC driver 的 metadata/执行路径。固定已知良好版本可恢复旧性能，也是该上游依赖问题下比修改业务查询更正确的隔离措施。
- 因而此场景的代码定位终点应是依赖清单和 driver 版本，而非把没有变化的 SQL 误判为数据库索引缺陷。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:36:08.6750250+08:00`
- 结束：`2026-08-18T22:36:22.8962920+08:00`
- Correlation ID：`replay-2181-27ec2371-b543-4b7e-9436-de7bcbaf39b6`
- Exit code：`0`
- Regression phase：`replay-2181-27ec2371-b543-4b7e-9436-de7bcbaf39b6-regression`

### 遥测查询与实际输出

#### CPU

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:36:03+08:00 --until 2026-08-18T22:36:27+08:00 --step 15s
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-18T22:36:03.000+08:00                            
end     2026-08-18T22:36:27.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  2       19.9004  20.0397  19.9004  2026-08-18T22:36:18.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:36:03.000+08:00  20.0397  true 
2026-08-18T22:36:18.000+08:00  19.9004  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:36:03+08:00 --until 2026-08-18T22:36:27+08:00 --correlation-id replay-2181-27ec2371-b543-4b7e-9436-de7bcbaf39b6-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:36:03.000+08:00                                                                                           
end      2026-08-18T22:36:27.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2181-27ec2371-b543-4b7e-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                      Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:36:08.873+08:00  dd75b1e93cb736d5659fcf5d646add31  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/jdbc-cross-reference  13942        {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace dd75b1e93cb736d5659fcf5d646add31 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  115  

SPANS
Start Time                     Service                  Name                                                                Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:36:08.873+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/jdbc-cross-reference  13942.7      M+q2VKdYmnM=  -             
2026-08-18T22:36:08.878+08:00  fineract-replay-unified  SELECT fineract_tenants                                             0.573005     EwOEwtUUlHE=  M+q2VKdYmnM=  
2026-08-18T22:36:08.879+08:00  fineract-replay-unified  SELECT fineract_tenants                                             1.10288      tnA+Ju+0SCQ=  M+q2VKdYmnM=  
2026-08-18T22:36:08.880+08:00  fineract-replay-unified  SELECT fineract_default                                             2.40213      s/DhH+X5Td8=  xqp8r3Z7wYg=  
2026-08-18T22:36:08.880+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         3.28425      xqp8r3Z7wYg=  M+q2VKdYmnM=  
2026-08-18T22:36:08.882+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             0.745099     shbCFhddpww=  xqp8r3Z7wYg=  
2026-08-18T22:36:08.883+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                9.86995      4QGIjgMeDEI=  M+q2VKdYmnM=  
2026-08-18T22:36:08.884+08:00  fineract-replay-unified  SELECT fineract_default                                             7.7636       VazUPXJLQoA=  4QGIjgMeDEI=  
2026-08-18T22:36:08.892+08:00  fineract-replay-unified  SELECT fineract_default                                             0.71412      ybdS2er/nJo=  4QGIjgMeDEI=  
2026-08-18T22:36:08.893+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                 4.43511      d9lD3yBoy30=  M+q2VKdYmnM=  
2026-08-18T22:36:08.894+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                         4.0255       gQZGCE9dmQU=  d9lD3yBoy30=  
2026-08-18T22:36:08.918+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         0.464001     P7rO7SW0Kp8=  M+q2VKdYmnM=  
2026-08-18T22:36:08.919+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             0.257063     0P7jqCqs56M=  P7rO7SW0Kp8=  
2026-08-18T22:36:08.927+08:00  fineract-replay-unified  SELECT fineract_default                                             156.12       n0nHtHPlQdI=  M+q2VKdYmnM=  
2026-08-18T22:36:09.134+08:00  fineract-replay-unified  SELECT pg_catalog.pg_settings                                       6.72806      qc5iWTqAyao=  M+q2VKdYmnM=  
2026-08-18T22:36:09.157+08:00  fineract-replay-unified  SELECT fineract_default                                             292.795      nOIbFzNXGFE=  M+q2VKdYmnM=  
2026-08-18T22:36:09.458+08:00  fineract-replay-unified  SELECT fineract_default                                             252.2        0gtEPUEFitk=  M+q2VKdYmnM=  
2026-08-18T22:36:09.717+08:00  fineract-replay-unified  SELECT fineract_default                                             103.279      2ANGgYKGH4A=  M+q2VKdYmnM=  
2026-08-18T22:36:09.826+08:00  fineract-replay-unified  SELECT fineract_default                                             121.937      KjmdwzRL4vo=  M+q2VKdYmnM=  
2026-08-18T22:36:09.953+08:00  fineract-replay-unified  SELECT fineract_default                                             112.51       YkP01DefGUg=  M+q2VKdYmnM=  

Showing 20 of 115 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:36:03+08:00 --until 2026-08-18T22:36:27+08:00 --correlation-id replay-2181-27ec2371-b543-4b7e-9436-de7bcbaf39b6-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:36:03.000+08:00                                                                                           
end      2026-08-18T22:36:27.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2181-27ec2371-b543-4b7e-9436-de7bcbaf39b6-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:36:08.899+08:00  INFO   -         2026-08-18 14:36:08.899 - INFO 1 [replay-2181-27ec2371-b543-4b7e-9436-de7bcbaf39b6-regression] [ default] --- [io-844...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

对 100 个 relation 执行 JDBC metadata 读取，返回 188 行，服务端 13,889 ms、HTTP 14,061.26 ms；CPU 与长 Trace 描述 metadata 枚举成本。

### 诊断链

场景主指标异常 → `replay-2181-27ec2371-b543-4b7e-9436-de7bcbaf39b6-regression` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.15 FINERACT-2455

### 问题描述

异步外部事件 batch cardinality 变化时产生多种 SQL/plan 形状与 job 延迟。

### 历史根本原因

Spring Data 将 `WHERE id IN :ids` 展开为随 ids 数量变化的 PostgreSQL SQL。

### 上游 PR 如何修复

PR #5977 / `8edd05ca8`（merge `57fa52e68`）改用稳定的 `id = ANY (?)` 数组参数。

### PR 代码变更明细与设计理由

- [PR #5977](https://github.com/apache/fineract/pull/5977) 新增 `CustomExternalEventRepository`/`Impl`，让 `ExternalEventRepository` 组合该自定义接口，并移除原 Spring Data `WHERE e.id IN :ids` update。
- 自定义实现使用 `DatabaseSpecificSQLGenerator.in("id", ids)`：PostgreSQL 生成 `id = ANY (?)` 并通过 `inParametersFor` 绑定一个数组参数；空列表直接返回。对应测试验证 SQL 与绑定值。
- 旧 `IN ($1,...,$N)` 的 SQL 文本和参数数目随 batch cardinality 改变，造成多种 statement/plan shape。数组参数使不同批量共用稳定 SQL，降低解析/规划与 plan-cache 膨胀，同时保持一次批量更新的语义。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:36:24.8670624+08:00`
- 结束：`2026-08-18T22:36:36.4430896+08:00`
- Correlation ID：`replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe`
- Exit code：`0`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --metric commits_rate --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:36:19+08:00 --until 2026-08-18T22:36:41+08:00 --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T22:36:19.000+08:00                                                                                           
end     2026-08-18T22:36:41.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  2       185.919  187.766  185.919  2026-08-18T22:36:34.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T22:36:19.000+08:00  187.766  true 
2026-08-18T22:36:34.000+08:00  185.919  true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:36:19+08:00 --until 2026-08-18T22:36:41+08:00 --correlation-id replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:36:19.000+08:00                                                                                           
end      2026-08-18T22:36:41.000+08:00                                                                                           
count    12                                                                                                                      
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2455-4132f8ac-cd22-49cd-b...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                  Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:36:34.702+08:00  987d235ad775e7f361146fd59ac59029  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  1534         {}           1                 
2026-08-18T22:36:34.121+08:00  26a355b56689467fdbe3d2d1edd42304  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  360          {}           1                 
2026-08-18T22:36:30.706+08:00  0e412aada5bbdd74249e850f56084320  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  3180         {}           1                 
2026-08-18T22:36:30.508+08:00  35ff3c52f37df39285c0aa349baa6aee  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  27           {}           1                 
2026-08-18T22:36:29.978+08:00  c30b2f5fe7cecb441adfacb774893caa  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  400          {}           1                 
2026-08-18T22:36:29.716+08:00  e5cf34d181f15d29c11dfa3f8ffcae26  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  79           {}           1                 
2026-08-18T22:36:29.388+08:00  8c5242457219acffa829af4ca36fe286  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  193          {}           1                 
2026-08-18T22:36:29.140+08:00  2c6a9248f77c73795900045bdd42641b  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  39           {}           1                 
2026-08-18T22:36:27.941+08:00  f497838e3a21b6aad5366fcfeb0419b9  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  1048         {}           1                 
2026-08-18T22:36:27.613+08:00  ca5245846f70e30b2f303538aff91fda  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  143          {}           1                 
2026-08-18T22:36:26.991+08:00  610aaeb78ba5ba0ce883fadf2c4e8299  fineract-replay-unified  POST /fineract-provider/api/v1/clients                          439          {}           1                 
2026-08-18T22:36:26.057+08:00  22612a4a2afe751b84dae2d2ea7469ca  fineract-replay-unified  PUT /fineract-provider/api/v1/externalevents/configuration      806          {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 0e412aada5bbdd74249e850f56084320 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  116  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:36:30.706+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events   3180.6       /FAavQJSiu4=  -             
2026-08-18T22:36:30.707+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.252875     oKuxWdEYnBw=  /FAavQJSiu4=  
2026-08-18T22:36:30.708+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.145132     2Qn7JevDCSQ=  v06Dugw4ies=  
2026-08-18T22:36:30.708+08:00  fineract-replay-unified  SELECT fineract_default                                          0.235422     mknPmVsLWZQ=  /GqvBLlcP8E=  
2026-08-18T22:36:30.708+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.534183     v06Dugw4ies=  /FAavQJSiu4=  
2026-08-18T22:36:30.708+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             0.615164     /GqvBLlcP8E=  /FAavQJSiu4=  
2026-08-18T22:36:30.709+08:00  fineract-replay-unified  SELECT fineract_default                                          0.18613      VRy2vahJ3uE=  /GqvBLlcP8E=  
2026-08-18T22:36:30.711+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.79434      yLkkveYwfQU=  /FAavQJSiu4=  
2026-08-18T22:36:30.712+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.136085     DAVlaahHEbo=  yLkkveYwfQU=  
2026-08-18T22:36:30.712+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.089268     f8VV8210DBo=  cZ/BkMn0ekA=  
2026-08-18T22:36:30.712+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.145935     cZ/BkMn0ekA=  /FAavQJSiu4=  
2026-08-18T22:36:30.712+08:00  fineract-replay-unified  ExternalEventRepository.findByStatusOrderByBusinessDateAscIdAsc  5.01134      zSCVnbcO45M=  /FAavQJSiu4=  
2026-08-18T22:36:30.715+08:00  fineract-replay-unified  SELECT fineract_default.m_external_event                         0.571573     G7xFZxeJGv8=  zSCVnbcO45M=  
2026-08-18T22:36:30.734+08:00  fineract-replay-unified  fineract.replay.events publish                                   9.00176      lQgvb2HCC88=  /FAavQJSiu4=  
2026-08-18T22:36:30.743+08:00  fineract-replay-unified  fineract.replay.events publish                                   5.15644      y+RkZ3anJEs=  /FAavQJSiu4=  
2026-08-18T22:36:30.748+08:00  fineract-replay-unified  fineract.replay.events publish                                   5.40737      wm+a1lIQT/8=  /FAavQJSiu4=  
2026-08-18T22:36:30.754+08:00  fineract-replay-unified  fineract.replay.events publish                                   6.56505      RYuCv/AEvHo=  /FAavQJSiu4=  
2026-08-18T22:36:30.760+08:00  fineract-replay-unified  fineract.replay.events publish                                   7.15547      c5WT/ePpfTY=  /FAavQJSiu4=  
2026-08-18T22:36:30.767+08:00  fineract-replay-unified  fineract.replay.events publish                                   5.99888      LcVLz/+Kxxo=  /FAavQJSiu4=  
2026-08-18T22:36:30.773+08:00  fineract-replay-unified  fineract.replay.events publish                                   5.82787      13F2fc3vlHo=  /FAavQJSiu4=  

Showing 20 of 116 spans.
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:36:19+08:00 --until 2026-08-18T22:36:41+08:00 --correlation-id replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:36:19.000+08:00                                                                                           
end      2026-08-18T22:36:41.000+08:00                                                                                           
count    12                                                                                                                      
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:36:26.211+08:00  INFO   -         2026-08-18 14:36:26.210 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-34] ...
2026-08-18T22:36:26.999+08:00  INFO   -         2026-08-18 14:36:26.999 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-32] ...
2026-08-18T22:36:27.620+08:00  INFO   -         2026-08-18 14:36:27.620 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-25] ...
2026-08-18T22:36:27.945+08:00  INFO   -         2026-08-18 14:36:27.945 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-36] ...
2026-08-18T22:36:29.148+08:00  INFO   -         2026-08-18 14:36:29.148 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-30] ...
2026-08-18T22:36:29.413+08:00  INFO   -         2026-08-18 14:36:29.410 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-38] ...
2026-08-18T22:36:29.740+08:00  INFO   -         2026-08-18 14:36:29.740 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [nio-8443-exec-3] ...
2026-08-18T22:36:29.991+08:00  INFO   -         2026-08-18 14:36:29.987 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-31] ...
2026-08-18T22:36:30.514+08:00  INFO   -         2026-08-18 14:36:30.514 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-33] ...
2026-08-18T22:36:30.709+08:00  INFO   -         2026-08-18 14:36:30.709 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-18] ...
2026-08-18T22:36:34.313+08:00  INFO   -         2026-08-18 14:36:34.312 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [nio-8443-exec-6] ...
2026-08-18T22:36:34.716+08:00  INFO   -         2026-08-18 14:36:34.716 - INFO 1 [replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe] [ default] --- [io-8443-exec-12] ...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

### 回放中实际观察到的现象

同一真实 external-event 路径按 1/10/50/100/250 batch 执行，100 batch 最慢 3,292.206 ms；最终 event_count=411、statement_shape_count=3，DB 与 Trace 可观察计划/语句形态膨胀。

### 诊断链

场景主指标异常 → `replay-2455-4132f8ac-cd22-49cd-beba-b6b349ae3fbe` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 3.16 FINERACT-2081

### 问题描述

Calendar API 在大规模 `m_calendar_instance` 上按 entity 查找时变慢。

### 历史根本原因

表缺少 `(entity_id, entity_type_enum)` 复合索引；这不是物理行顺序改变。

### 上游 PR 如何修复

PR #4390 / `710ba39d9` 的 Liquibase XML 创建 `idx_m_calendar_instance_entity_id_entity_type`，列顺序正是 `entity_id`,`entity_type_enum`。

### PR 代码变更明细与设计理由

- [PR #4390](https://github.com/apache/fineract/pull/4390) 新增 tenant changeset `0167_create_m_calendar_instance_index.xml` 并接入 changelog；没有修改 Calendar Java 查询。
- PostgreSQL 使用非事务 `CREATE INDEX CONCURRENTLY idx_m_calendar_instance_entity_id_entity_type ON m_calendar_instance(entity_id, entity_type_enum)`；MySQL 使用等价 `createIndex`。两者都有按相同列序检查的 `indexExists` 前置条件。
- API 的高频谓词同时按 `entity_id` 与 `entity_type_enum` 定位 calendar instance。以该顺序建立复合 B-tree 后可由目标 entity 快速缩小范围并继续匹配类型，避免对数百万行做 Seq Scan；问题是缺失复合索引，而不是物理行顺序改变。

### 回放设计

通过 unified runner 调用受影响的真实 Fineract API/作业路径；fixture、并发和循环次数保持有界。遥测关联只使用本轮 correlation ID，不采用 trace 排名猜测。

### 回放标识

- 开始：`2026-08-18T22:36:38.4159477+08:00`
- 结束：`2026-08-18T22:40:00.1083172+08:00`
- Correlation ID：`replay-2081-498a834f-76fd-471f-b826-c449034baeec`
- Exit code：`0`
- Regression phase：`replay-2081-498a834f-76fd-471f-b826-c449034baeec-regression`
- Fixed phase：`replay-2081-498a834f-76fd-471f-b826-c449034baeec-fixed`

### 遥测查询与实际输出

#### 表顺序读取

```powershell
python telemetry_api_client.py database --metric rows_seq_read --table m_calendar_instance --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since 2026-08-18T22:36:33+08:00 --until 2026-08-18T22:40:05+08:00 --step 15s
```

实际输出：

```text
Rows read by sequential scans of the selected PostgreSQL table.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_rows_seq_read                                                                                                
unit    rows                                                                                                                    
start   2026-08-18T22:36:33.000+08:00                                                                                           
end     2026-08-18T22:40:05.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                    Unit  Points  Minimum  Maximum   Latest  Latest time                  
------------------------  ----  ------  -------  --------  ------  -----------------------------
postgresql_rows_seq_read  rows  15      0        20000000  0       2026-08-18T22:40:03.000+08:00

SAMPLES
Timestamp                      Value     Valid
-----------------------------  --------  -----
2026-08-18T22:36:33.000+08:00  0         true 
2026-08-18T22:36:48.000+08:00  0         true 
2026-08-18T22:37:03.000+08:00  0         true 
2026-08-18T22:37:18.000+08:00  0         true 
2026-08-18T22:37:33.000+08:00  0         true 
2026-08-18T22:37:48.000+08:00  5000096   true 
2026-08-18T22:38:03.000+08:00  5000096   true 
2026-08-18T22:38:18.000+08:00  5000096   true 
2026-08-18T22:38:33.000+08:00  5000096   true 
2026-08-18T22:38:48.000+08:00  5000096   true 
2026-08-18T22:39:03.000+08:00  0         true 
2026-08-18T22:39:18.000+08:00  20000000  true 
2026-08-18T22:39:33.000+08:00  20000000  true 
2026-08-18T22:39:48.000+08:00  0         true 
2026-08-18T22:40:03.000+08:00  0         true
```

观察：该结果给出本场景时间窗内的真实默认表格输出；它是运行症状，需与 Trace/日志及历史代码证据联合解释。

#### Regression Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:36:33+08:00 --until 2026-08-18T22:40:05+08:00 --correlation-id replay-2081-498a834f-76fd-471f-b826-c449034baeec-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:36:33.000+08:00                                                                                           
end      2026-08-18T22:40:05.000+08:00                                                                                           
count    3                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2081-498a834f-76fd-471f-b...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:39:07.732+08:00  6c00f3953c9adba9cd633f2968618415  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  983          {}           1                 
2026-08-18T22:39:06.259+08:00  6641c917858d703ef29caabe53e74702  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  1320         {}           1                 
2026-08-18T22:39:01.006+08:00  20e56bdc41a39dcf10149b9bb570a2e3  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  5106         {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### Regression 完整 Trace

```powershell
python telemetry_api_client.py trace 20e56bdc41a39dcf10149b9bb570a2e3 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  18   

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:39:01.006+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  5106.49      TFfzcnGAHh4=  -             
2026-08-18T22:39:01.105+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.694292     9ujG3P7VL1A=  TFfzcnGAHh4=  
2026-08-18T22:39:01.107+08:00  fineract-replay-unified  SELECT fineract_tenants                                          8.56902      XHXEuoKgtIc=  TFfzcnGAHh4=  
2026-08-18T22:39:01.117+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      4.41599      b/luqBgJods=  TFfzcnGAHh4=  
2026-08-18T22:39:01.119+08:00  fineract-replay-unified  SELECT fineract_default                                          1.72561      joZsrr8pw1E=  b/luqBgJods=  
2026-08-18T22:39:01.120+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.294382     8gyNNzz1qgg=  b/luqBgJods=  
2026-08-18T22:39:01.165+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             196.257      h/yknCIIPdc=  TFfzcnGAHh4=  
2026-08-18T22:39:01.182+08:00  fineract-replay-unified  SELECT fineract_default                                          69.5398      bpFBnguUYC0=  h/yknCIIPdc=  
2026-08-18T22:39:01.303+08:00  fineract-replay-unified  SELECT fineract_default                                          22.5878      ztK6pBIOaJw=  h/yknCIIPdc=  
2026-08-18T22:39:01.392+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              41.7303      4KOQdusfoa8=  TFfzcnGAHh4=  
2026-08-18T22:39:01.407+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      11.9606      MgWK4wuXPAM=  4KOQdusfoa8=  
2026-08-18T22:39:02.488+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      16.6595      ao04iPHHUDE=  TFfzcnGAHh4=  
2026-08-18T22:39:02.502+08:00  fineract-replay-unified  SELECT fineract_default                                          0.753806     lntCwn84SHM=  ao04iPHHUDE=  
2026-08-18T22:39:02.503+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.637406     5mmYBOLqyEg=  ao04iPHHUDE=  
2026-08-18T22:39:03.006+08:00  fineract-replay-unified  SELECT fineract_default                                          985.629      xcfuBaq2gF4=  TFfzcnGAHh4=  
2026-08-18T22:39:04.612+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.280015     nhv2FZKgb80=  klaMtlkg3JQ=  
2026-08-18T22:39:04.612+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.986222     klaMtlkg3JQ=  TFfzcnGAHh4=  
2026-08-18T22:39:04.812+08:00  fineract-replay-unified  SELECT fineract_default.m_calendar_history                       10.4972      phv4ZWjjNXQ=  TFfzcnGAHh4=
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Fixed Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since 2026-08-18T22:36:33+08:00 --until 2026-08-18T22:40:05+08:00 --correlation-id replay-2081-498a834f-76fd-471f-b826-c449034baeec-fixed --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:36:33.000+08:00                                                                                           
end      2026-08-18T22:40:05.000+08:00                                                                                           
count    3                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2081-498a834f-76fd-471f-b...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T22:39:38.620+08:00  df9dd0a2dc47de213e6ca4ea3cd9e3e1  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  343          {}           1                 
2026-08-18T22:39:38.357+08:00  744497bc641454d56d9c7ada3f191a71  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  139          {}           1                 
2026-08-18T22:39:37.970+08:00  2a7069d9d93937278dd11607a6e00c33  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  279          {}           1
```

观察：correlation ID 将本次回放与其他场景严格分离；结果中的 Trace ID 是本轮新数据。

#### Fixed 完整 Trace

```powershell
python telemetry_api_client.py trace df9dd0a2dc47de213e6ca4ea3cd9e3e1 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  14   

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T22:39:38.620+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  343.559      jsYmSTS/jw0=  -             
2026-08-18T22:39:38.629+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.606248     3UzkomnPjxQ=  jsYmSTS/jw0=  
2026-08-18T22:39:38.631+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      16.4158      kWbOUa3UrVI=  jsYmSTS/jw0=  
2026-08-18T22:39:38.632+08:00  fineract-replay-unified  SELECT fineract_default                                          0.187231     KYNynqx/VPs=  kWbOUa3UrVI=  
2026-08-18T22:39:38.633+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          13.1932      R79oQQarLJ8=  kWbOUa3UrVI=  
2026-08-18T22:39:38.649+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             87.8298      W7wptEhrDWE=  jsYmSTS/jw0=  
2026-08-18T22:39:38.650+08:00  fineract-replay-unified  SELECT fineract_default                                          78.0827      gClht+8p9bM=  W7wptEhrDWE=  
2026-08-18T22:39:38.730+08:00  fineract-replay-unified  SELECT fineract_default                                          5.53055      BscIbAdIRUE=  W7wptEhrDWE=  
2026-08-18T22:39:38.757+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      2.89722      a1CzZt/lq1Y=  jsYmSTS/jw0=  
2026-08-18T22:39:38.759+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.237226     lbDzZFUEcoc=  a1CzZt/lq1Y=  
2026-08-18T22:39:38.762+08:00  fineract-replay-unified  SELECT fineract_default                                          46.7924      vbYob5l2v7c=  jsYmSTS/jw0=  
2026-08-18T22:39:38.812+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.53335      OsxoK2vT6IU=  jsYmSTS/jw0=  
2026-08-18T22:39:38.813+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.137558     /QHkv1QMAgY=  OsxoK2vT6IU=  
2026-08-18T22:39:38.943+08:00  fineract-replay-unified  SELECT fineract_default.m_calendar_history                       3.32076      mudSbIxaj/0=  jsYmSTS/jw0=
```

观察：完整 Trace 展示默认前 20 个 span，可判断请求耗时是否由数据库、应用计算或其他子调用主导。

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since 2026-08-18T22:36:33+08:00 --until 2026-08-18T22:40:05+08:00 --correlation-id replay-2081-498a834f-76fd-471f-b826-c449034baeec --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T22:36:33.000+08:00                                                                                           
end      2026-08-18T22:40:05.000+08:00                                                                                           
count    6                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2081-498a834f-76fd-471f-b826-c449034baeec","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T22:39:01.487+08:00  INFO   -         2026-08-18 14:39:01.487 - INFO 1 [replay-2081-498a834f-76fd-471f-b826-c449034baeec-regression] [ default] --- [nio-84...
2026-08-18T22:39:06.286+08:00  INFO   -         2026-08-18 14:39:06.285 - INFO 1 [replay-2081-498a834f-76fd-471f-b826-c449034baeec-regression] [ default] --- [io-844...
2026-08-18T22:39:07.747+08:00  INFO   -         2026-08-18 14:39:07.741 - INFO 1 [replay-2081-498a834f-76fd-471f-b826-c449034baeec-regression] [ default] --- [io-844...
2026-08-18T22:39:38.038+08:00  INFO   -         2026-08-18 14:39:38.037 - INFO 1 [replay-2081-498a834f-76fd-471f-b826-c449034baeec-fixed] [ default] --- [io-8443-exe...
2026-08-18T22:39:38.382+08:00  INFO   -         2026-08-18 14:39:38.381 - INFO 1 [replay-2081-498a834f-76fd-471f-b826-c449034baeec-fixed] [ default] --- [io-8443-exe...
2026-08-18T22:39:38.739+08:00  INFO   -         2026-08-18 14:39:38.739 - INFO 1 [replay-2081-498a834f-76fd-471f-b826-c449034baeec-fixed] [ default] --- [io-8443-exe...
```

观察：日志按同一 correlation ID 查询；空结果也保留为真实的可观测性结论。

#### 表定义与索引状态

```powershell
python telemetry_api_client.py table-detail --schema public m_calendar_instance --api-url http://1.14.96.57:8787
```

实际输出：

```text
Read-only PostgreSQL table definition, indexes, constraints, and statistics.

TABLE
Schema  Name                 Type      
------  -------------------  ----------
public  m_calendar_instance  BASE TABLE

STATISTICS
Statistic             Value    
--------------------  ---------
Estimated Rows        5000040  
Live Rows             0        
Dead Rows             0        
Sequential Scans      0        
Sequential Rows Read  0        
Index Scans           4        
Index Rows Fetched    4        
Table Size Bytes      301178880
Indexes Size Bytes    302071808
Total Size Bytes      603357184
Table Size Mib        287.227  
Indexes Size Mib      288.078  
Total Size Mib        575.406  
Last Analyze          -        
Last Autoanalyze      -        
Last Vacuum           -        
Last Autovacuum       -        

COLUMNS
Ordinal  Name              Data Type  Nullable  Default
-------  ----------------  ---------  --------  -------
1        id                bigint     false     -      
2        calendar_id       bigint     false     -      
3        entity_id         bigint     false     -      
4        entity_type_enum  smallint   false     -      

INDEXES
Name                                           Unique  Primary  Method  Valid  Ready  Columns (ordered)                 Predicate
---------------------------------------------  ------  -------  ------  -----  -----  --------------------------------  ---------
m_calendar_instance_pkey                       true    true     btree   true   true   ["id"]                            -        
FK_m_calendar_m_calendar_instance              false   false    btree   true   true   ["calendar_id"]                   -        
idx_m_calendar_instance_entity_id_entity_type  false   false    btree   true   true   ["entity_id","entity_type_enum"]  -        

CONSTRAINTS
Name                                           Type         Definition                                                                               
---------------------------------------------  -----------  -----------------------------------------------------------------------------------------
FK_m_calendar_m_calendar_instance              FOREIGN KEY  FOREIGN KEY (calendar_id) REFERENCES m_calendar(id) ON UPDATE RESTRICT ON DELETE RESTRICT
m_calendar_instance_calendar_id_not_null       NOT NULL     NOT NULL calendar_id                                                                     
m_calendar_instance_entity_id_not_null         NOT NULL     NOT NULL entity_id                                                                       
m_calendar_instance_entity_type_enum_not_null  NOT NULL     NOT NULL entity_type_enum                                                                
m_calendar_instance_id_not_null                NOT NULL     NOT NULL id                                                                              
m_calendar_instance_pkey                       PRIMARY KEY  PRIMARY KEY (id)
```

观察：索引列顺序直接显示为 `entity_id, entity_type_enum`；这证明修复后的复合索引状态，而不是物理行重排。

#### EXPLAIN 与 API 对照

```text
Sort  (cost=69033.42..69033.43 rows=1 width=74) (actual time=1651.479..1668.578 rows=1.00 loops=1)
  Sort Key: c.start_date
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=573 read=36197 dirtied=6765 written=10732
  ->  Nested Loop  (cost=1000.28..69033.41 rows=1 width=74) (actual time=1651.469..1668.571 rows=1.00 loops=1)
        Buffers: shared hit=573 read=36197 dirtied=6765 written=10732
        ->  Nested Loop  (cost=1000.14..69024.74 rows=1 width=82) (actual time=1651.463..1668.564 rows=1.00 loops=1)
              Buffers: shared hit=571 read=36197 dirtied=6765 written=10732
              ->  Nested Loop  (cost=1000.00..69016.07 rows=1 width=90) (actual time=1650.274..1667.374 rows=1.00 loops=1)
                    Join Filter: (c.id = ci.calendar_id)
                    Buffers: shared hit=571 read=36195 dirtied=6765 written=10732
                    ->  Seq Scan on m_calendar c  (cost=0.00..1.01 rows=1 width=72) (actual time=0.007..0.008 rows=1.00 loops=1)
                          Buffers: shared hit=1
                    ->  Gather  (cost=1000.00..69015.04 rows=1 width=26) (actual time=1650.263..1667.360 rows=1.00 loops=1)
                          Workers Planned: 2
                          Workers Launched: 2
                          Buffers: shared hit=570 read=36195 dirtied=6765 written=10732
                          ->  Parallel Seq Scan on m_calendar_instance ci  (cost=0.00..68014.94 rows=1 width=26) (actual time=1355.046..1355.046 rows=0.33 loops=3)
                                Filter: ((entity_id = '9005000000'::bigint) AND (entity_type_enum = 1))
                                Rows Removed by Filter: 1666666
                                Buffers: shared hit=570 read=36195 dirtied=6765 written=10732
              ->  Index Only Scan using m_appuser_pkey on m_appuser creating_user  (cost=0.14..8.15 rows=1 width=8) (actual time=1.185..1.185 rows=1.00 loops=1)
                    Index Cond: (id = c.created_by)
                    Heap Fetches: 1
                    Index Searches: 1
                    Buffers: shared read=2
        ->  Index Only Scan using m_appuser_pkey on m_appuser updating_user  (cost=0.14..8.15 rows=1 width=8) (actual time=0.004..0.004 rows=1.00 loops=1)
              Index Cond: (id = c.last_modified_by)
              Heap Fetches: 1
              Index Searches: 1
              Buffers: shared hit=2
Planning:
  Buffers: shared hit=72 read=2
Planning Time: 2.334 ms
Execution Time: 1668.632 ms

Sort  (cost=26.83..26.83 rows=1 width=74) (actual time=0.644..0.645 rows=1.00 loops=1)
  Sort Key: c.start_date
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=11 read=1
  ->  Nested Loop  (cost=0.71..26.82 rows=1 width=74) (actual time=0.636..0.639 rows=1.00 loops=1)
        Buffers: shared hit=11 read=1
        ->  Nested Loop  (cost=0.57..18.15 rows=1 width=82) (actual time=0.634..0.636 rows=1.00 loops=1)
              Buffers: shared hit=9 read=1
              ->  Nested Loop  (cost=0.43..9.47 rows=1 width=90) (actual time=0.628..0.629 rows=1.00 loops=1)
                    Join Filter: (c.id = ci.calendar_id)
                    Buffers: shared hit=7 read=1
                    ->  Seq Scan on m_calendar c  (cost=0.00..1.01 rows=1 width=72) (actual time=0.007..0.008 rows=1.00 loops=1)
                          Buffers: shared hit=1
                    ->  Index Scan using idx_m_calendar_instance_entity_id_entity_type on m_calendar_instance ci  (cost=0.43..8.45 rows=1 width=26) (actual time=0.616..0.616 rows=1.00 loops=1)
                          Index Cond: ((entity_id = '9005000000'::bigint) AND (entity_type_enum = 1))
                          Index Searches: 1
                          Buffers: shared hit=6 read=1
              ->  Index Only Scan using m_appuser_pkey on m_appuser creating_user  (cost=0.14..8.15 rows=1 width=8) (actual time=0.005..0.005 rows=1.00 loops=1)
                    Index Cond: (id = c.created_by)
                    Heap Fetches: 1
                    Index Searches: 1
                    Buffers: shared hit=2
        ->  Index Only Scan using m_appuser_pkey on m_appuser updating_user  (cost=0.14..8.15 rows=1 width=8) (actual time=0.001..0.001 rows=1.00 loops=1)
              Index Cond: (id = c.last_modified_by)
              Heap Fetches: 1
              Index Searches: 1
              Buffers: shared hit=2
Planning:
  Buffers: shared hit=48 read=3
Planning Time: 3.447 ms
Execution Time: 0.943 ms
```

```json
{
  "regression_table_stats": {
    "seq_scan": 16,
    "idx_scan": 0,
    "seq_tup_read": 20000000,
    "idx_tup_fetch": 0
  },
  "fixed_table_stats": {
    "seq_scan": 0,
    "idx_scan": 1,
    "seq_tup_read": 0,
    "idx_tup_fetch": 1
  },
  "requests": [
    {
      "phase": "regression",
      "request": 1,
      "http_status": 200,
      "duration_ms": 5729.817,
      "response_bytes": 2305,
      "correlation_id": "replay-2081-498a834f-76fd-471f-b826-c449034baeec-regression"
    },
    {
      "phase": "regression",
      "request": 2,
      "http_status": 200,
      "duration_ms": 1466.179,
      "response_bytes": 2305,
      "correlation_id": "replay-2081-498a834f-76fd-471f-b826-c449034baeec-regression"
    },
    {
      "phase": "regression",
      "request": 3,
      "http_status": 200,
      "duration_ms": 1138.139,
      "response_bytes": 2305,
      "correlation_id": "replay-2081-498a834f-76fd-471f-b826-c449034baeec-regression"
    },
    {
      "phase": "fixed",
      "request": 1,
      "http_status": 200,
      "duration_ms": 383.018,
      "response_bytes": 2305,
      "correlation_id": "replay-2081-498a834f-76fd-471f-b826-c449034baeec-fixed"
    },
    {
      "phase": "fixed",
      "request": 2,
      "http_status": 200,
      "duration_ms": 242.28,
      "response_bytes": 2305,
      "correlation_id": "replay-2081-498a834f-76fd-471f-b826-c449034baeec-fixed"
    },
    {
      "phase": "fixed",
      "request": 3,
      "http_status": 200,
      "duration_ms": 469.091,
      "response_bytes": 2305,
      "correlation_id": "replay-2081-498a834f-76fd-471f-b826-c449034baeec-fixed"
    }
  ]
}
```

### 回放中实际观察到的现象

5,000,000 行 fixture 下，回归为 Parallel Seq Scan，计划 1,668.632 ms、seq_tup_read=20,000,000；修复后使用 idx_m_calendar_instance_entity_id_entity_type，计划 0.943 ms。回归 API 为 5,729.817/1,466.179/1,138.139 ms，修复为 383.018/242.280/469.091 ms。

### 诊断链

场景主指标异常 → `replay-2081-498a834f-76fd-471f-b826-c449034baeec` 时间窗 → correlation Trace/日志 → 受影响的 Fineract 子系统 → 历史 PR 的代码修复。

### 解释边界

指标证明运行时症状，Trace/日志限定受影响调用路径；历史根本原因由上游 issue、PR 与代码 diff 建立。任何单一资源峰值都不能独立证明特定源码缺陷。

## 4. 跨场景可观测性比较

| Replay | 主异常信号 | 最强二级证据 | 典型诊断路径 |
|---|---|---|---|
| 2390 | 持续 CPU / 未完成请求 | 运行中 JVM thread dump | CPU→目标 route 无完成 Trace→EMI/repayment stack |
| 2665 | HTTP 500 | NPE + Java source frames | 500→Trace→InterestMethod.fromInt |
| 2668/1724/2234 | heap/working set | 长请求 Trace、fixture size | 内存→请求→对象物化/事件处理 |
| 2111/1495 | SQL 放大 | SQL spans / pg_stat_statements | 延迟→DB spans→重复查询/写入 |
| 1909 | deadlock / rollback | 409 conflict 与 deadlock delta | 失败批次→DB wait/conflict→锁顺序 |
| 2348/2081 | Seq Scan | EXPLAIN + table/index metadata | 慢 API→扫描行→索引/计划差异 |
| 2181/2455 | metadata/plan 开销 | 长 Trace / statement shape | HTTP latency→JDBC/plan work→历史修复 |

## 5. Java 源码帧覆盖情况

| Replay | Exception/Error Trace | `source` Available | First Useful Fineract Frame | Notes |
|---|---|---|---|---|
| FINERACT-2390 | 未完成 root span | 否 | 运行中 JVM 栈：`RepaymentPeriod.getCalculatedDueInterest` | 非 Tempo source；3600 秒后有界恢复 |
| FINERACT-2665 | 是 | 是 | `at org.apache.fineract...fromInt(InterestMethod.java:45)` | fresh Tempo exception event |
| FINERACT-2668 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-2111 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-1678 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-1724 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-1981 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-2234 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-1926 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-1495 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-1909 | 是 | 是 | `at org.apache.fineract...saveTransactionToGenerateTransactionId(SavingsAccountDomainServiceJpa.java:256)` | fresh Tempo exception event |
| FINERACT-2559 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-2348 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-2181 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-2455 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |
| FINERACT-2081 | 无可用 Java exception event | 否 | - | 性能/数据库场景，不制造异常帧 |

## 6. Telemetry 缺口

- Tempo 只在 span 完成并导出后可供 `source` 查询；FINERACT-2390 的服务端请求超过一小时，因此只能保留精确空查询与运行中 thread dump。
- correlation ID 对 Trace/日志是精确关联；Prometheus 指标仍是共享时间窗数据，必须结合窗口解释。
- 成功的性能回放通常没有 exception event，因此 `source` 无输出是正常现象。

## 7. 环境健康

回放前后部署镜像均为 `apache/fineract:replay-unified-v4-sixteen`。FINERACT-2390 达到有界上限后重启 Fineract 服务清除残留计算线程；其 Docker `RestartCount=0`、`OOMKilled=false`，因为这是显式重启而不是 runtime 自动重启。最终实际检查结果如下：

| 服务 | 最终状态 | Restart/OOM | 就绪证据 |
|---|---|---|---|
| Fineract | Up | `restart=0`, `oom=false` | readiness `{"status":"UP"}` |
| PostgreSQL 18.3 | Up (healthy) | `restart=0`, `oom=false` | `pg_isready`: accepting connections |
| Prometheus | Up | `restart=0`, `oom=false` | HTTP 200；Fineract/PostgreSQL/cAdvisor/Prometheus targets 均为 `up=1` |
| Tempo | Up | `restart=3`, `oom=false` | HTTP 200；最后启动时间为 2026-08-18 22:02:03 +08:00 |
| Loki | Up | `restart=0`, `oom=false` | HTTP 200 |
| Grafana | Up | `restart=0`, `oom=false` | HTTP 200，database `ok` |
| PostgreSQL exporter | Up | `restart=0`, `oom=false` | Prometheus target `postgresql-replay-unified=1` |
| cAdvisor | Up (healthy) | `restart=0`, `oom=false` | Prometheus target `cadvisor=1` |
| telemetry API | Running | - | `http://1.14.96.57:8787/healthz` HTTP 200 |

最终 VPS 资源为：1.7 GiB RAM 中约 301 MiB available，4.0 GiB swap 中使用 1.8 GiB；根文件系统 50 GiB，使用 27 GiB（57%）。Tempo 的累计 restart count 为 3，但 `OOMKilled=false` 且最终 readiness、Trace 查询均正常；仅凭该计数不能归因于某个回放。

## 8. 限制与解释边界

- VPS 只有 1 vCPU / 2 GiB RAM，绝对耗时不可直接外推到生产容量。
- 3600 秒 process bound 包含 Gradle/fixture 启动时间，因此 FINERACT-2390 单个 HTTP 请求实际等待时间略少于整整 3600 秒；不过已明确不再受旧 180 秒 read timeout 截断。
- 本报告只使用新 session 的时间、ID 与 telemetry；历史根因文本沿用已验证的上游 issue/PR 研究结论。

## 9. 复制粘贴命令模板

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "<start>" --until "<end>" --step 15s
python telemetry_api_client.py traces --scope fineract-replay-unified --service fineract-replay-unified --api-url http://1.14.96.57:8787 --since "<start>" --until "<end>" --correlation-id <correlation-id> --limit 100
python telemetry_api_client.py logs --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "<start>" --until "<end>" --correlation-id <correlation-id> --direction forward
python telemetry_api_client.py trace <trace-id> --api-url http://1.14.96.57:8787
python telemetry_api_client.py source --symbol-prefix org.apache.fineract <trace-id> --api-url http://1.14.96.57:8787
```

## 10. 结论

本轮 16 场景使用全新的 correlation ID 完成。3600 秒双层限制已实际生效：FINERACT-2390 不再在 180 秒被客户端截断，但仍未在一小时内自然完成或导出目标 root span；其 CPU、heap 与运行中 JVM 栈证据被完整保留并在恢复后继续其余 15 个场景。FINERACT-2665 则提供了最完整的 500→Trace→Java source 诊断链；数据库和内存类回放提供互补的指标、SQL/计划和 Trace 证据。

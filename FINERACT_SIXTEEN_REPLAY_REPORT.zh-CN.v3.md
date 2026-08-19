# Apache Fineract 十六类历史回归回放与遥测分析报告（V3）

## 1. 执行摘要

| 回放 | 问题类型 | 本轮结果 | 最强观测证据 | 上游修复 |
|---|---|---|---|---|
| FINERACT-2390 | CPU / 长请求 / 循环保护 | 成功复现 | LoopGuard 在 2400 次后抛异常；目标 POST 30.225 s；CPU 峰值 55.05% | PR #5108 / b32837e9b |
| FINERACT-2665 | HTTP 500 / 空指针 | 成功复现 | 贷款修改返回 HTTP 500；NPE 位于 InterestMethod.fromInt:45 | PR #6059 / 9ceb65fda |
| FINERACT-2668 | JVM Heap / 工作集增长 | 成功复现 | 300 客户、30 活跃贷款、4 路模板下载；下载阶段约 31.5 s，Heap/工作集明显增长 | PR #6071 / ca99db60b |
| FINERACT-2111 | N+1 SQL / HTTP 延迟 | 成功复现 | 60 次还款后读取贷款；66 条相关 Trace，目标 GET 981 ms | PR #3997 / bd19f28cb |
| FINERACT-1678 | 逐贷款逾期重算 | 成功复现 | 100 次逾期计算；服务端 76 ms，端到端 401.635 ms | PR #2542 / 950f6489f |
| FINERACT-1724 | JMS Session 生命周期泄漏 | 成功复现 | 200×4×1024 消息负载；请求 9.05 s，Heap 从 365,819,424 增至 382,175,416 B | PR #3081 / f0d2e9326 |
| FINERACT-1981 | 重复摊销计算 / 长请求 | 成功复现 | 独立 selector 下贷款请求最长 16.728 s，暴露重复摊销计算 | PR #4103 / f94e293d1 |
| FINERACT-2234 | 贷款交易全量加载 | 成功复现 | 100 次交易读取；HTTP 23.711 s，Heap 从 389,026,960 增至 415,497,408 B | PR #4770 / cb6a15c3d |
| FINERACT-1926 | 报表 SQL / 顺序扫描 | 成功复现 | 50,000 行夹具；报表 HTTP 2.266 s，Trace 2.209 s | PR #3848 / 60b4a618a |
| FINERACT-1495 | 储蓄计息批处理 / SQL 放大 | 成功复现 | 20 个账户；批任务 1.379 s；关键外键检查 1,520 次 | PR #2027 / 1a9ab1960 |
| FINERACT-1909 | 数据库死锁 / 409 冲突 | 成功复现 | 10 组对向批次产生 14 次死锁；7 组失败；单批 12.7–24.8 s | PR #3589 / ee79c58e1 |
| FINERACT-2559 | 冗余 Repository 查询 | 成功复现 | 200 次调用；代表 Trace 2.377 s，呈现被丢弃查询的固定开销 | PR #5724 / ee8d0667e |
| FINERACT-2348 | 缺失索引 / 顺序扫描 | 成功复现 | 25 万行：Seq Scan 36.913 ms → Index Scan 0.430 ms；API 1118.386 → 141.736 ms | PR #5085 / 334da61ed |
| FINERACT-2181 | JDBC 驱动性能回归 | 成功复现 | 100 个关系夹具；JDBC 交叉引用 Trace 17.626 s | PR #4502 / 479248433 |
| FINERACT-2455 | SQL 计划形状膨胀 | 成功复现 | IN 参数计划形状与 ANY(array) 对照；本轮 fixed 250 批次出现 57.797 s 异常离群值 | PR #5977 / 8edd05ca8 |
| FINERACT-2081 | 缺失复合索引 / 全表扫描 | 成功复现 | 500 万行：20,000,004 次顺序读取 → 1 次索引扫描；API 9.313 s → 0.588 s（首请求） | PR #4390 / 710ba39d9 |

指标用于说明运行时症状；根因结论来自对应历史 PR/修复代码。二者通过 correlation ID、Tempo Trace、Loki 日志和数据库证据连接，但不把单一资源峰值当作源码根因的独立证明。

## 2. V3 Selector 架构

- 统一镜像：`apache/fineract:replay-unified-v5-selector`
- 镜像 ID：`sha256:3a0bc3bb9958964ce1a9871fc20bf3d4ec5b9e909a02d80ab6d9eb822e49f76b`
- 镜像大小：`372,063,255` bytes

| Selector | FINERACT-2390 | FINERACT-1981 |
|---|---|---|
| `2390` | 回归启用 | memoization/修复保留 |
| `1981` | EMI 修复保留 | 回归启用 |
| `none` | 修复保留 | memoization 保留 |

Selector 在 JVM 启动时读取；切换只重建 Fineract 容器。该隔离避免旧统一二进制同时启用 2390 无限迭代路径和 1981 重复计算，使每次 2390 循环都异常昂贵的交叉放大。2390 完成后恢复 `none`，1981 前切为 `1981`，完成后再次恢复 `none`。

## 3. 遥测部署与版本

| 项目 | V3 值 |
|---|---|
| API | `http://1.14.96.57:8787`（VPS `0.0.0.0:8787`） |
| Scope / Service | `fineract-replay-unified` |
| App / DB Job | `fineract-replay-unified-server` / `postgresql-replay-unified` |
| Prometheus / Loki / Tempo | `127.0.0.1:9090` / `127.0.0.1:3100` / `127.0.0.1:3200` |
| telemetry server SHA-256 | `2490ef8abd68eeb1aa3e053ba4db1bf210307fbb51203ed37e6b575340a78761`（本地与 VPS 一致） |
| telemetry client SHA-256 | `43274cc05df804ff36d474f8c6d90ac9019fb9c1d0c89bf027afe0cb3b7b22b4`（本地与 VPS 一致） |
| 长驻 screen | `serve`（Telemetry API） |
| 认证 | 当前无认证；公网暴露只读诊断信息仍有枚举/信息泄露风险，应由防火墙、反向代理认证或 VPN 限制访问 |

API 只提供预定义、只读遥测/元数据查询，不提供任意 SQL，报告不记录数据库密码。回放前 CPU、memory、JVM、database、traces、logs 与 Prometheus targets 均完成真实查询，targets 为 `up=1`。

## 4. V3 回放标识总表

| 回放 | 开始（UTC+8） | 结束（UTC+8） | Correlation ID | Selector | 代表 Trace |
|---|---|---|---|---|---|
| FINERACT-2390 | 2026-08-19T12:19:14.922+08:00 | 2026-08-19T12:25:19.562+08:00 | `replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519` | `2390` | `57c21cbd1f5ae229b2b058b19fdd72a6` |
| FINERACT-2665 | 2026-08-19T13:33:55.008+08:00 | 2026-08-19T13:37:17.297+08:00 | `replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12` | `none` | `442ae0c24ee1b954f5ab339c36957f39` |
| FINERACT-2668 | 2026-08-19T13:52:57.696+08:00 | 2026-08-19T14:09:48.924+08:00 | `replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af` | `none` | `b74285a5447c05ca4e12c343b209cd4f` |
| FINERACT-2111 | 2026-08-19T12:43:23.306+08:00 | 2026-08-19T12:44:15.117+08:00 | `replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613` | `none` | `d89b20147dc8f6373082ed36618b6465` |
| FINERACT-1678 | 2026-08-19T12:44:39.789+08:00 | 2026-08-19T12:44:40.382+08:00 | `replay-v3-1678-5e26f234-847d-455f-a5d0-23c9b0c01dde` | `none` | `550e21955d970be9e35b07196331d825` |
| FINERACT-1724 | 2026-08-19T12:45:02.346+08:00 | 2026-08-19T12:45:11.498+08:00 | `replay-v3-1724-8e804601-60eb-46a1-bc1b-f0fe2e5c8d8b` | `none` | `772c5e107a0979d2512cd6296d139a66` |
| FINERACT-1981 | 2026-08-19T12:49:39.578+08:00 | 2026-08-19T12:51:22.317+08:00 | `replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78` | `1981` | `8eee80206628910e76ef8250088301a7` |
| FINERACT-2234 | 2026-08-19T12:56:11.380+08:00 | 2026-08-19T12:56:35.906+08:00 | `replay-v3-2234-2bd73733-0c23-40a7-bf6e-45b67fb67930` | `none` | `7d5124ceaa943333bce22852309910c8` |
| FINERACT-1926 | 2026-08-19T12:56:59.552+08:00 | 2026-08-19T12:57:12.240+08:00 | `replay-v3-1926-047aec5e-5d9d-4718-a737-e0683fbca17b` | `none` | `dd7abac17df228b1cbb64bf4042ca1bc` |
| FINERACT-1495 | 2026-08-19T12:57:34.076+08:00 | 2026-08-19T12:59:42.815+08:00 | `replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a` | `none` | `8a72213c32ff143b6305d9737ee9a661` |
| FINERACT-1909 | 2026-08-19T13:00:09.215+08:00 | 2026-08-19T13:00:41.631+08:00 | `replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36` | `none` | `8a087c9a2788eee6fbc414195c626f2e` |
| FINERACT-2559 | 2026-08-19T13:01:05.522+08:00 | 2026-08-19T13:01:08.023+08:00 | `replay-v3-2559-58f4b02f-8c63-4f19-a7fb-ea498e3d0c66` | `none` | `fd996b95d2dd1e7d499d951009187a92` |
| FINERACT-2348 | 2026-08-19T13:01:29.481+08:00 | 2026-08-19T13:01:42.304+08:00 | `replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe` | `none` | `7f855f033f17a6a53e5a187656ab6d24` |
| FINERACT-2181 | 2026-08-19T13:02:04.249+08:00 | 2026-08-19T13:02:22.037+08:00 | `replay-v3-2181-88f84b0a-5172-4c90-b1b9-3502ea0d6832` | `none` | `86c4fa84c8c3cb0cd6e05e26720657a5` |
| FINERACT-2455 | 2026-08-19T13:02:43.583+08:00 | 2026-08-19T13:04:12.033+08:00 | `replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2` | `none` | `8d21dc7c2f27e27aecdeb68781c4e67c` |
| FINERACT-2081 | 2026-08-19T13:04:38.028+08:00 | 2026-08-19T13:07:13.567+08:00 | `replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745` | `none` | `7ce129ea96d0b24428ed701a021966c4` |

## 5. 分场景证据

## 5.1 FINERACT-2390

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：LoopGuard 在 2400 次后抛异常；目标 POST 30.225 s；CPU 峰值 55.05%。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。
本场景以 selector=`2390` 重建 JVM，保留 1981 memoization；Cucumber C3960 的退款交易路径触发真实渐进式还款分配循环。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T12:19:14.922+08:00` |
| 结束 | `2026-08-19T12:25:19.562+08:00` |
| Correlation ID | `replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519` |
| Selector | `2390` |
| Exit codes / timed out | `1` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519 --since 2026-08-19T12:19:14.922+08:00 --until 2026-08-19T12:25:19.562+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                              
--------------  ---------------------------------------------------
Scope           -                                                  
Service         -                                                  
Correlation ID  replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519
Logs            69                                                 
Traces          66                                                 

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      25      17.4422  54.0896  19.3821  2026-08-19T12:25:14.922+08:00
container_memory       MiB          25      313.902  1288.04  532.5    2026-08-19T12:25:14.922+08:00
jvm_heap               percent      17      33.3927  79.1759  49.066   2026-08-19T12:25:14.922+08:00
database_availability  boolean      25      1        1        1        2026-08-19T12:25:14.922+08:00
database_connections   connections  25      8        10       9        2026-08-19T12:25:14.922+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T12:25:18.674+08:00  INFO   -         2026-08-19 04:25:18.674 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [nio-8443-exec-...
2026-08-19T12:25:18.348+08:00  INFO   -         2026-08-19 04:25:18.348 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [nio-8443-exec-...
2026-08-19T12:25:18.111+08:00  INFO   -         2026-08-19 04:25:18.110 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-1...
2026-08-19T12:25:17.755+08:00  INFO   -         2026-08-19 04:25:17.755 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-1...
2026-08-19T12:25:17.636+08:00  INFO   -         2026-08-19 04:25:17.636 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-1...
2026-08-19T12:25:17.549+08:00  INFO   -         2026-08-19 04:25:17.549 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-2...
2026-08-19T12:25:17.416+08:00  INFO   -         2026-08-19 04:25:17.414 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [nio-8443-exec-...
2026-08-19T12:25:16.896+08:00  INFO   -         2026-08-19 04:25:16.896 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [nio-8443-exec-...
2026-08-19T12:25:16.791+08:00  INFO   -         2026-08-19 04:25:16.790 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [nio-8443-exec-...
2026-08-19T12:25:16.716+08:00  INFO   -         2026-08-19 04:25:16.716 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [nio-8443-exec-...
2026-08-19T12:25:16.163+08:00  INFO   -         2026-08-19 04:25:16.162 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-1...
2026-08-19T12:25:16.049+08:00  INFO   -         2026-08-19 04:25:16.042 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [nio-8443-exec-...
2026-08-19T12:25:15.773+08:00  INFO   -         2026-08-19 04:25:15.773 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-2...
2026-08-19T12:25:15.437+08:00  INFO   -         2026-08-19 04:25:15.437 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-1...
2026-08-19T12:25:11.700+08:00  WARN   -         2026-08-19 04:25:11.699 - WARN 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-2...
2026-08-19T12:25:11.230+08:00  WARN   -         2026-08-19 04:25:11.131 - WARN 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-2...
2026-08-19T12:24:42.913+08:00  INFO   -         2026-08-19 04:24:42.913 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-2...
2026-08-19T12:24:42.208+08:00  INFO   -         2026-08-19 04:24:42.208 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-1...
2026-08-19T12:24:41.751+08:00  INFO   -         2026-08-19 04:24:41.751 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [nio-8443-exec-...
2026-08-19T12:24:41.154+08:00  INFO   -         2026-08-19 04:24:41.151 - INFO 1 [replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519] [ default] --- [io-8443-exec-1...

Showing 20 of 69 logs.

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                              Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ----------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T12:25:18.660+08:00  06bbe7badc5f1efa706202f0178731c0  fineract-replay-unified  PUT /fineract-provider/api/v1/jobs/{jobId}                  99           -            1                 
2026-08-19T12:25:18.343+08:00  f3e86788ed6f2abb5cb4e3f014d33721  fineract-replay-unified  GET /fineract-provider/api/v1/jobs                          116          -            1                 
2026-08-19T12:25:18.100+08:00  31a70affbcf14c6822c5edf7a55a086a  fineract-replay-unified  POST /fineract-provider/api/v1/scheduler                    94           -            1                 
2026-08-19T12:25:17.742+08:00  6fd69d9aeaa2f43ec56c840d5d52bc7e  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}    18           -            1                 
2026-08-19T12:25:17.619+08:00  2f63c6b9325133044e2a07588693a771  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}     84           -            1                 
2026-08-19T12:25:17.527+08:00  395172b90b522d9372f4bf015d4f9229  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}    39           -            1                 
2026-08-19T12:25:17.385+08:00  f93d99a41f8581e6b1a90c640a24e62d  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}    54           -            1                 
2026-08-19T12:25:16.875+08:00  5d224b0b61b943100f71e96e6bca4cb6  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}     425          -            1                 
2026-08-19T12:25:16.775+08:00  cc4cdee082f8ff14088e7967a9fc7887  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}    44           -            1                 
2026-08-19T12:25:16.706+08:00  6b56664b45a677df33ba5c556cb6b5b9  fineract-replay-unified  GET /fineract-provider/api/v1/businessdate/{type}           33           -            1                 
2026-08-19T12:25:16.138+08:00  33e88a7485c32c889813912788e19489  fineract-replay-unified  POST /fineract-provider/api/v1/businessdate                 543          -            1                 
2026-08-19T12:25:15.999+08:00  cafbe7ad6835e68711bb0be7cfe9b82c  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}    89           -            1                 
2026-08-19T12:25:15.737+08:00  728d246d6ec9fcca1988a0fe826fe65e  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}     185          -            1                 
2026-08-19T12:25:15.349+08:00  77944ff401d456b20f0d9919f442bc3b  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}    305          -            1                 
2026-08-19T12:24:42.899+08:00  57c21cbd1f5ae229b2b058b19fdd72a6  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  30225        -            1                 
2026-08-19T12:24:42.180+08:00  ca93b5ff230a3e28a344d65a5525de72  fineract-replay-unified  GET /fineract-provider/api/v1/businessdate/{type}           51           -            1                 
2026-08-19T12:24:41.713+08:00  0df8b64935f3460fb0aa304759523836  fineract-replay-unified  POST /fineract-provider/api/v1/businessdate                 428          -            1                 
2026-08-19T12:24:41.030+08:00  06294100cc9d42f3bb024a19bfa6594b  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}                586          -            1                 
2026-08-19T12:24:40.125+08:00  ab8ed5fc62ae2fd27e994c1976f9a5ea  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}                461          -            1                 
2026-08-19T12:24:38.971+08:00  4a8bc872da13a91d69c8e0f5a15eaee8  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}                470          -            1                 

Showing 20 of 66 traces.
```

#### 重点指标：cpu

```powershell
python telemetry_api_client.py cpu --since 2026-08-19T12:19:14.922+08:00 --until 2026-08-19T12:25:19.562+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-19T12:19:14.922+08:00                            
end     2026-08-19T12:25:19.562+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  25      17.4422  54.0896  19.3821  2026-08-19T12:25:14.922+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-19T12:19:14.922+08:00  51.0967  true 
2026-08-19T12:19:29.922+08:00  51.3749  true 
2026-08-19T12:19:44.922+08:00  51.803   true 
2026-08-19T12:19:59.922+08:00  52.6     true 
2026-08-19T12:20:14.922+08:00  54.0896  true 
2026-08-19T12:20:29.922+08:00  52.9504  true 
2026-08-19T12:20:44.922+08:00  49.9844  true 
2026-08-19T12:20:59.922+08:00  47.1178  true 
2026-08-19T12:21:14.922+08:00  42.8043  true 
2026-08-19T12:21:29.922+08:00  40.0287  true 
2026-08-19T12:21:44.922+08:00  36.7144  true 
2026-08-19T12:21:59.922+08:00  33.3157  true 
2026-08-19T12:22:14.922+08:00  31.9139  true 
2026-08-19T12:22:29.922+08:00  30.1792  true 
2026-08-19T12:22:44.922+08:00  28.0455  true 
2026-08-19T12:22:59.922+08:00  25.9999  true 
2026-08-19T12:23:14.922+08:00  23.4323  true 
2026-08-19T12:23:29.922+08:00  22.0613  true 
2026-08-19T12:23:44.922+08:00  20.8574  true 
2026-08-19T12:23:59.922+08:00  18.3272  true 

Showing 20 of 25 samples.
```

### 完整 Trace

#### 代表请求 `57c21cbd1f5ae229b2b058b19fdd72a6`

```powershell
python telemetry_api_client.py trace 57c21cbd1f5ae229b2b058b19fdd72a6 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  400  

SPANS
Start Time                     Service                  Name                                                                    Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ----------------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T12:24:42.899+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions              30225.8      9KWSu6TDbkk=  -             
2026-08-19T12:24:42.905+08:00  fineract-replay-unified  SELECT fineract_tenants                                                 0.646663     FiEskdgQRiA=  9KWSu6TDbkk=  
2026-08-19T12:24:42.905+08:00  fineract-replay-unified  SELECT fineract_tenants                                                 0.141675     RmeBwAyX3Fk=  9KWSu6TDbkk=  
2026-08-19T12:24:42.906+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             1.10808      HWDveLttlgg=  9KWSu6TDbkk=  
2026-08-19T12:24:42.907+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.206078     S0qfJoiRYaQ=  HWDveLttlgg=  
2026-08-19T12:24:42.907+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.115687     b0bFMgrtVWo=  HWDveLttlgg=  
2026-08-19T12:24:42.908+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                          1.52863      3azrPlf4otA=  9KWSu6TDbkk=  
2026-08-19T12:24:42.909+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                                 0.096591     PP8fI979ykQ=  3azrPlf4otA=  
2026-08-19T12:24:42.909+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                    2.58756      k5XLd+ePbBs=  9KWSu6TDbkk=  
2026-08-19T12:24:42.910+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.52193      L6h2/BEPXFc=  k5XLd+ePbBs=  
2026-08-19T12:24:42.911+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.228148     zm+XRksiOag=  k5XLd+ePbBs=  
2026-08-19T12:24:42.915+08:00  fineract-replay-unified  ProgressiveLoanModelRepository.findLoanIdsRequiringModelRecalculation   1.99951      l6ga2dxwXag=  9KWSu6TDbkk=  
2026-08-19T12:24:42.916+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.536277     8OyawZduyjM=  l6ga2dxwXag=  
2026-08-19T12:24:42.918+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             1.08841      nj3GQod16YQ=  9KWSu6TDbkk=  
2026-08-19T12:24:42.919+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.171141     2ThL+kgGBTo=  nj3GQod16YQ=  
2026-08-19T12:24:42.952+08:00  fineract-replay-unified  SELECT fineract_default.job                                             2.25402      CIc9s4Ewi7Q=  9KWSu6TDbkk=  
2026-08-19T12:24:42.958+08:00  fineract-replay-unified  CommandSourceRepository.findByActionNameAndEntityNameAndIdempotencyKey  9.53002      mwGc1IkjjGQ=  9KWSu6TDbkk=  
2026-08-19T12:24:42.959+08:00  fineract-replay-unified  SELECT fineract_default.m_portfolio_command_source                      5.55872      ZmjAipBG9X4=  mwGc1IkjjGQ=  
2026-08-19T12:24:42.968+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             2.72416      maZlIHMG/ro=  9KWSu6TDbkk=  
2026-08-19T12:24:42.970+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.913595     aNn9DC752Z0=  maZlIHMG/ro=  

Showing 20 of 400 spans.
```

### Java 源码帧

```powershell
python telemetry_api_client.py source 57c21cbd1f5ae229b2b058b19fdd72a6 --symbol-prefix org.apache.fineract --api-url http://1.14.96.57:8787
```

实际输出：

```text
Java source frames extracted from the trace exception and filtered by symbol prefix.
Symbol prefixes: org.apache.fineract

java.lang.IllegalStateException: Loop exceeded 2400 iterations. Possible infinite loop.
    at org.apache.fineract...runSafeDoWhileLoop(LoopGuard.java:41)
    at org.apache.fineract...processAllocationsHorizontally(AdvancedPaymentScheduleTransactionProcessor.java:2721)
    at org.apache.fineract...processPeriodsHorizontally(AdvancedPaymentScheduleTransactionProcessor.java:2692)
    at org.apache.fineract...processPeriods(AdvancedPaymentScheduleTransactionProcessor.java:2676)
    at org.apache.fineract...processPeriods(AdvancedPaymentScheduleTransactionProcessor.java:2668)
    at org.apache.fineract...processTransaction(AdvancedPaymentScheduleTransactionProcessor.java:2655)
    at org.apache.fineract...handleRepayment(AdvancedPaymentScheduleTransactionProcessor.java:1978)
    at org.apache.fineract...processLatestTransaction(AdvancedPaymentScheduleTransactionProcessor.java:576)
    at org.apache.fineract...processLatestTransactionProgressiveInterestRecalculation(LoanTransactionProcessingServiceImpl.java:219)
    at org.apache.fineract...processLatestTransaction(LoanTransactionProcessingServiceImpl.java:102)
    at org.apache.fineract...jointPointProceed(FlushModeAspect.java:84)
    at org.apache.fineract...lambda$manageFlushMode$0(FlushModeAspect.java:79)
    at org.apache.fineract...withFlushMode(FlushModeHandler.java:55)
    at org.apache.fineract...manageFlushMode(FlushModeAspect.java:79)
    at org.apache.fineract...makeRefund(LoanAccountDomainServiceJpa.java:849)
    at org.apache.fineract...makeRefund(LoanWritePlatformServiceJpaRepositoryImpl.java:2920)
    at org.apache.fineract...processCommand(LoanMerchantIssuedRefundCommandHandler.java:41)
    at org.apache.fineract...processCommandAndSaveResult(CommandSourceService.java:120)
    at org.apache.fineract...executeCommandInTransaction(SynchronousCommandProcessingService.java:158)
    at org.apache.fineract...executeCommandAttempt(SynchronousCommandProcessingService.java:150)
Showing 20 of 36 frames.
```

### 回放中实际观察到的现象

**Observed symptom：** LoopGuard 在 2400 次后抛异常；目标 POST 30.225 s；CPU 峰值 55.05%。

**Historical root cause：** 以 PR #5108 / b32837e9b 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`CPU / 长请求 / 循环保护` → `V3 时间窗口` → `replay-v3-2390-2526c613-090d-4ecd-8190-1168b3784519` → `代表 Trace 57c21cbd1f5ae229b2b058b19fdd72a6` → `历史 PR PR #5108 / b32837e9b`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.2 FINERACT-2665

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：贷款修改返回 HTTP 500；NPE 位于 InterestMethod.fromInt:45。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T13:33:55.008+08:00` |
| 结束 | `2026-08-19T13:37:17.297+08:00` |
| Correlation ID | `replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12` |
| Selector | `none` |
| Exit codes / timed out | `1` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12 --since 2026-08-19T13:33:55.008+08:00 --until 2026-08-19T13:37:17.297+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                              
--------------  ---------------------------------------------------
Scope           -                                                  
Service         -                                                  
Correlation ID  replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12
Logs            49                                                 
Traces          46                                                 

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      14      7.89563  13.1241  13.1241  2026-08-19T13:37:10.008+08:00
container_memory       MiB          14      295.543  743.535  543.293  2026-08-19T13:37:10.008+08:00
jvm_heap               percent      8       36.5176  57.4898  57.4898  2026-08-19T13:37:10.008+08:00
database_availability  boolean      14      1        1        1        2026-08-19T13:37:10.008+08:00
database_connections   connections  14      8        11       11       2026-08-19T13:37:10.008+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:37:16.576+08:00  INFO   -         2026-08-19 05:37:16.574 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-2...
2026-08-19T13:37:16.130+08:00  INFO   -         2026-08-19 05:37:16.127 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [nio-8443-exec-...
2026-08-19T13:37:15.799+08:00  INFO   -         2026-08-19 05:37:15.799 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:15.556+08:00  INFO   -         2026-08-19 05:37:15.556 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:15.410+08:00  INFO   -         2026-08-19 05:37:15.409 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [nio-8443-exec-...
2026-08-19T13:37:15.317+08:00  INFO   -         2026-08-19 05:37:15.317 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:15.235+08:00  INFO   -         2026-08-19 05:37:15.235 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:14.986+08:00  INFO   -         2026-08-19 05:37:14.986 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [nio-8443-exec-...
2026-08-19T13:37:14.888+08:00  INFO   -         2026-08-19 05:37:14.887 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [nio-8443-exec-...
2026-08-19T13:37:14.782+08:00  INFO   -         2026-08-19 05:37:14.782 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [nio-8443-exec-...
2026-08-19T13:37:14.188+08:00  INFO   -         2026-08-19 05:37:14.186 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [nio-8443-exec-...
2026-08-19T13:37:13.981+08:00  INFO   -         2026-08-19 05:37:13.979 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [nio-8443-exec-...
2026-08-19T13:37:13.691+08:00  INFO   -         2026-08-19 05:37:13.690 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:13.525+08:00  INFO   -         2026-08-19 05:37:13.525 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:12.032+08:00  WARN   -         2026-08-19 05:37:12.019 - WARN 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:11.459+08:00  WARN   -         2026-08-19 05:37:11.350 - WARN 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:06.485+08:00  INFO   -         2026-08-19 05:37:06.484 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:05.508+08:00  INFO   -         2026-08-19 05:37:05.508 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:37:02.897+08:00  INFO   -         2026-08-19 05:37:02.896 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-1...
2026-08-19T13:36:57.370+08:00  INFO   -         2026-08-19 05:36:57.369 - INFO 1 [replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12] [ default] --- [io-8443-exec-2...

Showing 20 of 49 logs.

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                            Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:37:16.524+08:00  463680f316abcf4173ca091b43650111  fineract-replay-unified  PUT /fineract-provider/api/v1/jobs/{jobId}                259          -            1                 
2026-08-19T13:37:16.075+08:00  db4144b6288c7aad3d21d19f64e7c62e  fineract-replay-unified  GET /fineract-provider/api/v1/jobs                        240          -            1                 
2026-08-19T13:37:15.777+08:00  16536e8a92e6db61eb4c8164bb00348f  fineract-replay-unified  POST /fineract-provider/api/v1/scheduler                  92           -            1                 
2026-08-19T13:37:15.549+08:00  9dc2d67d507cc7bafaaa0fb8cfbf60ea  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  18           -            1                 
2026-08-19T13:37:15.394+08:00  96a4b530cf48b12a0560022a461ab131  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   119          -            1                 
2026-08-19T13:37:15.295+08:00  3d3a9db8f5c00b06f8d68978e69585a0  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  64           -            1                 
2026-08-19T13:37:15.214+08:00  67791c96f1ef90213c3e2d8675d24cb9  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  42           -            1                 
2026-08-19T13:37:14.949+08:00  aaacc96d35cd15857b1dc0f434c26a7b  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   220          -            1                 
2026-08-19T13:37:14.859+08:00  dc3d22493c8f1d5544ca816042211bfa  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  51           -            1                 
2026-08-19T13:37:14.746+08:00  d6817d218e89b2aec4e2f07d03e19304  fineract-replay-unified  GET /fineract-provider/api/v1/businessdate/{type}         68           -            1                 
2026-08-19T13:37:14.075+08:00  caa3735fc89515bef140a5fc5ab9bd48  fineract-replay-unified  POST /fineract-provider/api/v1/businessdate               651          -            1                 
2026-08-19T13:37:13.918+08:00  504090b2f6e2c3bf4a203913a88488c1  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  111          -            1                 
2026-08-19T13:37:13.627+08:00  39cb1313f9155d99e0fdd82a70ffcebe  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   213          -            1                 
2026-08-19T13:37:13.492+08:00  b206c1d102d84232f48f8520f600dd30  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  77           -            1                 
2026-08-19T13:37:06.366+08:00  442ae0c24ee1b954f5ab339c36957f39  fineract-replay-unified  PUT /fineract-provider/api/v1/loans/{loanId}              6390         -            1                 
2026-08-19T13:37:05.449+08:00  0c7213c1009432111b588de925dd8ce4  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}              245          -            1                 
2026-08-19T13:37:02.852+08:00  f11e85b3c9cec697713aaebaf483ca88  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}              735          -            1                 
2026-08-19T13:36:55.931+08:00  75175b28c0f50d0163c99a971c20d49c  fineract-replay-unified  POST /fineract-provider/api/v1/loans                      6450         -            1                 
2026-08-19T13:36:53.153+08:00  efb70083f8d5bb3c7757608fd0fffaf5  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                1430         -            1                 
2026-08-19T13:36:48.800+08:00  f67d6ce63297f547c9267ba41bbeedc0  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                3635         -            1                 

Showing 20 of 46 traces.
```

#### 重点指标：cpu

```powershell
python telemetry_api_client.py cpu --since 2026-08-19T13:33:55.008+08:00 --until 2026-08-19T13:37:17.297+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-19T13:33:55.008+08:00                            
end     2026-08-19T13:37:17.297+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  14      7.89563  13.1241  13.1241  2026-08-19T13:37:10.008+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-19T13:33:55.008+08:00  7.89563  true 
2026-08-19T13:34:10.008+08:00  7.99913  true 
2026-08-19T13:34:25.008+08:00  8.05757  true 
2026-08-19T13:34:40.008+08:00  8.85109  true 
2026-08-19T13:34:55.008+08:00  9.25604  true 
2026-08-19T13:35:10.008+08:00  8.40677  true 
2026-08-19T13:35:25.008+08:00  7.93466  true 
2026-08-19T13:35:40.008+08:00  8.14623  true 
2026-08-19T13:35:55.008+08:00  8.37102  true 
2026-08-19T13:36:10.008+08:00  8.57734  true 
2026-08-19T13:36:25.008+08:00  8.93895  true 
2026-08-19T13:36:40.008+08:00  9.67611  true 
2026-08-19T13:36:55.008+08:00  11.5932  true 
2026-08-19T13:37:10.008+08:00  13.1241  true
```

### 完整 Trace

#### 代表请求 `442ae0c24ee1b954f5ab339c36957f39`

```powershell
python telemetry_api_client.py trace 442ae0c24ee1b954f5ab339c36957f39 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  77   

SPANS
Start Time                     Service                  Name                                                                    Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ----------------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T13:37:06.366+08:00  fineract-replay-unified  PUT /fineract-provider/api/v1/loans/{loanId}                            6390.86      XJa3t46Nz44=  -             
2026-08-19T13:37:06.397+08:00  fineract-replay-unified  SELECT fineract_tenants                                                 3.58715      3fSyFHZI2W4=  XJa3t46Nz44=  
2026-08-19T13:37:06.404+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             8.23145      xZrpa2U7wb0=  XJa3t46Nz44=  
2026-08-19T13:37:06.406+08:00  fineract-replay-unified  SELECT fineract_default                                                 1.82993      0XFSqETAQ04=  xZrpa2U7wb0=  
2026-08-19T13:37:06.408+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.759627     OToqgF5bqmk=  xZrpa2U7wb0=  
2026-08-19T13:37:06.412+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                          5.63415      H2gNNwB5oOI=  XJa3t46Nz44=  
2026-08-19T13:37:06.415+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                                 0.457678     QiMRKvgGkTk=  H2gNNwB5oOI=  
2026-08-19T13:37:06.420+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                    53.744       JcVe8o1remc=  XJa3t46Nz44=  
2026-08-19T13:37:06.422+08:00  fineract-replay-unified  SELECT fineract_default                                                 2.69149      jnlzbCEyQzs=  JcVe8o1remc=  
2026-08-19T13:37:06.467+08:00  fineract-replay-unified  SELECT fineract_default                                                 4.05159      X0CYnRKvWWg=  JcVe8o1remc=  
2026-08-19T13:37:06.535+08:00  fineract-replay-unified  ProgressiveLoanModelRepository.findLoanIdsRequiringModelRecalculation   101.453      9taugwIcw6M=  XJa3t46Nz44=  
2026-08-19T13:37:06.625+08:00  fineract-replay-unified  SELECT fineract_default                                                 8.52394      PQ0Z5THW6HA=  9taugwIcw6M=  
2026-08-19T13:37:06.648+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             3.04429      NcdS3GBMav8=  XJa3t46Nz44=  
2026-08-19T13:37:06.650+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.85291      PTsLy2ARj+Y=  NcdS3GBMav8=  
2026-08-19T13:37:06.686+08:00  fineract-replay-unified  SELECT fineract_default.job                                             1.38237      3ZG17FKecMY=  XJa3t46Nz44=  
2026-08-19T13:37:06.690+08:00  fineract-replay-unified  CommandSourceRepository.findByActionNameAndEntityNameAndIdempotencyKey  5.93615      udtrIIR0FhY=  XJa3t46Nz44=  
2026-08-19T13:37:06.694+08:00  fineract-replay-unified  SELECT fineract_default.m_portfolio_command_source                      0.342844     Cozoi29bMKs=  udtrIIR0FhY=  
2026-08-19T13:37:06.700+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             4.43281      uUDju6kCBAI=  XJa3t46Nz44=  
2026-08-19T13:37:06.702+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 2.01681      mS5/8wkAFS4=  uUDju6kCBAI=  
2026-08-19T13:37:06.704+08:00  fineract-replay-unified  CommandSourceRepository.saveAndFlush                                    22.0485      Ch6NdwAtpbo=  XJa3t46Nz44=  

Showing 20 of 77 spans.
```

### Java 源码帧

```powershell
python telemetry_api_client.py source 442ae0c24ee1b954f5ab339c36957f39 --symbol-prefix org.apache.fineract --api-url http://1.14.96.57:8787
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

### 回放中实际观察到的现象

**Observed symptom：** 贷款修改返回 HTTP 500；NPE 位于 InterestMethod.fromInt:45。

**Historical root cause：** 以 PR #6059 / 9ceb65fda 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`HTTP 500 / 空指针` → `V3 时间窗口` → `replay-v3-2665-0b08f9cd-0061-4a69-b8ad-25b45e619d12` → `代表 Trace 442ae0c24ee1b954f5ab339c36957f39` → `历史 PR PR #6059 / 9ceb65fda`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.3 FINERACT-2668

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：300 客户、30 活跃贷款、4 路模板下载；下载阶段约 31.5 s，Heap/工作集明显增长。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T13:52:57.696+08:00` |
| 结束 | `2026-08-19T14:09:48.924+08:00` |
| Correlation ID | `replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af --since 2026-08-19T13:52:57.696+08:00 --until 2026-08-19T14:09:48.924+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                              
--------------  ---------------------------------------------------
Scope           -                                                  
Service         -                                                  
Correlation ID  replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af
Logs            470                                                
Traces          460                                                

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      68      3.15912  17.3042  11.4387  2026-08-19T14:09:42.696+08:00
container_memory       MiB          68      143.18   738.434  548.18   2026-08-19T14:09:42.696+08:00
jvm_heap               percent      59      31.8574  67.8009  37.4922  2026-08-19T14:09:42.696+08:00
database_availability  boolean      68      1        1        1        2026-08-19T14:09:42.696+08:00
database_connections   connections  68      8        10       8        2026-08-19T14:09:42.696+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T14:09:48.088+08:00  INFO   -         2026-08-19 06:09:48.087 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:47.465+08:00  INFO   -         2026-08-19 06:09:47.464 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:47.025+08:00  INFO   -         2026-08-19 06:09:47.024 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [io-8443-exec-1...
2026-08-19T14:09:46.400+08:00  INFO   -         2026-08-19 06:09:46.399 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:46.327+08:00  INFO   -         2026-08-19 06:09:46.293 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:46.240+08:00  INFO   -         2026-08-19 06:09:46.237 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:46.148+08:00  INFO   -         2026-08-19 06:09:46.146 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [io-8443-exec-1...
2026-08-19T14:09:45.698+08:00  INFO   -         2026-08-19 06:09:45.698 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [io-8443-exec-1...
2026-08-19T14:09:45.649+08:00  INFO   -         2026-08-19 06:09:45.649 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:45.467+08:00  INFO   -         2026-08-19 06:09:45.467 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:44.042+08:00  INFO   -         2026-08-19 06:09:44.042 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:43.953+08:00  INFO   -         2026-08-19 06:09:43.952 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:43.525+08:00  INFO   -         2026-08-19 06:09:43.525 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [io-8443-exec-1...
2026-08-19T14:09:42.759+08:00  INFO   -         2026-08-19 06:09:42.759 - INFO 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:35.360+08:00  WARN   -         2026-08-19 06:09:35.360 - WARN 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:35.359+08:00  WARN   -         2026-08-19 06:09:35.359 - WARN 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [io-8443-exec-1...
2026-08-19T14:09:35.357+08:00  WARN   -         2026-08-19 06:09:35.357 - WARN 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:35.356+08:00  WARN   -         2026-08-19 06:09:35.352 - WARN 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [io-8443-exec-1...
2026-08-19T14:09:35.356+08:00  WARN   -         2026-08-19 06:09:35.352 - WARN 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...
2026-08-19T14:09:35.355+08:00  WARN   -         2026-08-19 06:09:35.352 - WARN 1 [replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af] [ default] --- [nio-8443-exec-...

Showing 20 of 470 logs.

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T14:09:47.339+08:00  f77773dbba096aaed650d549ee5f5e72  fineract-replay-unified  GET /fineract-provider/api/v1/jobs                               506          -            1                 
2026-08-19T14:09:46.973+08:00  7f15aa8ddcd9a8372a38830d93a65c13  fineract-replay-unified  POST /fineract-provider/api/v1/scheduler                         217          -            1                 
2026-08-19T14:09:46.390+08:00  a69fe8962f936425e2f7230130c62f78  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         17           -            1                 
2026-08-19T14:09:46.285+08:00  c616012204096f25b11ff373a3d022c6  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}          56           -            1                 
2026-08-19T14:09:46.216+08:00  d6e995cf05ca6f0a4d39ef08aa346ba0  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         36           -            1                 
2026-08-19T14:09:45.912+08:00  9f2e76ee5885343dbef7292854795856  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         242          -            1                 
2026-08-19T14:09:45.687+08:00  9104c227f8efb73bf3ae9abd1d348abf  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}          195          -            1                 
2026-08-19T14:09:45.531+08:00  5f745ec241f03fb1cc9e50fb3964282a  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         122          -            1                 
2026-08-19T14:09:45.461+08:00  46fa8c1129f198e5c6960a92de5be8e0  fineract-replay-unified  GET /fineract-provider/api/v1/businessdate/{type}                26           -            1                 
2026-08-19T14:09:44.029+08:00  9ff27bcdaa3ddc0c9b5a97524c8740a3  fineract-replay-unified  POST /fineract-provider/api/v1/businessdate                      1392         -            1                 
2026-08-19T14:09:43.944+08:00  2648c376997c9aeb8560cbf60f9f8f3a  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         13           -            1                 
2026-08-19T14:09:43.475+08:00  b5ce1e56aad05b35763f193c95d49bec  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}          606          -            1                 
2026-08-19T14:09:42.389+08:00  1a5d4207e82e5a58669f98b34e6d15a0  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         919          -            1                 
2026-08-19T14:09:07.263+08:00  9c9ccdcf8f51ace845a9922a0875b063  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  31686        -            1                 
2026-08-19T14:09:07.262+08:00  ff19a2a727cb7f251532abc1f7ad0d92  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  31686        -            1                 
2026-08-19T14:09:07.180+08:00  7ef5b1ac39b93c221aa46a193a456630  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  31770        -            1                 
2026-08-19T14:09:06.854+08:00  b74285a5447c05ca4e12c343b209cd4f  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  32094        -            1                 
2026-08-19T14:09:04.331+08:00  4f47dc3ffa126f6111c45889b79cf3c6  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}                    1091         -            1                 
2026-08-19T14:09:03.727+08:00  5c5de67e1b817982f4dab9b414e4f8ce  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}                    507          -            1                 
2026-08-19T14:09:03.101+08:00  8aa7463dbe15003fa77f582b2db8e87b  fineract-replay-unified  POST /fineract-provider/api/v1/loans                             461          -            1                 

Showing 20 of 460 traces.
```

#### 重点指标：jvm

```powershell
python telemetry_api_client.py jvm --since 2026-08-19T13:52:57.696+08:00 --until 2026-08-19T14:09:48.924+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Percentage of maximum Fineract JVM heap currently used.

Field   Value                                                                    
------  -------------------------------------------------------------------------
metric  jvm_heap_percent                                                         
unit    percent                                                                  
start   2026-08-19T13:52:57.696+08:00                                            
end     2026-08-19T14:09:48.924+08:00                                            
scope   {"name":"fineract-replay-unified","job":"fineract-replay-unified-server"}

SUMMARY
Metric            Unit     Points  Minimum  Maximum  Latest   Latest time                  
----------------  -------  ------  -------  -------  -------  -----------------------------
jvm_heap_percent  percent  59      31.8574  67.8009  37.4922  2026-08-19T14:09:42.696+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-19T13:52:57.696+08:00  65.1643  true 
2026-08-19T13:53:12.696+08:00  66.3019  true 
2026-08-19T13:53:27.696+08:00  67.8009  true 
2026-08-19T13:53:42.696+08:00  45.4546  true 
2026-08-19T13:54:42.696+08:00  32.0428  true 
2026-08-19T13:54:57.696+08:00  34.9109  true 
2026-08-19T13:55:12.696+08:00  37.5489  true 
2026-08-19T13:55:27.696+08:00  40.8621  true 
2026-08-19T13:55:42.696+08:00  47.5248  true 
2026-08-19T13:55:57.696+08:00  32.6263  true 
2026-08-19T13:56:12.696+08:00  38.564   true 
2026-08-19T13:56:27.696+08:00  41.4554  true 
2026-08-19T13:56:42.696+08:00  48.4609  true 
2026-08-19T13:56:57.696+08:00  34.6003  true 
2026-08-19T13:57:12.696+08:00  37.5858  true 
2026-08-19T13:57:27.696+08:00  40.41    true 
2026-08-19T13:57:42.696+08:00  53.0167  true 
2026-08-19T13:57:57.696+08:00  33.3305  true 
2026-08-19T13:58:12.696+08:00  36.2423  true 
2026-08-19T13:58:57.696+08:00  36.6604  true 

Showing 20 of 59 samples.
```

### 完整 Trace

#### 代表请求 `b74285a5447c05ca4e12c343b209cd4f`

```powershell
python telemetry_api_client.py trace b74285a5447c05ca4e12c343b209cd4f --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  129  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T14:09:06.854+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  32095        NL97ajc/M2g=  -             
2026-08-19T14:09:06.865+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.527911     vs4GUkGWvhk=  NL97ajc/M2g=  
2026-08-19T14:09:06.866+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.249168     MBhuKuHZW1k=  NL97ajc/M2g=  
2026-08-19T14:09:06.868+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.65978      fdUetdyDEV0=  NL97ajc/M2g=  
2026-08-19T14:09:06.869+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.285276     iwyKFlcVi1M=  fdUetdyDEV0=  
2026-08-19T14:09:06.870+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                   3.06371      GGIPaeAwEEY=  NL97ajc/M2g=  
2026-08-19T14:09:06.872+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                          0.633429     r73XjzQdcO0=  GGIPaeAwEEY=  
2026-08-19T14:09:06.874+08:00  fineract-replay-unified  SELECT fineract_default                                          6.99118      yMakbe11rMw=  FJoAd359sdc=  
2026-08-19T14:09:06.874+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             9.36431      FJoAd359sdc=  NL97ajc/M2g=  
2026-08-19T14:09:06.882+08:00  fineract-replay-unified  SELECT fineract_default                                          1.10597      VEGCCgyxuTo=  FJoAd359sdc=  
2026-08-19T14:09:06.885+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      1.17217      yp5PSgw1cyk=  6XUOTD1WVIk=  
2026-08-19T14:09:06.885+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              1.95905      6XUOTD1WVIk=  NL97ajc/M2g=  
2026-08-19T14:09:16.108+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      4.24329      MUAj4peXEu0=  NL97ajc/M2g=  
2026-08-19T14:09:16.110+08:00  fineract-replay-unified  SELECT fineract_default                                          0.312166     jPYIX1y9VCU=  MUAj4peXEu0=  
2026-08-19T14:09:16.111+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.91651      v3E0Qp1uc/M=  MUAj4peXEu0=  
2026-08-19T14:09:16.238+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      5.09996      wbA735sQA0E=  NL97ajc/M2g=  
2026-08-19T14:09:16.238+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          4.51097      f5EBXvTKDhE=  wbA735sQA0E=  
2026-08-19T14:09:16.316+08:00  fineract-replay-unified  SELECT fineract_default.m_fund                                   7.37582      +wqHHzM//60=  NL97ajc/M2g=  
2026-08-19T14:09:16.334+08:00  fineract-replay-unified  PaymentTypeRepository.findAllByOrderByPositionAsc                9.29208      ZTI+rPvxP4A=  NL97ajc/M2g=  
2026-08-19T14:09:16.340+08:00  fineract-replay-unified  SELECT fineract_default.m_payment_type                           1.72964      222nEPyuJT8=  ZTI+rPvxP4A=  

Showing 20 of 129 spans.
```

### 回放中实际观察到的现象

**Observed symptom：** 300 客户、30 活跃贷款、4 路模板下载；下载阶段约 31.5 s，Heap/工作集明显增长。

**Historical root cause：** 以 PR #6071 / ca99db60b 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`JVM Heap / 工作集增长` → `V3 时间窗口` → `replay-v3-2668-583eb17b-1eac-431c-bb13-07f8488166af` → `代表 Trace b74285a5447c05ca4e12c343b209cd4f` → `历史 PR PR #6071 / ca99db60b`。

### 解释边界

容器未 OOM、未重启；这次有界负载证明内存/GC 压力路径，而不是声称已经达到生产级 OOM。

## 5.4 FINERACT-2111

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：60 次还款后读取贷款；66 条相关 Trace，目标 GET 981 ms。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T12:43:23.306+08:00` |
| 结束 | `2026-08-19T12:44:15.117+08:00` |
| Correlation ID | `replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613 --since 2026-08-19T12:43:23.306+08:00 --until 2026-08-19T12:44:15.117+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                              
--------------  ---------------------------------------------------
Scope           -                                                  
Service         -                                                  
Correlation ID  replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613
Logs            67                                                 
Traces          66                                                 

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      4       13.9054  18.1525  18.1525  2026-08-19T12:44:08.306+08:00
container_memory       MiB          4       516.328  609.816  609.816  2026-08-19T12:44:08.306+08:00
jvm_heap               percent      4       38.1069  52.7589  50.8648  2026-08-19T12:44:08.306+08:00
database_availability  boolean      4       1        1        1        2026-08-19T12:44:08.306+08:00
database_connections   connections  4       11       11       11       2026-08-19T12:44:08.306+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T12:44:13.713+08:00  INFO   -         2026-08-19 04:44:13.712 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [nio-8443-exec-...
2026-08-19T12:44:13.383+08:00  INFO   -         2026-08-19 04:44:13.383 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...
2026-08-19T12:44:13.106+08:00  INFO   -         2026-08-19 04:44:13.106 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [nio-8443-exec-...
2026-08-19T12:44:12.833+08:00  INFO   -         2026-08-19 04:44:12.833 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...
2026-08-19T12:44:12.442+08:00  INFO   -         2026-08-19 04:44:12.441 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-1...
2026-08-19T12:44:12.210+08:00  INFO   -         2026-08-19 04:44:12.210 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [nio-8443-exec-...
2026-08-19T12:44:11.962+08:00  INFO   -         2026-08-19 04:44:11.962 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...
2026-08-19T12:44:11.501+08:00  INFO   -         2026-08-19 04:44:11.501 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [nio-8443-exec-...
2026-08-19T12:44:11.045+08:00  INFO   -         2026-08-19 04:44:11.045 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [nio-8443-exec-...
2026-08-19T12:44:10.673+08:00  INFO   -         2026-08-19 04:44:10.673 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...
2026-08-19T12:44:10.421+08:00  INFO   -         2026-08-19 04:44:10.421 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [nio-8443-exec-...
2026-08-19T12:44:10.138+08:00  INFO   -         2026-08-19 04:44:10.138 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...
2026-08-19T12:44:09.921+08:00  INFO   -         2026-08-19 04:44:09.921 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...
2026-08-19T12:44:09.723+08:00  INFO   -         2026-08-19 04:44:09.720 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [nio-8443-exec-...
2026-08-19T12:44:09.215+08:00  INFO   -         2026-08-19 04:44:09.209 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...
2026-08-19T12:44:08.950+08:00  INFO   -         2026-08-19 04:44:08.950 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [nio-8443-exec-...
2026-08-19T12:44:08.608+08:00  INFO   -         2026-08-19 04:44:08.608 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...
2026-08-19T12:44:08.399+08:00  INFO   -         2026-08-19 04:44:08.398 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-1...
2026-08-19T12:44:08.144+08:00  INFO   -         2026-08-19 04:44:08.144 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-1...
2026-08-19T12:44:07.818+08:00  INFO   -         2026-08-19 04:44:07.817 - INFO 1 [replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613] [ default] --- [io-8443-exec-2...

Showing 20 of 67 logs.

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                              Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ----------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T12:44:13.704+08:00  d89b20147dc8f6373082ed36618b6465  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}                981          -            1                 
2026-08-19T12:44:13.375+08:00  46eecc5f905643a010c409539dbae164  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  313          -            1                 
2026-08-19T12:44:13.097+08:00  3dec8e4adf205a552893de03ad35b707  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  262          -            1                 
2026-08-19T12:44:12.826+08:00  b63ccd1d4213bb90c6a9c78c4c036a05  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  253          -            1                 
2026-08-19T12:44:12.435+08:00  2fbec6fd643c34846b5896002e81f0bd  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  364          -            1                 
2026-08-19T12:44:12.204+08:00  3fe9e0e634ed8853fa275e75113fc7ed  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  217          -            1                 
2026-08-19T12:44:11.957+08:00  4c255f9dda25e523b21ae9598aedbc23  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  235          -            1                 
2026-08-19T12:44:11.489+08:00  1a61df6777504f0ee7bc87b503f5ecce  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  454          -            1                 
2026-08-19T12:44:11.035+08:00  f30d522354affbae96829d77d31a17bf  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  431          -            1                 
2026-08-19T12:44:10.666+08:00  3d460db90f3586f9171ec5795ef385f8  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  348          -            1                 
2026-08-19T12:44:10.406+08:00  736ea62917b46048694aefbe770bd942  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  252          -            1                 
2026-08-19T12:44:10.128+08:00  aacf2afef3f11005a932a6038b55152f  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  261          -            1                 
2026-08-19T12:44:09.914+08:00  b8fcb78e43b8cd68ac722b62e029a545  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  206          -            1                 
2026-08-19T12:44:09.706+08:00  9e75d6612ebea294e9f15b977ac8daf3  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  191          -            1                 
2026-08-19T12:44:09.196+08:00  86a9da91c74c690096b725ef019bd1f9  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  498          -            1                 
2026-08-19T12:44:08.943+08:00  14caf2c15a3e0c341ab355d55b11ac71  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  222          -            1                 
2026-08-19T12:44:08.602+08:00  e5aab854d269ec965818a665c22b08ca  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  332          -            1                 
2026-08-19T12:44:08.393+08:00  7c819173759a15013f2ce1c3d2a6cff1  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  199          -            1                 
2026-08-19T12:44:08.136+08:00  ae769f5bc37762bdee32f60b07d606f0  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  248          -            1                 
2026-08-19T12:44:07.810+08:00  e4357953d04036328924f7a2725c1b20  fineract-replay-unified  POST /fineract-provider/api/v1/loans/{loanId}/transactions  317          -            1                 

Showing 20 of 66 traces.
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T12:43:23.306+08:00 --until 2026-08-19T12:44:15.117+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T12:43:23.306+08:00                                                                                           
end     2026-08-19T12:44:15.117+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  4       1        1        1       2026-08-19T12:44:08.306+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T12:43:23.306+08:00  1      true 
2026-08-19T12:43:38.306+08:00  1      true 
2026-08-19T12:43:53.306+08:00  1      true 
2026-08-19T12:44:08.306+08:00  1      true
```

### 完整 Trace

#### 代表请求 `d89b20147dc8f6373082ed36618b6465`

```powershell
python telemetry_api_client.py trace d89b20147dc8f6373082ed36618b6465 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  166  

SPANS
Start Time                     Service                  Name                                                                                                                     Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  -----------------------------------------------------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T12:44:13.704+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}                                                                             981.93       eaR02VWB8rQ=  -             
2026-08-19T12:44:13.706+08:00  fineract-replay-unified  SELECT fineract_tenants                                                                                                  0.624352     RPfCpZASIl4=  eaR02VWB8rQ=  
2026-08-19T12:44:13.707+08:00  fineract-replay-unified  SELECT fineract_tenants                                                                                                  0.517962     gdOQP0bitC0=  eaR02VWB8rQ=  
2026-08-19T12:44:13.708+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.401954     tKeOhImFFSc=  3bfW8VjYk04=  
2026-08-19T12:44:13.708+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.83112      3bfW8VjYk04=  eaR02VWB8rQ=  
2026-08-19T12:44:13.709+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                                                                     2.73394      T+bAyq/TpaI=  eaR02VWB8rQ=  
2026-08-19T12:44:13.710+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  1.21223      tOCpo9sRm/o=  T+bAyq/TpaI=  
2026-08-19T12:44:13.711+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  0.243126     OsJBrs2CfC4=  T+bAyq/TpaI=  
2026-08-19T12:44:13.741+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.48465      m/8P13qVig4=  8zkwKSEDhmA=  
2026-08-19T12:44:13.741+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              1.07308      8zkwKSEDhmA=  eaR02VWB8rQ=  
2026-08-19T12:44:13.742+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.417743     yJgVAZrjek4=  OvLo5QH5HVk=  
2026-08-19T12:44:13.742+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.504747     OvLo5QH5HVk=  eaR02VWB8rQ=  
2026-08-19T12:44:13.743+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  2.07696      H3sTuRtU7RE=  eaR02VWB8rQ=  
2026-08-19T12:44:13.746+08:00  fineract-replay-unified  LoanRepository.getReferenceById                                                                                          5.20045      a1j/O1d2bIA=  eaR02VWB8rQ=  
2026-08-19T12:44:13.751+08:00  fineract-replay-unified  LoanDelinquencyTagHistoryRepository.findByLoanAndLiftedOnDate                                                            1.99777      tNEwQkRScBw=  eaR02VWB8rQ=  
2026-08-19T12:44:13.752+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_delinquency_tag_history                                                                   0.540885     Oc4b6QJ7Mww=  tNEwQkRScBw=  
2026-08-19T12:44:13.773+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  3.53719      V8jeail1rVM=  eaR02VWB8rQ=  
2026-08-19T12:44:13.778+08:00  fineract-replay-unified  LoanRepaymentScheduleInstallmentRepository.countLoanRepaymentScheduleInstallmentsByLoan_IdAndAdditionalAndIsDownPayment  9.06448      Z1fseCwUwrk=  eaR02VWB8rQ=  
2026-08-19T12:44:13.783+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  0.830609     221fXr1I9Fo=  Z1fseCwUwrk=  
2026-08-19T12:44:13.787+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.898728     BfnLfOjfPjg=  WN12Ok7IwZI=  

Showing 20 of 166 spans.
```

### 回放中实际观察到的现象

**Observed symptom：** 60 次还款后读取贷款；66 条相关 Trace，目标 GET 981 ms。

**Historical root cause：** 以 PR #3997 / bd19f28cb 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`N+1 SQL / HTTP 延迟` → `V3 时间窗口` → `replay-v3-2111-a3419855-0e4c-4e8d-8c7f-cc46a7872613` → `代表 Trace d89b20147dc8f6373082ed36618b6465` → `历史 PR PR #3997 / bd19f28cb`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.5 FINERACT-1678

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：100 次逾期计算；服务端 76 ms，端到端 401.635 ms。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T12:44:39.789+08:00` |
| 结束 | `2026-08-19T12:44:40.382+08:00` |
| Correlation ID | `replay-v3-1678-5e26f234-847d-455f-a5d0-23c9b0c01dde` |
| Regression phase | `replay-v3-1678-5e26f234-847d-455f-a5d0-23c9b0c01dde-regression` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-1678-5e26f234-847d-455f-a5d0-23c9b0c01dde-regression --since 2026-08-19T12:44:39.789+08:00 --until 2026-08-19T12:44:40.382+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-1678-5e26f234-847d-455f-a5d0-23c9b0c01dde-regression
Logs            1                                                             
Traces          1                                                             

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      1       19.2355  19.2355  19.2355  2026-08-19T12:44:39.789+08:00
container_memory       MiB          1       616.543  616.543  616.543  2026-08-19T12:44:39.789+08:00
jvm_heap               percent      1       44.2944  44.2944  44.2944  2026-08-19T12:44:39.789+08:00
database_availability  boolean      1       1        1        1        2026-08-19T12:44:39.789+08:00
database_connections   connections  1       10       10       10       2026-08-19T12:44:39.789+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T12:44:39.969+08:00  INFO   -         2026-08-19 04:44:39.969 - INFO 1 [replay-v3-1678-5e26f234-847d-455f-a5d0-23c9b0c01dde-regression] [ default] --- [io-...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                             Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T12:44:39.960+08:00  550e21955d970be9e35b07196331d825  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/overdue-cob  389          -            1
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T12:44:39.789+08:00 --until 2026-08-19T12:44:40.382+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T12:44:39.789+08:00                                                                                           
end     2026-08-19T12:44:40.382+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  1       1        1        1       2026-08-19T12:44:39.789+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T12:44:39.789+08:00  1      true
```

### 完整 Trace

#### 代表请求 `550e21955d970be9e35b07196331d825`

```powershell
python telemetry_api_client.py trace 550e21955d970be9e35b07196331d825 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  120  

SPANS
Start Time                     Service                  Name                                                       Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------  -----------  ------------  --------------
2026-08-19T12:44:39.960+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/overdue-cob  389.47       5Ru6kNGNU9Y=  -             
2026-08-19T12:44:39.963+08:00  fineract-replay-unified  SELECT fineract_tenants                                    2.21702      TvdTaxOD6F8=  5Ru6kNGNU9Y=  
2026-08-19T12:44:39.965+08:00  fineract-replay-unified  SELECT fineract_default                                    0.25612      vOJNgcnSJ7A=  3Rig4TMWu2Q=  
2026-08-19T12:44:39.965+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                1.49029      3Rig4TMWu2Q=  5Ru6kNGNU9Y=  
2026-08-19T12:44:39.966+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                    0.927431     AFxYv1fpAV0=  3Rig4TMWu2Q=  
2026-08-19T12:44:39.967+08:00  fineract-replay-unified  SELECT fineract_default                                    0.630444     Hnd6Op0eA20=  0vruommWu2A=  
2026-08-19T12:44:39.967+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled       1.34025      0vruommWu2A=  5Ru6kNGNU9Y=  
2026-08-19T12:44:39.968+08:00  fineract-replay-unified  SELECT fineract_default                                    0.206778     oFAQ2IZjQUk=  0vruommWu2A=  
2026-08-19T12:44:39.968+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications        0.252434     Ub6MQO0ormk=  5Ru6kNGNU9Y=  
2026-08-19T12:44:39.969+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                0.156544     7O8pzfrVq6k=  Ub6MQO0ormk=  
2026-08-19T12:44:40.041+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                1.00972      gFjS0Tr452I=  5Ru6kNGNU9Y=  
2026-08-19T12:44:40.042+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                    0.348986     dq63FbVmYPo=  gFjS0Tr452I=  
2026-08-19T12:44:40.044+08:00  fineract-replay-unified  LoanRepository.findById                                    4.4718       FjTuOTf1qmA=  5Ru6kNGNU9Y=  
2026-08-19T12:44:40.045+08:00  fineract-replay-unified  SELECT fineract_default.m_loan                             0.471846     xWrRB6IggQg=  FjTuOTf1qmA=  
2026-08-19T12:44:40.047+08:00  fineract-replay-unified  SELECT fineract_default.m_client                           0.1598       6A0i1eivsSA=  FjTuOTf1qmA=  
2026-08-19T12:44:40.048+08:00  fineract-replay-unified  SELECT fineract_default.m_office                           0.688382     BgxBj+zzyj8=  FjTuOTf1qmA=  
2026-08-19T12:44:40.056+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                    0.195407     Sa3O1awOxLo=  ehLEXBQ0U5c=  
2026-08-19T12:44:40.056+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                0.384822     ehLEXBQ0U5c=  5Ru6kNGNU9Y=  
2026-08-19T12:44:40.057+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                    0.103745     auTjW/Z0elY=  cpp+dDC3zX4=  
2026-08-19T12:44:40.057+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                0.177863     cpp+dDC3zX4=  5Ru6kNGNU9Y=  

Showing 20 of 120 spans.
```

### 回放中实际观察到的现象

**Observed symptom：** 100 次逾期计算；服务端 76 ms，端到端 401.635 ms。

**Historical root cause：** 以 PR #2542 / 950f6489f 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`逐贷款逾期重算` → `V3 时间窗口` → `replay-v3-1678-5e26f234-847d-455f-a5d0-23c9b0c01dde` → `代表 Trace 550e21955d970be9e35b07196331d825` → `历史 PR PR #2542 / 950f6489f`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.6 FINERACT-1724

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：200×4×1024 消息负载；请求 9.05 s，Heap 从 365,819,424 增至 382,175,416 B。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T12:45:02.346+08:00` |
| 结束 | `2026-08-19T12:45:11.498+08:00` |
| Correlation ID | `replay-v3-1724-8e804601-60eb-46a1-bc1b-f0fe2e5c8d8b` |
| Regression phase | `replay-v3-1724-8e804601-60eb-46a1-bc1b-f0fe2e5c8d8b-regression` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-1724-8e804601-60eb-46a1-bc1b-f0fe2e5c8d8b-regression --since 2026-08-19T12:45:02.346+08:00 --until 2026-08-19T12:45:11.498+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-1724-8e804601-60eb-46a1-bc1b-f0fe2e5c8d8b-regression
Logs            1                                                             
Traces          1                                                             

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      1       17.4787  17.4787  17.4787  2026-08-19T12:45:02.346+08:00
container_memory       MiB          1       543.562  543.562  543.562  2026-08-19T12:45:02.346+08:00
jvm_heap               percent      1       46.6531  46.6531  46.6531  2026-08-19T12:45:02.346+08:00
database_availability  boolean      1       1        1        1        2026-08-19T12:45:02.346+08:00
database_connections   connections  1       9        9        9        2026-08-19T12:45:02.346+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T12:45:02.455+08:00  INFO   -         2026-08-19 04:45:02.454 - INFO 1 [replay-v3-1724-8e804601-60eb-46a1-bc1b-f0fe2e5c8d8b-regression] [ default] --- [io-...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T12:45:02.434+08:00  772c5e107a0979d2512cd6296d139a66  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/jms-session-leak  9028         -            1
```

#### 重点指标：memory

```powershell
python telemetry_api_client.py memory --since 2026-08-19T12:45:02.346+08:00 --until 2026-08-19T12:45:11.498+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-19T12:45:02.346+08:00                            
end     2026-08-19T12:45:11.498+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   1       543.562  543.562  543.562  2026-08-19T12:45:02.346+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-19T12:45:02.346+08:00  543.562  true
```

### 完整 Trace

#### 代表请求 `772c5e107a0979d2512cd6296d139a66`

```powershell
python telemetry_api_client.py trace 772c5e107a0979d2512cd6296d139a66 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  812  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T12:45:02.434+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/jms-session-leak  9028.17      Vxqg6U47f0o=  -             
2026-08-19T12:45:02.442+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.674185     Yqi6njkdUwE=  Vxqg6U47f0o=  
2026-08-19T12:45:02.444+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      3.29193      v71hQIM5lik=  Vxqg6U47f0o=  
2026-08-19T12:45:02.445+08:00  fineract-replay-unified  SELECT fineract_default                                          0.519665     TGttwYv36KA=  v71hQIM5lik=  
2026-08-19T12:45:02.446+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.835067     tNuYIjrGUkk=  v71hQIM5lik=  
2026-08-19T12:45:02.447+08:00  fineract-replay-unified  SELECT fineract_default                                          0.523242     WoxHS76Mu4I=  5jfLkQHwJAk=  
2026-08-19T12:45:02.447+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             1.12672      5jfLkQHwJAk=  Vxqg6U47f0o=  
2026-08-19T12:45:02.448+08:00  fineract-replay-unified  SELECT fineract_default                                          0.229        rbQOEP5G6Ak=  5jfLkQHwJAk=  
2026-08-19T12:45:02.449+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      5.25141      7OVrOD0jDRg=  znlkP6FY31M=  
2026-08-19T12:45:02.449+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              5.35672      znlkP6FY31M=  Vxqg6U47f0o=  
2026-08-19T12:45:02.469+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.17014      D8aqU/PTzxk=  Vxqg6U47f0o=  
2026-08-19T12:45:02.470+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.225885     rM/MBuEpCc0=  D8aqU/PTzxk=  
2026-08-19T12:45:02.797+08:00  fineract-replay-unified  fineract.replay.events publish                                   257.119      rxkrZVBKgR0=  Vxqg6U47f0o=  
2026-08-19T12:45:03.055+08:00  fineract-replay-unified  fineract.replay.events publish                                   9.82652      2L7b7+tyWlY=  Vxqg6U47f0o=  
2026-08-19T12:45:03.064+08:00  fineract-replay-unified  fineract.replay.events publish                                   9.50699      tFeAxj8ogw8=  Vxqg6U47f0o=  
2026-08-19T12:45:03.074+08:00  fineract-replay-unified  fineract.replay.events publish                                   10.7935      i+oU33hjDX8=  Vxqg6U47f0o=  
2026-08-19T12:45:03.116+08:00  fineract-replay-unified  fineract.replay.events publish                                   32.8923      CQTgEvjRXEM=  Vxqg6U47f0o=  
2026-08-19T12:45:03.149+08:00  fineract-replay-unified  fineract.replay.events publish                                   17.3659      JpF+0ISIyMw=  Vxqg6U47f0o=  
2026-08-19T12:45:03.166+08:00  fineract-replay-unified  fineract.replay.events publish                                   12.9195      eTvMWLZrKMA=  Vxqg6U47f0o=  
2026-08-19T12:45:03.179+08:00  fineract-replay-unified  fineract.replay.events publish                                   111.774      jHxlajs3iZA=  Vxqg6U47f0o=  

Showing 20 of 812 spans.
```

### 回放中实际观察到的现象

**Observed symptom：** 200×4×1024 消息负载；请求 9.05 s，Heap 从 365,819,424 增至 382,175,416 B。

**Historical root cause：** 以 PR #3081 / f0d2e9326 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`JMS Session 生命周期泄漏` → `V3 时间窗口` → `replay-v3-1724-8e804601-60eb-46a1-bc1b-f0fe2e5c8d8b` → `代表 Trace 772c5e107a0979d2512cd6296d139a66` → `历史 PR PR #3081 / f0d2e9326`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.7 FINERACT-1981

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：独立 selector 下贷款请求最长 16.728 s，暴露重复摊销计算。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。
本场景以 selector=`1981` 重建 JVM，只关闭 1981 memoization，同时保留 2390 EMI 修复。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T12:49:39.578+08:00` |
| 结束 | `2026-08-19T12:51:22.317+08:00` |
| Correlation ID | `replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78` |
| Regression phase | `replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression` |
| Selector | `1981` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression --since 2026-08-19T12:49:39.578+08:00 --until 2026-08-19T12:51:22.317+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression
Logs            6                                                             
Traces          5                                                             

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      7       50.5531  52.9706  51.6919  2026-08-19T12:51:09.578+08:00
container_memory       MiB          7       692.184  1227.78  692.184  2026-08-19T12:51:09.578+08:00
jvm_heap               percent      4       34.6188  64.9991  54.5766  2026-08-19T12:51:09.578+08:00
database_availability  boolean      7       1        1        1        2026-08-19T12:51:09.578+08:00
database_connections   connections  7       9        9        9        2026-08-19T12:51:09.578+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T12:51:13.734+08:00  INFO   -         2026-08-19 04:51:13.733 - INFO 1 [replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression] [ default] --- [nio...
2026-08-19T12:51:05.831+08:00  INFO   -         2026-08-19 04:51:05.831 - INFO 1 [replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression] [ default] --- [io-...
2026-08-19T12:50:50.215+08:00  INFO   -         2026-08-19 04:50:50.214 - INFO 1 [replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression] [ default] --- [io-...
2026-08-19T12:50:49.106+08:00  INFO   -         2026-08-19 04:50:49.103 - INFO 1 [replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression] [ default] --- [io-...
2026-08-19T12:50:46.978+08:00  INFO   -         2026-08-19 04:50:46.975 - INFO 1 [replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression] [ default] --- [nio...
2026-08-19T12:50:41.405+08:00  INFO   -         2026-08-19 04:50:41.403 - INFO 1 [replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78-regression] [ default] --- [nio...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                               Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -------------------------------------------  -----------  -----------  ------------------
2026-08-19T12:51:13.707+08:00  2690fa9f1d32a662867f0e1a917909ea  fineract-replay-unified  POST /fineract-provider/api/v1/loans         8176         -            1                 
2026-08-19T12:51:05.802+08:00  9047587fc35ef9212f6cf780474f95a9  fineract-replay-unified  POST /fineract-provider/api/v1/loans         7883         -            1                 
2026-08-19T12:50:49.051+08:00  8eee80206628910e76ef8250088301a7  fineract-replay-unified  POST /fineract-provider/api/v1/loans         16728        -            1                 
2026-08-19T12:50:46.877+08:00  9efa9a69b8f0f22d3b2dc5e615e570dc  fineract-replay-unified  POST /fineract-provider/api/v1/loanproducts  2166         -            1                 
2026-08-19T12:49:39.916+08:00  2bb9c9c961e0aa7e97a4eddf42d31fa6  fineract-replay-unified  POST /fineract-provider/api/v1/clients       66485        -            1
```

#### 重点指标：cpu

```powershell
python telemetry_api_client.py cpu --since 2026-08-19T12:49:39.578+08:00 --until 2026-08-19T12:51:22.317+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-19T12:49:39.578+08:00                            
end     2026-08-19T12:51:22.317+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  7       50.5531  52.9706  51.6919  2026-08-19T12:51:09.578+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-19T12:49:39.578+08:00  50.5531  true 
2026-08-19T12:49:54.578+08:00  52.2144  true 
2026-08-19T12:50:09.578+08:00  51.5392  true 
2026-08-19T12:50:24.578+08:00  52.4012  true 
2026-08-19T12:50:39.578+08:00  52.9706  true 
2026-08-19T12:50:54.578+08:00  52.2932  true 
2026-08-19T12:51:09.578+08:00  51.6919  true
```

### 完整 Trace

#### 代表请求 `8eee80206628910e76ef8250088301a7`

```powershell
python telemetry_api_client.py trace 8eee80206628910e76ef8250088301a7 --api-url http://1.14.96.57:8787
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
2026-08-19T12:50:49.051+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/loans                                16728.9      Zx32Inz9IEA=  -             
2026-08-19T12:50:49.069+08:00  fineract-replay-unified  SELECT fineract_tenants                                             0.660771     T3FKlkjo6ak=  Zx32Inz9IEA=  
2026-08-19T12:50:49.071+08:00  fineract-replay-unified  SELECT fineract_tenants                                             0.493887     lLt7k1rl/Ik=  Zx32Inz9IEA=  
2026-08-19T12:50:49.075+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         5.56644      4/v83BqzBSo=  Zx32Inz9IEA=  
2026-08-19T12:50:49.076+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             2.16368      Fqyv2jZmHII=  4/v83BqzBSo=  
2026-08-19T12:50:49.083+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                10.14        /IITcR3+SHQ=  Zx32Inz9IEA=  
2026-08-19T12:50:49.085+08:00  fineract-replay-unified  SELECT fineract_default                                             2.51165      xEy8J/ErMio=  /IITcR3+SHQ=  
2026-08-19T12:50:49.089+08:00  fineract-replay-unified  SELECT fineract_default                                             1.65234      6TE4ZHdQ/Jk=  /IITcR3+SHQ=  
2026-08-19T12:50:49.096+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                 2.57232      sGFghUcXSp8=  Zx32Inz9IEA=  
2026-08-19T12:50:49.097+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                         1.6952       Yh/Eteh6CV0=  sGFghUcXSp8=  
2026-08-19T12:50:49.829+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         3.86411      1HrZFi3gIc0=  Zx32Inz9IEA=  
2026-08-19T12:50:49.830+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             0.423415     wnVPCHgE4dA=  1HrZFi3gIc0=  
2026-08-19T12:50:49.833+08:00  fineract-replay-unified  LoanProductRepository.findById                                      90.819       ff8umH2NFzQ=  Zx32Inz9IEA=  
2026-08-19T12:50:49.846+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan                              5.01683      TBHXEGbMAsU=  ff8umH2NFzQ=  
2026-08-19T12:50:49.858+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_floating_rates               1.95699      yvdsKZHWCmw=  ff8umH2NFzQ=  
2026-08-19T12:50:49.862+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_configurable_attributes      3.05207      1dgoZjtjIFA=  ff8umH2NFzQ=  
2026-08-19T12:50:49.870+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_guarantee_details            3.13368      r8RJ7187OYg=  ff8umH2NFzQ=  
2026-08-19T12:50:49.882+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_recalculation_details        0.469491     Pdc73/CuKs8=  ff8umH2NFzQ=  
2026-08-19T12:50:49.886+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_variable_installment_config  0.733356     PFM/dtBPyU8=  ff8umH2NFzQ=  
2026-08-19T12:50:49.895+08:00  fineract-replay-unified  SELECT fineract_default                                             3.4257       35dCCsjTMFM=  ff8umH2NFzQ=  

Showing 20 of 63 spans.
```

### 回放中实际观察到的现象

**Observed symptom：** 独立 selector 下贷款请求最长 16.728 s，暴露重复摊销计算。

**Historical root cause：** 以 PR #4103 / f94e293d1 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`重复摊销计算 / 长请求` → `V3 时间窗口` → `replay-v3-1981-ee447cb0-0b70-4be6-87ce-65963b2f7a78` → `代表 Trace 8eee80206628910e76ef8250088301a7` → `历史 PR PR #4103 / f94e293d1`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.8 FINERACT-2234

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：100 次交易读取；HTTP 23.711 s，Heap 从 389,026,960 增至 415,497,408 B。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T12:56:11.380+08:00` |
| 结束 | `2026-08-19T12:56:35.906+08:00` |
| Correlation ID | `replay-v3-2234-2bd73733-0c23-40a7-bf6e-45b67fb67930` |
| Regression phase | `replay-v3-2234-2bd73733-0c23-40a7-bf6e-45b67fb67930-regression` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2234-2bd73733-0c23-40a7-bf6e-45b67fb67930-regression --since 2026-08-19T12:56:11.380+08:00 --until 2026-08-19T12:56:35.906+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-2234-2bd73733-0c23-40a7-bf6e-45b67fb67930-regression
Logs            1                                                             
Traces          1                                                             

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      2       52.7614  54.186   52.7614  2026-08-19T12:56:26.380+08:00
container_memory       MiB          2       623.348  1204.82  623.348  2026-08-19T12:56:26.380+08:00
jvm_heap               percent      2       53.0689  54.7338  54.7338  2026-08-19T12:56:26.380+08:00
database_availability  boolean      2       1        1        1        2026-08-19T12:56:26.380+08:00
database_connections   connections  2       9        9        9        2026-08-19T12:56:26.380+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T12:56:31.761+08:00  INFO   -         2026-08-19 04:56:31.761 - INFO 1 [replay-v3-2234-2bd73733-0c23-40a7-bf6e-45b67fb67930-regression] [ default] --- [nio...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                             Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -------------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T12:56:11.626+08:00  7d5124ceaa943333bce22852309910c8  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/transaction-materialization  23410        -            1
```

#### 重点指标：memory

```powershell
python telemetry_api_client.py memory --since 2026-08-19T12:56:11.380+08:00 --until 2026-08-19T12:56:35.906+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-19T12:56:11.380+08:00                            
end     2026-08-19T12:56:35.906+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   2       623.348  1204.82  623.348  2026-08-19T12:56:26.380+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-19T12:56:11.380+08:00  1204.82  true 
2026-08-19T12:56:26.380+08:00  623.348  true
```

### 完整 Trace

#### 代表请求 `7d5124ceaa943333bce22852309910c8`

```powershell
python telemetry_api_client.py trace 7d5124ceaa943333bce22852309910c8 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  918  

SPANS
Start Time                     Service                  Name                                                                       Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  -------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T12:56:11.626+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/transaction-materialization  23410.7      nMJv3zY0zO0=  -             
2026-08-19T12:56:29.624+08:00  fineract-replay-unified  SELECT fineract_tenants                                                    47.5317      zJfiqfpours=  nMJv3zY0zO0=  
2026-08-19T12:56:29.903+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                311.013      bljnh/47XbE=  nMJv3zY0zO0=  
2026-08-19T12:56:30.085+08:00  fineract-replay-unified  SELECT fineract_default                                                    13.597       oP2P96VUl8I=  bljnh/47XbE=  
2026-08-19T12:56:30.107+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                    27.7531      ZleK39uVNvc=  bljnh/47XbE=  
2026-08-19T12:56:30.302+08:00  fineract-replay-unified  PlatformCacheRepository.findById                                           224.48       fvmZ5D9PKZU=  nMJv3zY0zO0=  
2026-08-19T12:56:30.494+08:00  fineract-replay-unified  SELECT fineract_default.c_cache                                            25.5392      siDh4NLd2Us=  fvmZ5D9PKZU=  
2026-08-19T12:56:30.543+08:00  fineract-replay-unified  PlatformCacheRepository.findById                                           1.74846      8SNCGefYM74=  nMJv3zY0zO0=  
2026-08-19T12:56:30.544+08:00  fineract-replay-unified  SELECT fineract_default.c_cache                                            0.784002     LhhhzaKT/o8=  8SNCGefYM74=  
2026-08-19T12:56:30.676+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                       692.867      sVVfeGWMBAk=  nMJv3zY0zO0=  
2026-08-19T12:56:31.161+08:00  fineract-replay-unified  SELECT fineract_default                                                    0.710924     pzQ0AlL7zxc=  sVVfeGWMBAk=  
2026-08-19T12:56:31.163+08:00  fineract-replay-unified  SELECT fineract_default                                                    57.8799      ld5njVj1n3o=  sVVfeGWMBAk=  
2026-08-19T12:56:31.311+08:00  fineract-replay-unified  SELECT fineract_default                                                    39.1171      v+sm1rqpZ3M=  sVVfeGWMBAk=  
2026-08-19T12:56:31.414+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                        98.8096      U808vFGraKc=  nMJv3zY0zO0=  
2026-08-19T12:56:31.499+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                10.0248      V6xfVGmgxZU=  U808vFGraKc=  
2026-08-19T12:56:32.014+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                17.411       tG36yNf8Fl4=  nMJv3zY0zO0=  
2026-08-19T12:56:32.027+08:00  fineract-replay-unified  SELECT fineract_default                                                    0.395553     QaGMphsyKn4=  tG36yNf8Fl4=  
2026-08-19T12:56:32.028+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                    0.735832     fXPfSivC+/c=  tG36yNf8Fl4=  
2026-08-19T12:56:32.060+08:00  fineract-replay-unified  LoanRepository.findById                                                    306.97       nPwj0JhrDVo=  nMJv3zY0zO0=  
2026-08-19T12:56:32.092+08:00  fineract-replay-unified  SELECT fineract_default.m_loan                                             50.9665      Vn/AcnjFmmI=  nPwj0JhrDVo=  

Showing 20 of 918 spans.
```

### 回放中实际观察到的现象

**Observed symptom：** 100 次交易读取；HTTP 23.711 s，Heap 从 389,026,960 增至 415,497,408 B。

**Historical root cause：** 以 PR #4770 / cb6a15c3d 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`贷款交易全量加载` → `V3 时间窗口` → `replay-v3-2234-2bd73733-0c23-40a7-bf6e-45b67fb67930` → `代表 Trace 7d5124ceaa943333bce22852309910c8` → `历史 PR PR #4770 / cb6a15c3d`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.9 FINERACT-1926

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：50,000 行夹具；报表 HTTP 2.266 s，Trace 2.209 s。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T12:56:59.552+08:00` |
| 结束 | `2026-08-19T12:57:12.240+08:00` |
| Correlation ID | `replay-v3-1926-047aec5e-5d9d-4718-a737-e0683fbca17b` |
| Regression phase | `replay-v3-1926-047aec5e-5d9d-4718-a737-e0683fbca17b-regression` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-1926-047aec5e-5d9d-4718-a737-e0683fbca17b-regression --since 2026-08-19T12:56:59.552+08:00 --until 2026-08-19T12:57:12.240+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-1926-047aec5e-5d9d-4718-a737-e0683fbca17b-regression
Logs            1                                                             
Traces          1                                                             

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      1       47.6612  47.6612  47.6612  2026-08-19T12:56:59.552+08:00
container_memory       MiB          1       669.082  669.082  669.082  2026-08-19T12:56:59.552+08:00
jvm_heap               percent      1       54.9257  54.9257  54.9257  2026-08-19T12:56:59.552+08:00
database_availability  boolean      1       1        1        1        2026-08-19T12:56:59.552+08:00
database_connections   connections  1       8        8        8        2026-08-19T12:56:59.552+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T12:57:08.364+08:00  INFO   -         2026-08-19 04:57:08.362 - INFO 1 [replay-v3-1926-047aec5e-5d9d-4718-a737-e0683fbca17b-regression] [ default] --- [nio...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -----------------------------------------------------  -----------  -----------  ------------------
2026-08-19T12:57:08.299+08:00  dd7abac17df228b1cbb64bf4042ca1bc  fineract-replay-unified  GET /fineract-provider/api/v1/runreports/{reportName}  2209         -            1
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T12:56:59.552+08:00 --until 2026-08-19T12:57:12.240+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T12:56:59.552+08:00                                                                                           
end     2026-08-19T12:57:12.240+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  1       1        1        1       2026-08-19T12:56:59.552+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T12:56:59.552+08:00  1      true
```

### 完整 Trace

#### 代表请求 `dd7abac17df228b1cbb64bf4042ca1bc`

```powershell
python telemetry_api_client.py trace dd7abac17df228b1cbb64bf4042ca1bc --api-url http://1.14.96.57:8787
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
2026-08-19T12:57:08.299+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/runreports/{reportName}  2209.35      GFMrMuxo1wA=  -             
2026-08-19T12:57:08.324+08:00  fineract-replay-unified  SELECT fineract_tenants                                0.393698     6J0kXHOUPwg=  GFMrMuxo1wA=  
2026-08-19T12:57:08.326+08:00  fineract-replay-unified  SELECT fineract_tenants                                7.96121      rjMk6JoGXoc=  GFMrMuxo1wA=  
2026-08-19T12:57:08.336+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName            5.71326      9R5Y6eaNb6o=  GFMrMuxo1wA=  
2026-08-19T12:57:08.337+08:00  fineract-replay-unified  SELECT fineract_default                                0.687291     0+lG7SSeYOM=  9R5Y6eaNb6o=  
2026-08-19T12:57:08.338+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                2.21976      LnIIGf6+pXA=  9R5Y6eaNb6o=  
2026-08-19T12:57:08.343+08:00  fineract-replay-unified  SELECT fineract_default                                1.35697      BoXxt5z01r0=  3YzhdFv3WSc=  
2026-08-19T12:57:08.343+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled   9.93921      3YzhdFv3WSc=  GFMrMuxo1wA=  
2026-08-19T12:57:08.348+08:00  fineract-replay-unified  SELECT fineract_default                                2.08595      qhe97qnoT6A=  3YzhdFv3WSc=  
2026-08-19T12:57:08.354+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications    2.34097      Bg1wn3PKYgw=  GFMrMuxo1wA=  
2026-08-19T12:57:08.356+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper            0.432783     9VKheuOlTOA=  Bg1wn3PKYgw=  
2026-08-19T12:57:08.679+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName            3.35334      eHHy0GnlRRw=  GFMrMuxo1wA=  
2026-08-19T12:57:08.680+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                0.646774     2vNVOD5QgXo=  eHHy0GnlRRw=  
2026-08-19T12:57:09.015+08:00  fineract-replay-unified  SELECT fineract_default                                1.31246      gRjNCSPB/2w=  GFMrMuxo1wA=  
2026-08-19T12:57:09.316+08:00  fineract-replay-unified  SELECT fineract_default                                12.0048      zpch0oXF3y8=  GFMrMuxo1wA=  
2026-08-19T12:57:09.356+08:00  fineract-replay-unified  SELECT fineract_default                                16.1974      8OkbR6i7nZA=  GFMrMuxo1wA=  
2026-08-19T12:57:09.412+08:00  fineract-replay-unified  SELECT fineract_default                                0.922532     03+G4PjtDlQ=  GFMrMuxo1wA=  
2026-08-19T12:57:09.436+08:00  fineract-replay-unified  SELECT fineract_default                                1.54327      8JT68Xh7sFE=  GFMrMuxo1wA=  
2026-08-19T12:57:09.441+08:00  fineract-replay-unified  SELECT fineract_default                                4.38393      HrV95uJnzUY=  GFMrMuxo1wA=  
2026-08-19T12:57:09.511+08:00  fineract-replay-unified  SELECT fineract_default                                740.507      en+0+ASXoXs=  GFMrMuxo1wA=
```

### 报表 SQL 计划证据

```text
Unique  (cost=125429.19..363206.12 rows=2884 width=936) (actual time=646.842..646.897 rows=2.00 loops=1)
  Buffers: shared hit=4094, temp read=1436 written=1442
  ->  Incremental Sort  (cost=125429.19..362629.22 rows=28845 width=936) (actual time=646.841..646.892 rows=2.00 loops=1)
        Sort Key: loan.pname, loan.gl_code, loan.glname, (COALESCE((SubPlan 1), 'self'::character varying)), loan.openingbalance, ((loan.debitamount * '1'::numeric)), ((loan.creditamount * '-1'::numeric)), (((loan.openingbalance + loan.debitamount) - loan.creditamount))
        Presorted Key: loan.pname, loan.gl_code, loan.glname
        Full-sort Groups: 1  Sort Method: quicksort  Average Memory: 25kB  Peak Memory: 25kB
        Buffers: shared hit=4094, temp read=1436 written=1442
        ->  Subquery Scan on loan  (cost=125347.06..361731.83 rows=28845 width=936) (actual time=646.733..646.789 rows=2.00 loops=1)
              Buffers: shared hit=4091, temp read=1436 written=1442
              ->  Unique  (cost=125347.06..125923.96 rows=28845 width=848) (actual time=646.706..646.760 rows=2.00 loops=1)
                    Buffers: shared hit=4087, temp read=1436 written=1442
                    ->  Sort  (cost=125347.06..125419.17 rows=28845 width=848) (actual time=646.706..646.755 rows=2.00 loops=1)
                          Sort Key: (COALESCE(g.pname, lp_1.name)), (COALESCE(g.gl_code, acc_gl_account_1.gl_code)), (COALESCE(g.glname, acc_gl_account_1.name)), (COALESCE((CASE WHEN (aw.owner_id IS NULL) THEN '0'::bigint ELSE aw.owner_id END), (CASE WHEN (aw_1.owner_id IS NULL) THEN '0'::bigint ELSE aw_1.owner_id END))), ((COALESCE((sum(CASE WHEN (acc_gl_journal_entry.type_enum = 2) THEN acc_gl_journal_entry.amount ELSE '0'::numeric END)), '0'::numeric) - COALESCE((sum(CASE WHEN (acc_gl_journal_entry.type_enum = 1) THEN acc_gl_journal_entry.amount ELSE '0'::numeric END)), '0'::numeric))), (COALESCE((sum(CASE WHEN (acc_gl_journal_entry_1.type_enum = 2) THEN acc_gl_journal_entry_1.amount ELSE '0'::numeric END)), '0'::numeric)), (COALESCE((sum(CASE WHEN (acc_gl_journal_entry_1.type_enum = 1) THEN acc_gl_journal_entry_1.amount ELSE '0'::numeric END)), '0'::numeric))
                          Sort Method: quicksort  Memory: 25kB
                          Buffers: shared hit=4087, temp read=1436 written=1442
                          ->  Append  (cost=40380.57..101713.22 rows=28845 width=848) (actual time=452.064..646.714 rows=2.00 loops=1)
                                Buffers: shared hit=4084, temp read=1436 written=1442
                                ->  HashAggregate  (cost=40380.57..40429.20 rows=3891 width=848) (actual time=452.063..452.099 rows=1.00 loops=1)
                                      Group Key: COALESCE(g.pname, lp_1.name), COALESCE(g.gl_code, acc_gl_account_1.gl_code), COALESCE(g.glname, acc_gl_account_1.name), COALESCE((CASE WHEN (aw.owner_id IS NULL) THEN '0'::bigint ELSE aw.owner_id END), (CASE WHEN (aw_1.owner_id IS NULL) THEN '0'::bigint ELSE aw_1.owner_id END)), (COALESCE((sum(CASE WHEN (acc_gl_journal_entry.type_enum = 2) THEN acc_gl_journal_entry.amount ELSE '0'::numeric END)), '0'::numeric) - COALESCE((sum(CASE WHEN (acc_gl_journal_entry.type_enum = 1) THEN acc_gl_journal_entry.amount ELSE '0'::numeric END)), '0'::numeric)), COALESCE((sum(CASE WHEN (acc_gl_journal_entry_1.type_enum = 2) THEN acc_gl_journal_entry_1.amount ELSE '0'::numeric END)), '0'::numeric), COALESCE((sum(CASE WHEN (acc_gl_journal_entry_1.type_enum = 1) THEN acc_gl_journal_entry_1.amount ELSE '0'::numeric END)), '0'::numeric)
                                      Batches: 1  Memory Usage: 105kB
                                      Buffers: shared hit=2042, temp read=718 written=721
                                      ->  Merge Left Join  (cost=37463.49..40312.47 rows=3891 width=848) (actual time=450.638..452.075 rows=1.00 loops=1)
                                            Merge Cond: (((g.gl_code)::text = (acc_gl_account_1.gl_code)::text) AND ((g.pname)::text = (lp_1.name)::text))
                                            Join Filter: ((CASE WHEN (aw.owner_id IS NULL) THEN '0'::bigint ELSE aw.owner_id END) = (CASE WHEN (aw_1.owner_id IS NULL) THEN '0'::bigint ELSE aw_1.owner_id END))
                                            Filter: (((((COALESCE((sum(CASE WHEN (acc_gl_journal_entry.type_enum = 2) THEN acc_gl_journal_entry.amount ELSE '0'::numeric END)), '0'::numeric) - COALESCE((sum(CASE WHEN (acc_gl_journal_entry.type_enum = 1) THEN acc_gl_journal_entry.amount ELSE '0'::numeric END)), '0'::numeric)) + COALESCE((sum(CASE WHEN (acc_gl_journal_entry_1.type_enum = 2) THEN acc_gl_journal_entry_1.amount ELSE '0'::numeric END)), '0'::numeric)) - COALESCE((sum(CASE WHEN (acc_gl_journal_entry_1.type_enum = 1) THEN acc_gl_journal_entry_1.amount ELSE '0'::numeric END)), '0'::numeric)) <> '0'::numeric) OR ((COALESCE((sum(CASE WHEN (acc_gl_journal_entry_1.type_enum = 2) THEN acc_gl_journal_entry_1.amount ELSE '0'::numeric END)), '0'::numeric) * '1'::numeric) <> '0'::numeric) OR ((COALESCE((sum(CASE WHEN (acc_gl_journal_entry_1.type_enum = 1) THEN acc_gl_journal_entry_1.amount ELSE '0'::numeric END)), '0'::numeric) * '-1'::numeric) <> '0'::numeric))
                                            Rows Removed by Filter: 2640
                                            Buffers: shared hit=2042, temp read=718 written=721
                                            ->  Merge Left Join  (cost=19438.57..20807.03 rows=3891 width=669) (actual time=391.029..391.654 rows=2641.00 loops=1)
                                                  Merge Cond: (((g.gl_code)::text = (acc_gl_account.gl_code)::text) AND ((g.pname)::text = (lp.name)::text))
                                                  Buffers: shared hit=1045, temp read=469 written=471
                                                  ->  Sort  (cost=1520.55..1530.27 rows=3891 width=597) (actual time=323.668..323.931 rows=2641.00 loops=1)
                                                        Sort Key: g.gl_code, g.pname
                                                        Sort Method: quicksort  Memory: 404kB
                                                        Buffers: shared hit=48
                                                        ->  Subquery Scan on g  (cost=171.21..249.03 rows=3891 width=597) (actual time=310.776..311.614 rows=2641.00 loops=1)
                                                              Buffers: shared hit=48
                                                              ->  HashAggregate  (cost=171.21..210.12 rows=3891 width=605) (actual time=310.773..311.200 rows=2641.00 loops=1)
                                                                    Group Key: ag.gl_code, ag.id, pl.name, ag.name
                                                                    Batches: 1  Memory Usage: 481kB
                                                                    Buffers: shared hit=48
                                                                    ->  Hash Join  (cost=28.27..132.30 rows=3891 width=605) (actual time=286.445..309.220 rows=3891.00 loops=1)
                                                                          Hash Cond: (am.product_id = pl.id)
                                                                          Buffers: shared hit=48
                                                                          ->  Hash Join  (cost=11.35..104.92 rows=3891 width=542) (actual time=274.827..296.938 rows=3891.00 loops=1)
                                                                                Hash Cond: (am.gl_account_id = ag.id)
                                                                                Buffers: shared hit=35
                                                                                ->  Seq Scan on acc_product_mapping am  (cost=0.00..82.64 rows=3891 width=16) (actual time=274.738..296.044 rows=3891.00 loops=1)
                                                                                      Filter: (product_type = 1)
                                                                                      Buffers: shared hit=34
                                                                                ->  Hash  (cost=10.60..10.60 rows=60 width=534) (actual time=0.059..0.060 rows=24.00 loops=1)
                                                                                      Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                                                                      Buffers: shared hit=1
                                                                                      ->  Seq Scan on acc_gl_account ag  (cost=0.00..10.60 rows=60 width=534) (actual time=0.037..0.040 rows=24.00 loops=1)
                                                                                            Buffers: shared hit=1
                                                                          ->  Hash  (cost=14.74..14.74 rows=174 width=79) (actual time=11.586..11.587 rows=177.00 loops=1)
                                                                                Buckets: 1024  Batches: 1  Memory Usage: 29kB
                                                                                Buffers: shared hit=13
                                                                                ->  Seq Scan on m_product_loan pl  (cost=0.00..14.74 rows=174 width=79) (actual time=0.011..11.534 rows=177.00 loops=1)
                                                                                      Buffers: shared hit=13
                                                  ->  Materialize  (cost=17918.03..19107.71 rows=25046 width=251) (actual time=67.328..67.336 rows=1.00 loops=1)
                                                        Storage: Memory  Maximum Storage: 17kB
                                                        Buffers: shared hit=997, temp read=469 written=471
                                                        ->  GroupAggregate  (cost=17918.03..18794.64 rows=25046 width=669) (actual time=67.318..67.326 rows=1.00 loops=1)
                                                              Group Key: acc_gl_account.gl_code, lp.name, (CASE WHEN (aw.owner_id IS NULL) THEN '0'::bigint ELSE aw.owner_id END)
                                                              Buffers: shared hit=997, temp read=469 written=471
                                                              ->  Sort  (cost=17918.03..17980.64 rows=25046 width=612) (actual time=52.783..59.511 rows=25000.00 loops=1)
                                                                    Sort Key: acc_gl_account.gl_code, lp.name, (CASE WHEN (aw.owner_id IS NULL) THEN '0'::bigint ELSE aw.owner_id END)
                                                                    Sort Method: external merge  Disk: 3752kB
                                                                    Buffers: shared hit=997, temp read=469 written=471
                                                                    ->  Hash Join  (cost=2024.09..2389.13 rows=25046 width=612) (actual time=13.332..33.728 rows=25000.00 loops=1)
                                                                          Hash Cond: (m.product_id = lp.id)
                                                                          Buffers: shared hit=997
                                                                          ->  Hash Join  (cost=2007.17..2304.87 rows=25046 width=549) (actual time=13.217..28.745 rows=25000.00 loops=1)
                                                                                Hash Cond: (acc_gl_journal_entry.entity_id = m.id)
                                                                                Buffers: shared hit=984
                                                                                ->  Hash Join  (cost=2006.13..2098.76 rows=25046 width=549) (actual time=13.187..24.335 rows=25000.00 loops=1)
                                                                                      Hash Cond: (acc_gl_journal_entry.account_id = acc_gl_account.id)
                                                                                      Buffers: shared hit=983
                                                                                      ->  Hash Right Join  (cost=1994.78..2017.02 rows=25046 width=31) (actual time=13.150..19.615 rows=25000.00 loops=1)
                                                                                            Hash Cond: (aw.journal_entry_id = acc_gl_journal_entry.id)
                                                                                            Buffers: shared hit=982
                                                                                            ->  Seq Scan on m_external_asset_owner_journal_entry_mapping aw  (cost=0.00..19.70 rows=970 width=16) (actual time=0.017..0.017 rows=0.00 loops=1)
                                                                                            ->  Hash  (cost=1681.70..1681.70 rows=25046 width=31) (actual time=13.090..13.091 rows=25000.00 loops=1)
                                                                                                  Buckets: 32768  Batches: 1  Memory Usage: 1819kB
                                                                                                  Buffers: shared hit=982
                                                                                                  ->  Bitmap Heap Scan on acc_gl_journal_entry  (cost=282.40..1681.70 rows=25046 width=31) (actual time=0.836..9.036 rows=25000.00 loops=1)
                                                                                                        Recheck Cond: (submitted_on_date < '2022-07-01'::date)
                                                                                                        Filter: ((NOT manual_entry) AND (entity_type_enum = 1) AND (office_id = 1))
                                                                                                        Heap Blocks: exact=961
                                                                                                        Buffers: shared hit=982
                                                                                                        ->  Bitmap Index Scan on "FK_acc_gl_journal_entry_submitted_on_date"  (cost=0.00..276.14 rows=25046 width=0) (actual time=0.706..0.706 rows=25000.00 loops=1)
                                                                                                              Index Cond: (submitted_on_date < '2022-07-01'::date)
                                                                                                              Index Searches: 1
                                                                                                              Buffers: shared hit=21
                                                                                      ->  Hash  (cost=10.60..10.60 rows=60 width=534) (actual time=0.025..0.025 rows=24.00 loops=1)
                                                                                            Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                                                                            Buffers: shared hit=1
                                                                                            ->  Seq Scan on acc_gl_account  (cost=0.00..10.60 rows=60 width=534) (actual time=0.012..0.016 rows=24.00 loops=1)
                                                                                                  Buffers: shared hit=1
                                                                                ->  Hash  (cost=1.02..1.02 rows=2 width=16) (actual time=0.015..0.016 rows=2.00 loops=1)
                                                                                      Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                                                                      Buffers: shared hit=1
                                                                                      ->  Seq Scan on m_loan m  (cost=0.00..1.02 rows=2 width=16) (actual time=0.010..0.011 rows=2.00 loops=1)
                                                                                            Buffers: shared hit=1
                                                                          ->  Hash  (cost=14.74..14.74 rows=174 width=79) (actual time=0.103..0.104 rows=177.00 loops=1)
                                                                                Buckets: 1024  Batches: 1  Memory Usage: 29kB
                                                                                Buffers: shared hit=13
                                                                                ->  Seq Scan on m_product_loan lp  (cost=0.00..14.74 rows=174 width=79) (actual time=0.026..0.072 rows=177.00 loops=1)
                                                                                      Buffers: shared hit=13
                                            ->  Materialize  (cost=18024.91..19272.61 rows=24954 width=669) (actual time=59.417..59.435 rows=1.00 loops=1)
                                                  Storage: Memory  Maximum Storage: 17kB
                                                  Buffers: shared hit=997, temp read=249 written=250
                                                  ->  GroupAggregate  (cost=18024.91..18960.69 rows=24954 width=677) (actual time=59.411..59.429 rows=1.00 loops=1)
                                                        Group Key: acc_gl_account_1.gl_code, lp_1.name, acc_gl_journal_entry_1.account_id, (CASE WHEN (aw_1.owner_id IS NULL) THEN '0'::bigint ELSE aw_1.owner_id END)
                                                        Buffers: shared hit=997, temp read=249 written=250
                                                        ->  Sort  (cost=18024.91..18087.30 rows=24954 width=620) (actual time=47.575..53.037 rows=25000.00 loops=1)
                                                              Sort Key: acc_gl_account_1.gl_code, lp_1.name, acc_gl_journal_entry_1.account_id, (CASE WHEN (aw_1.owner_id IS NULL) THEN '0'::bigint ELSE aw_1.owner_id END)
                                                              Sort Method: external merge  Disk: 1992kB
                                                              Buffers: shared hit=997, temp read=249 written=250
                                                              ->  Hash Join  (cost=2020.61..2384.40 rows=24954 width=620) (actual time=16.332..34.334 rows=25000.00 loops=1)
                                                                    Hash Cond: (m_1.product_id = lp_1.id)
                                                                    Buffers: shared hit=997
                                                                    ->  Hash Join  (cost=2003.70..2300.39 rows=24954 width=557) (actual time=16.219..29.925 rows=25000.00 loops=1)
                                                                          Hash Cond: (acc_gl_journal_entry_1.entity_id = m_1.id)
                                                                          Buffers: shared hit=984
                                                                          ->  Hash Join  (cost=2002.65..2095.03 rows=24954 width=557) (actual time=16.192..25.160 rows=25000.00 loops=1)
                                                                                Hash Cond: (acc_gl_journal_entry_1.account_id = acc_gl_account_1.id)
                                                                                Buffers: shared hit=983
                                                                                ->  Hash Right Join  (cost=1991.30..2013.55 rows=24954 width=31) (actual time=16.158..20.675 rows=25000.00 loops=1)
                                                                                      Hash Cond: (aw_1.journal_entry_id = acc_gl_journal_entry_1.id)
                                                                                      Buffers: shared hit=982
                                                                                      ->  Seq Scan on m_external_asset_owner_journal_entry_mapping aw_1  (cost=0.00..19.70 rows=970 width=16) (actual time=0.009..0.009 rows=0.00 loops=1)
                                                                                      ->  Hash  (cost=1679.38..1679.38 rows=24954 width=31) (actual time=16.105..16.106 rows=25000.00 loops=1)
                                                                                            Buckets: 32768  Batches: 1  Memory Usage: 1819kB
                                                                                            Buffers: shared hit=982
                                                                                            ->  Bitmap Heap Scan on acc_gl_journal_entry acc_gl_journal_entry_1  (cost=281.68..1679.38 rows=24954 width=31) (actual time=0.943..10.033 rows=25000.00 loops=1)
                                                                                                  Recheck Cond: (submitted_on_date = '2022-07-01'::date)
                                                                                                  Filter: ((NOT manual_entry) AND (entity_type_enum = 1) AND (office_id = 1))
                                                                                                  Heap Blocks: exact=961
                                                                                                  Buffers: shared hit=982
                                                                                                  ->  Bitmap Index Scan on "FK_acc_gl_journal_entry_submitted_on_date"  (cost=0.00..275.44 rows=24954 width=0) (actual time=0.795..0.796 rows=25000.00 loops=1)
                                                                                                        Index Cond: (submitted_on_date = '2022-07-01'::date)
                                                                                                        Index Searches: 1
                                                                                                        Buffers: shared hit=21
                                                                                ->  Hash  (cost=10.60..10.60 rows=60 width=534) (actual time=0.019..0.020 rows=24.00 loops=1)
                                                                                      Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                                                                      Buffers: shared hit=1
                                                                                      ->  Seq Scan on acc_gl_account acc_gl_account_1  (cost=0.00..10.60 rows=60 width=534) (actual time=0.010..0.012 rows=24.00 loops=1)
                                                                                            Buffers: shared hit=1
                                                                          ->  Hash  (cost=1.02..1.02 rows=2 width=16) (actual time=0.014..0.014 rows=2.00 loops=1)
                                                                                Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                                                                Buffers: shared hit=1
                                                                                ->  Seq Scan on m_loan m_1  (cost=0.00..1.02 rows=2 width=16) (actual time=0.010..0.010 rows=2.00 loops=1)
                                                                                      Buffers: shared hit=1
                                                                    ->  Hash  (cost=14.74..14.74 rows=174 width=79) (actual time=0.099..0.100 rows=177.00 loops=1)
                                                                          Buckets: 1024  Batches: 1  Memory Usage: 29kB
                                                                          Buffers: shared hit=13
                                                                          ->  Seq Scan on m_product_loan lp_1  (cost=0.00..14.74 rows=174 width=79) (actual time=0.022..0.066 rows=177.00 loops=1)
                                                                                Buffers: shared hit=13
                                ->  Unique  (cost=60640.71..61139.79 rows=24954 width=848) (actual time=194.594..194.611 rows=1.00 loops=1)
                                      Buffers: shared hit=2042, temp read=718 written=721
                                      ->  Sort  (cost=60640.71..60703.09 rows=24954 width=848) (actual time=194.593..194.609 rows=1.00 loops=1)
                                            Sort Key: (COALESCE(g_1.pname, lp_2.name)), (COALESCE(g_1.gl_code, acc_gl_account_2.gl_code)), (COALESCE(g_1.glname, acc_gl_account_2.name)), (COALESCE((CASE WHEN (aw_3.owner_id IS NULL) THEN '0'::bigint ELSE aw_3.owner_id END), (CASE WHEN (aw_2.owner_id IS NULL) THEN '0'::bigint ELSE aw_2.owner_id END))), ((COALESCE((sum(CASE WHEN (acc_gl_journal_entry_3.type_enum = 2) THEN acc_gl_journal_entry_3.amount ELSE '0'::numeric END)), '0'::numeric) - COALESCE((sum(CASE WHEN (acc_gl_journal_entry_3.type_enum = 1) THEN acc_gl_journal_entry_3.amount ELSE '0'::numeric END)), '0'::numeric))), (COALESCE((sum(CASE WHEN (acc_gl_journal_entry_2.type_enum = 2) THEN acc_gl_journal_entry_2.amount ELSE '0'::numeric END)), '0'::numeric)), (COALESCE((sum(CASE WHEN (acc_gl_journal_entry_2.type_enum = 1) THEN acc_gl_journal_entry_2.amount ELSE '0'::numeric END)), '0'::numeric))
                                            Sort Method: quicksort  Memory: 25kB
                                            Buffers: shared hit=2042, temp read=718 written=721
                                            ->  Merge Left Join  (cost=37463.49..40219.20 rows=24954 width=848) (actual time=194.579..194.595 rows=1.00 loops=1)
                                                  Merge Cond: (((acc_gl_account_2.gl_code)::text = (g_1.gl_code)::text) AND ((lp_2.name)::text = (g_1.pname)::text))
                                                  Join Filter: ((CASE WHEN (aw_3.owner_id IS NULL) THEN '0'::bigint ELSE aw_3.owner_id END) = (CASE WHEN (aw_2.owner_id IS NULL) THEN '0'::bigint ELSE aw_2.owner_id END))
                                                  Filter: (((((COALESCE((sum(CASE WHEN (acc_gl_journal_entry_3.type_enum = 2) THEN acc_gl_journal_entry_3.amount ELSE '0'::numeric END)), '0'::numeric) - COALESCE((sum(CASE WHEN (acc_gl_journal_entry_3.type_enum = 1) THEN acc_gl_journal_entry_3.amount ELSE '0'::numeric END)), '0'::numeric)) + COALESCE((sum(CASE WHEN (acc_gl_journal_entry_2.type_enum = 2) THEN acc_gl_journal_entry_2.amount ELSE '0'::numeric END)), '0'::numeric)) - COALESCE((sum(CASE WHEN (acc_gl_journal_entry_2.type_enum = 1) THEN acc_gl_journal_entry_2.amount ELSE '0'::numeric END)), '0'::numeric)) <> '0'::numeric) OR ((COALESCE((sum(CASE WHEN (acc_gl_journal_entry_2.type_enum = 2) THEN acc_gl_journal_entry_2.amount ELSE '0'::numeric END)), '0'::numeric) * '1'::numeric) <> '0'::numeric) OR ((COALESCE((sum(CASE WHEN (acc_gl_journal_entry_2.type_enum = 1) THEN acc_gl_journal_entry_2.amount ELSE '0'::numeric END)), '0'::numeric) * '-1'::numeric) <> '0'::numeric))
                                                  Buffers: shared hit=2042, temp read=718 written=721
                                                  ->  GroupAggregate  (cost=18024.91..18960.69 rows=24954 width=677) (actual time=67.188..67.195 rows=1.00 loops=1)
                                                        Group Key: acc_gl_account_2.gl_code, lp_2.name, acc_gl_journal_entry_2.account_id, (CASE WHEN (aw_2.owner_id IS NULL) THEN '0'::bigint ELSE aw_2.owner_id END)
                                                        Buffers: shared hit=997, temp read=249 written=250
                                                        ->  Sort  (cost=18024.91..18087.30 rows=24954 width=620) (actual time=49.565..56.777 rows=25000.00 loops=1)
                                                              Sort Key: acc_gl_account_2.gl_code, lp_2.name, acc_gl_journal_entry_2.account_id, (CASE WHEN (aw_2.owner_id IS NULL) THEN '0'::bigint ELSE aw_2.owner_id END)
                                                              Sort Method: external merge  Disk: 1992kB
                                                              Buffers: shared hit=997, temp read=249 written=250
                                                              ->  Hash Join  (cost=2020.61..2384.40 rows=24954 width=620) (actual time=14.679..34.240 rows=25000.00 loops=1)
                                                                    Hash Cond: (m_2.product_id = lp_2.id)
                                                                    Buffers: shared hit=997
                                                                    ->  Hash Join  (cost=2003.70..2300.39 rows=24954 width=557) (actual time=14.569..29.818 rows=25000.00 loops=1)
                                                                          Hash Cond: (acc_gl_journal_entry_2.entity_id = m_2.id)
                                                                          Buffers: shared hit=984
                                                                          ->  Hash Join  (cost=2002.65..2095.03 rows=24954 width=557) (actual time=14.546..24.483 rows=25000.00 loops=1)
                                                                                Hash Cond: (acc_gl_journal_entry_2.account_id = acc_gl_account_2.id)
                                                                                Buffers: shared hit=983
                                                                                ->  Hash Right Join  (cost=1991.30..2013.55 rows=24954 width=31) (actual time=14.513..19.471 rows=25000.00 loops=1)
                                                                                      Hash Cond: (aw_2.journal_entry_id = acc_gl_journal_entry_2.id)
                                                                                      Buffers: shared hit=982
                                                                                      ->  Seq Scan on m_external_asset_owner_journal_entry_mapping aw_2  (cost=0.00..19.70 rows=970 width=16) (actual time=0.007..0.007 rows=0.00 loops=1)
                                                                                      ->  Hash  (cost=1679.38..1679.38 rows=24954 width=31) (actual time=14.348..14.349 rows=25000.00 loops=1)
                                                                                            Buckets: 32768  Batches: 1  Memory Usage: 1819kB
                                                                                            Buffers: shared hit=982
                                                                                            ->  Bitmap Heap Scan on acc_gl_journal_entry acc_gl_journal_entry_2  (cost=281.68..1679.38 rows=24954 width=31) (actual time=0.763..8.097 rows=25000.00 loops=1)
                                                                                                  Recheck Cond: (submitted_on_date = '2022-07-01'::date)
                                                                                                  Filter: ((NOT manual_entry) AND (entity_type_enum = 1) AND (office_id = 1))
                                                                                                  Heap Blocks: exact=961
                                                                                                  Buffers: shared hit=982
                                                                                                  ->  Bitmap Index Scan on "FK_acc_gl_journal_entry_submitted_on_date"  (cost=0.00..275.44 rows=24954 width=0) (actual time=0.642..0.642 rows=25000.00 loops=1)
                                                                                                        Index Cond: (submitted_on_date = '2022-07-01'::date)
                                                                                                        Index Searches: 1
                                                                                                        Buffers: shared hit=21
                                                                                ->  Hash  (cost=10.60..10.60 rows=60 width=534) (actual time=0.018..0.018 rows=24.00 loops=1)
                                                                                      Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                                                                      Buffers: shared hit=1
                                                                                      ->  Seq Scan on acc_gl_account acc_gl_account_2  (cost=0.00..10.60 rows=60 width=534) (actual time=0.009..0.011 rows=24.00 loops=1)
                                                                                            Buffers: shared hit=1
                                                                          ->  Hash  (cost=1.02..1.02 rows=2 width=16) (actual time=0.011..0.012 rows=2.00 loops=1)
                                                                                Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                                                                Buffers: shared hit=1
                                                                                ->  Seq Scan on m_loan m_2  (cost=0.00..1.02 rows=2 width=16) (actual time=0.008..0.008 rows=2.00 loops=1)
                                                                                      Buffers: shared hit=1
                                                                    ->  Hash  (cost=14.74..14.74 rows=174 width=79) (actual time=0.097..0.098 rows=177.00 loops=1)
                                                                          Buckets: 1024  Batches: 1  Memory Usage: 29kB
                                                                          Buffers: shared hit=13
                                                                          ->  Seq Scan on m_product_loan lp_2  (cost=0.00..14.74 rows=174 width=79) (actual time=0.026..0.066 rows=177.00 loops=1)
                                                                                Buffers: shared hit=13
                                                  ->  Materialize  (cost=19438.57..20760.23 rows=2436 width=669) (actual time=127.365..127.375 rows=1.00 loops=1)
                                                        Storage: Memory  Maximum Storage: 17kB
                                                        Buffers: shared hit=1045, temp read=469 written=471
                                                        ->  Merge Join  (cost=19438.57..20754.14 rows=2436 width=669) (actual time=127.360..127.369 rows=1.00 loops=1)
                                                              Merge Cond: (((acc_gl_account_3.gl_code)::text = (g_1.gl_code)::text) AND ((lp_3.name)::text = (g_1.pname)::text))
                                                              Buffers: shared hit=1045, temp read=469 written=471
                                                              ->  GroupAggregate  (cost=17918.03..18794.64 rows=25046 width=669) (actual time=111.548..111.554 rows=1.00 loops=1)
                                                                    Group Key: acc_gl_account_3.gl_code, lp_3.name, (CASE WHEN (aw_3.owner_id IS NULL) THEN '0'::bigint ELSE aw_3.owner_id END)
                                                                    Buffers: shared hit=997, temp read=469 written=471
                                                                    ->  Sort  (cost=17918.03..17980.64 rows=25046 width=612) (actual time=92.842..102.015 rows=25000.00 loops=1)
                                                                          Sort Key: acc_gl_account_3.gl_code, lp_3.name, (CASE WHEN (aw_3.owner_id IS NULL) THEN '0'::bigint ELSE aw_3.owner_id END)
                                                                          Sort Method: external merge  Disk: 3752kB
                                                                          Buffers: shared hit=997, temp read=469 written=471
                                                                          ->  Hash Join  (cost=2024.09..2389.13 rows=25046 width=612) (actual time=17.190..59.374 rows=25000.00 loops=1)
                                                                                Hash Cond: (m_3.product_id = lp_3.id)
                                                                                Buffers: shared hit=997
                                                                                ->  Hash Join  (cost=2007.17..2304.87 rows=25046 width=549) (actual time=17.080..52.167 rows=25000.00 loops=1)
                                                                                      Hash Cond: (acc_gl_journal_entry_3.entity_id = m_3.id)
                                                                                      Buffers: shared hit=984
                                                                                      ->  Hash Join  (cost=2006.13..2098.76 rows=25046 width=549) (actual time=17.017..34.335 rows=25000.00 loops=1)
                                                                                            Hash Cond: (acc_gl_journal_entry_3.account_id = acc_gl_account_3.id)
                                                                                            Buffers: shared hit=983
                                                                                            ->  Hash Right Join  (cost=1994.78..2017.02 rows=25046 width=31) (actual time=16.984..22.743 rows=25000.00 loops=1)
                                                                                                  Hash Cond: (aw_3.journal_entry_id = acc_gl_journal_entry_3.id)
                                                                                                  Buffers: shared hit=982
                                                                                                  ->  Seq Scan on m_external_asset_owner_journal_entry_mapping aw_3  (cost=0.00..19.70 rows=970 width=16) (actual time=0.012..0.013 rows=0.00 loops=1)
                                                                                                  ->  Hash  (cost=1681.70..1681.70 rows=25046 width=31) (actual time=16.781..16.782 rows=25000.00 loops=1)
                                                                                                        Buckets: 32768  Batches: 1  Memory Usage: 1819kB
                                                                                                        Buffers: shared hit=982
                                                                                                        ->  Bitmap Heap Scan on acc_gl_journal_entry acc_gl_journal_entry_3  (cost=282.40..1681.70 rows=25046 width=31) (actual time=1.045..10.645 rows=25000.00 loops=1)
                                                                                                              Recheck Cond: (submitted_on_date < '2022-07-01'::date)
                                                                                                              Filter: ((NOT manual_entry) AND (entity_type_enum = 1) AND (office_id = 1))
                                                                                                              Heap Blocks: exact=961
                                                                                                              Buffers: shared hit=982
                                                                                                              ->  Bitmap Index Scan on "FK_acc_gl_journal_entry_submitted_on_date"  (cost=0.00..276.14 rows=25046 width=0) (actual time=0.885..0.885 rows=25000.00 loops=1)
                                                                                                                    Index Cond: (submitted_on_date < '2022-07-01'::date)
                                                                                                                    Index Searches: 1
                                                                                                                    Buffers: shared hit=21
                                                                                            ->  Hash  (cost=10.60..10.60 rows=60 width=534) (actual time=0.016..0.017 rows=24.00 loops=1)
                                                                                                  Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                                                                                  Buffers: shared hit=1
                                                                                                  ->  Seq Scan on acc_gl_account acc_gl_account_3  (cost=0.00..10.60 rows=60 width=534) (actual time=0.007..0.009 rows=24.00 loops=1)
                                                                                                        Buffers: shared hit=1
                                                                                      ->  Hash  (cost=1.02..1.02 rows=2 width=16) (actual time=0.052..0.052 rows=2.00 loops=1)
                                                                                            Buckets: 1024  Batches: 1  Memory Usage: 9kB
                                                                                            Buffers: shared hit=1
                                                                                            ->  Seq Scan on m_loan m_3  (cost=0.00..1.02 rows=2 width=16) (actual time=0.014..0.014 rows=2.00 loops=1)
                                                                                                  Buffers: shared hit=1
                                                                                ->  Hash  (cost=14.74..14.74 rows=174 width=79) (actual time=0.097..0.098 rows=177.00 loops=1)
                                                                                      Buckets: 1024  Batches: 1  Memory Usage: 29kB
                                                                                      Buffers: shared hit=13
                                                                                      ->  Seq Scan on m_product_loan lp_3  (cost=0.00..14.74 rows=174 width=79) (actual time=0.026..0.067 rows=177.00 loops=1)
                                                                                            Buffers: shared hit=13
                                                              ->  Materialize  (cost=1520.55..1540.00 rows=3891 width=597) (actual time=15.710..15.753 rows=210.00 loops=1)
                                                                    Storage: Memory  Maximum Storage: 17kB
                                                                    Buffers: shared hit=48
                                                                    ->  Sort  (cost=1520.55..1530.27 rows=3891 width=597) (actual time=15.703..15.716 rows=210.00 loops=1)
                                                                          Sort Key: g_1.gl_code, g_1.pname
                                                                          Sort Method: quicksort  Memory: 404kB
                                                                          Buffers: shared hit=48
                                                                          ->  Subquery Scan on g_1  (cost=171.21..249.03 rows=3891 width=597) (actual time=4.087..4.680 rows=2641.00 loops=1)
                                                                                Buffers: shared hit=48
                                                                                ->  HashAggregate  (cost=171.21..210.12 rows=3891 width=605) (actual time=4.084..4.418 rows=2641.00 loops=1)
                                                                                      Group Key: ag_1.gl_code, ag_1.id, pl_1.name, ag_1.name
                                                                                      Batches: 1  Memory Usage: 481kB
                                                                                      Buffers: shared hit=48
                                                                                      ->  Hash Join  (cost=28.27..132.30 rows=3891 width=605) (actual time=0.154..2.583 rows=3891.00 loops=1)
                                                                                            Hash Cond: (am_1.product_id = pl_1.id)
                                                                                            Buffers: shared hit=48
                                                                                            ->  Hash Join  (cost=11.35..104.92 rows=3891 width=542) (actual time=0.058..1.463 rows=3891.00 loops=1)
                                                                                                  Hash Cond: (am_1.gl_account_id = ag_1.id)
                                                                                                  Buffers: shared hit=35
                                                                                                  ->  Seq Scan on acc_product_mapping am_1  (cost=0.00..82.64 rows=3891 width=16) (actual time=0.026..0.461 rows=3891.00 loops=1)
                                                                                                        Filter: (product_type = 1)
                                                                                                        Buffers: shared hit=34
                                                                                                  ->  Hash  (cost=10.60..10.60 rows=60 width=534) (actual time=0.021..0.022 rows=24.00 loops=1)
                                                                                                        Buckets: 1024  Batches: 1  Memory Usage: 10kB
                                                                                                        Buffers: shared hit=1
                                                                                                        ->  Seq Scan on acc_gl_account ag_1  (cost=0.00..10.60 rows=60 width=534) (actual time=0.011..0.014 rows=24.00 loops=1)
                                                                                                              Buffers: shared hit=1
                                                                                            ->  Hash  (cost=14.74..14.74 rows=174 width=79) (actual time=0.083..0.083 rows=177.00 loops=1)
                                                                                                  Buckets: 1024  Batches: 1  Memory Usage: 29kB
                                                                                                  Buffers: shared hit=13
                                                                                                  ->  Seq Scan on m_product_loan pl_1  (cost=0.00..14.74 rows=174 width=79) (actual time=0.011..0.052 rows=177.00 loops=1)
                                                                                                        Buffers: shared hit=13
              SubPlan 1
                ->  Index Scan using m_external_asset_owner_pkey on m_external_asset_owner  (cost=0.15..8.17 rows=1 width=218) (actual time=0.008..0.008 rows=0.00 loops=2)
                      Index Cond: (id = loan.assetowner)
                      Index Searches: 2
                      Buffers: shared hit=4
Planning:
  Buffers: shared hit=1255 read=1
Planning Time: 38.782 ms
JIT:
  Functions: 294
  Options: Inlining false, Optimization false, Expressions true, Deforming true
  Timing: Generation 24.890 ms (Deform 9.024 ms), Inlining 0.000 ms, Optimization 33.244 ms, Emission 240.984 ms, Total 299.117 ms
Execution Time: 1290.191 ms
```

### 回放中实际观察到的现象

**Observed symptom：** 50,000 行夹具；报表 HTTP 2.266 s，Trace 2.209 s。

**Historical root cause：** 以 PR #3848 / 60b4a618a 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`报表 SQL / 顺序扫描` → `V3 时间窗口` → `replay-v3-1926-047aec5e-5d9d-4718-a737-e0683fbca17b` → `代表 Trace dd7abac17df228b1cbb64bf4042ca1bc` → `历史 PR PR #3848 / 60b4a618a`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.10 FINERACT-1495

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：20 个账户；批任务 1.379 s；关键外键检查 1,520 次。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T12:57:34.076+08:00` |
| 结束 | `2026-08-19T12:59:42.815+08:00` |
| Correlation ID | `replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a --since 2026-08-19T12:57:34.076+08:00 --until 2026-08-19T12:59:42.815+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                              
--------------  ---------------------------------------------------
Scope           -                                                  
Service         -                                                  
Correlation ID  replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a
Logs            102                                                
Traces          102                                                

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      9       20.9365  39.0655  20.9365  2026-08-19T12:59:34.076+08:00
container_memory       MiB          9       410.129  702.645  671.051  2026-08-19T12:59:34.076+08:00
jvm_heap               percent      4       43.2249  63.6006  57.0681  2026-08-19T12:59:34.076+08:00
database_availability  boolean      9       1        1        1        2026-08-19T12:59:34.076+08:00
database_connections   connections  9       8        12       12       2026-08-19T12:59:34.076+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T12:59:39.915+08:00  INFO   -         2026-08-19 04:59:39.915 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:39.407+08:00  INFO   -         2026-08-19 04:59:39.402 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:39.186+08:00  INFO   -         2026-08-19 04:59:39.183 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:39.039+08:00  INFO   -         2026-08-19 04:59:39.039 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:38.812+08:00  INFO   -         2026-08-19 04:59:38.811 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:38.605+08:00  INFO   -         2026-08-19 04:59:38.604 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:38.391+08:00  INFO   -         2026-08-19 04:59:38.391 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:38.252+08:00  INFO   -         2026-08-19 04:59:38.252 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:38.030+08:00  INFO   -         2026-08-19 04:59:38.030 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:37.863+08:00  INFO   -         2026-08-19 04:59:37.862 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:37.693+08:00  INFO   -         2026-08-19 04:59:37.692 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:37.527+08:00  INFO   -         2026-08-19 04:59:37.527 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:37.404+08:00  INFO   -         2026-08-19 04:59:37.404 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:37.263+08:00  INFO   -         2026-08-19 04:59:37.262 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [io-8443-exec-1...
2026-08-19T12:59:37.123+08:00  INFO   -         2026-08-19 04:59:37.123 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:36.690+08:00  INFO   -         2026-08-19 04:59:36.689 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:36.403+08:00  INFO   -         2026-08-19 04:59:36.403 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:36.253+08:00  INFO   -         2026-08-19 04:59:36.252 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:35.867+08:00  INFO   -         2026-08-19 04:59:35.867 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...
2026-08-19T12:59:35.613+08:00  INFO   -         2026-08-19 04:59:35.613 - INFO 1 [replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a] [ default] --- [nio-8443-exec-...

Showing 20 of 102 logs.

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                           Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -----------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T12:59:39.904+08:00  8a72213c32ff143b6305d9737ee9a661  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/savings-interest          1856         -            1                 
2026-08-19T12:59:39.374+08:00  bdc834fa8302c8868c9654df8924e30a  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  377          -            1                 
2026-08-19T12:59:39.165+08:00  4c8a01c8072ed3150941b074042318ac  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               140          -            1                 
2026-08-19T12:59:39.024+08:00  b1b7f3a442e53ef91a0bdb492fbe4881  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               84           -            1                 
2026-08-19T12:59:38.794+08:00  ddd6fa809eeb94ceaffc39e402a7d07e  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           173          -            1                 
2026-08-19T12:59:38.593+08:00  529a0617814dbbc8b3d47d129538b67c  fineract-replay-unified  POST /fineract-provider/api/v1/clients                                   164          -            1                 
2026-08-19T12:59:38.383+08:00  2c04e1709461ec5b64c2ece58ada15f1  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  111          -            1                 
2026-08-19T12:59:38.239+08:00  05eb8b27bfa1cda6744a5df01e1a6449  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               83           -            1                 
2026-08-19T12:59:38.021+08:00  6f2d07a7bc9df8b3b52771a24b4853d6  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               147          -            1                 
2026-08-19T12:59:37.850+08:00  0a878e1604e78b8c3b7390662a79ca3e  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           112          -            1                 
2026-08-19T12:59:37.681+08:00  265c0f463543f752c6c8360746343135  fineract-replay-unified  POST /fineract-provider/api/v1/clients                                   110          -            1                 
2026-08-19T12:59:37.516+08:00  60a5faf2125975ff6e7b7c7852061555  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  105          -            1                 
2026-08-19T12:59:37.398+08:00  3820aa7df70a889c43f5395d7558aeee  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               61           -            1                 
2026-08-19T12:59:37.251+08:00  3f9d27c3e0c4c26441e21cbd3c267dd8  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               84           -            1                 
2026-08-19T12:59:37.100+08:00  2a8bbf1effaa3937ed5257823aeaa0fa  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           118          -            1                 
2026-08-19T12:59:36.669+08:00  da06750982bcf77a7dadc8c130601d70  fineract-replay-unified  POST /fineract-provider/api/v1/clients                                   394          -            1                 
2026-08-19T12:59:36.396+08:00  c336cfdf3bd1f21438fb31c9be47c04e  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  207          -            1                 
2026-08-19T12:59:36.236+08:00  8e2164679ce769f4ddf3579b0178af1a  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               101          -            1                 
2026-08-19T12:59:35.848+08:00  7e287e19ffae3c08a5b43b530c3125b6  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               360          -            1                 
2026-08-19T12:59:35.595+08:00  ae84be707f0e1186699257c56a6e2ab7  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           183          -            1                 

Showing 20 of 102 traces.
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T12:57:34.076+08:00 --until 2026-08-19T12:59:42.815+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T12:57:34.076+08:00                                                                                           
end     2026-08-19T12:59:42.815+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  9       1        1        1       2026-08-19T12:59:34.076+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T12:57:34.076+08:00  1      true 
2026-08-19T12:57:49.076+08:00  1      true 
2026-08-19T12:58:04.076+08:00  1      true 
2026-08-19T12:58:19.076+08:00  1      true 
2026-08-19T12:58:34.076+08:00  1      true 
2026-08-19T12:58:49.076+08:00  1      true 
2026-08-19T12:59:04.076+08:00  1      true 
2026-08-19T12:59:19.076+08:00  1      true 
2026-08-19T12:59:34.076+08:00  1      true
```

### 完整 Trace

#### 代表请求 `8a72213c32ff143b6305d9737ee9a661`

```powershell
python telemetry_api_client.py trace 8a72213c32ff143b6305d9737ee9a661 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  1752 

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T12:59:39.904+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/savings-interest  1856.01      UGMGLDG0dIc=  -             
2026-08-19T12:59:39.908+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.624182     BkETYVa6rcY=  UGMGLDG0dIc=  
2026-08-19T12:59:39.909+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.163046     fejrtnyE8kc=  UGMGLDG0dIc=  
2026-08-19T12:59:39.909+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          1.15259      mTzgTPC/V6c=  slTtBqst53Q=  
2026-08-19T12:59:39.909+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.41494      slTtBqst53Q=  UGMGLDG0dIc=  
2026-08-19T12:59:39.911+08:00  fineract-replay-unified  SELECT fineract_default                                          1.51168      JOIANykS5kM=  RjSt5qNHH4A=  
2026-08-19T12:59:39.911+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             2.13217      RjSt5qNHH4A=  UGMGLDG0dIc=  
2026-08-19T12:59:39.913+08:00  fineract-replay-unified  SELECT fineract_default                                          0.228909     ZhPYQhqbNxE=  RjSt5qNHH4A=  
2026-08-19T12:59:40.028+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.247795     Hsb7k6by914=  f428SqNd8XU=  
2026-08-19T12:59:40.028+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.668604     f428SqNd8XU=  UGMGLDG0dIc=  
2026-08-19T12:59:40.030+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.111609     0YrBe2qLYQk=  03XagzrNy4E=  
2026-08-19T12:59:40.030+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.290917     03XagzrNy4E=  UGMGLDG0dIc=  
2026-08-19T12:59:40.034+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                        4.93773      wtZMzje5EpQ=  UGMGLDG0dIc=  
2026-08-19T12:59:40.077+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                        1.5727       /DWn6SeQ784=  uYM9WlMS+ks=  
2026-08-19T12:59:40.077+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                4.21911      uYM9WlMS+ks=  UGMGLDG0dIc=  
2026-08-19T12:59:40.079+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                 1.38915      XtcNyS/MMlE=  uYM9WlMS+ks=  
2026-08-19T12:59:40.079+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                        0.429225     g6l+TeFOos0=  0hFERzSNWfs=  
2026-08-19T12:59:40.079+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                1.69534      0hFERzSNWfs=  UGMGLDG0dIc=  
2026-08-19T12:59:40.080+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                 0.114314     efMv/SI/3Xk=  0hFERzSNWfs=  
2026-08-19T12:59:40.080+08:00  fineract-replay-unified  SELECT fineract_default.m_office                                 0.11227      pu2JY08KHwY=  0hFERzSNWfs=  

Showing 20 of 1752 spans.
```

### SQL 调用证据

```json
{
  "scenario": "FINERACT-1495",
  "phase": "regression",
  "correlation_id": "replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a",
  "started": "2026-08-19T12:57:34.540567+08:00",
  "ended": "2026-08-19T12:59:41.911614+08:00",
  "accounts": 20,
  "http_duration_ms": 1929.591,
  "server_result": {
    "durationMs": 1379,
    "batchSize": 10,
    "status": "FINISHED",
    "threadPoolSize": 2
  },
  "statements": [
    {
      "query_id": "6149180739200567209",
      "query": "INSERT INTO \"m_savings_account_transaction\" (\"amount\", \"balance_end_date_derived\", \"balance_number_of_days_derived\", \"created_by\", \"created_on_utc\", \"created_date\", \"cumulative_balance_derived\", \"transaction_date\", \"external_id\", \"is_loan_d",
      "calls": 380,
      "rows": 380,
      "total_exec_ms": "66.891",
      "mean_exec_ms": "0.176"
    },
    {
      "query_id": "4910648932442771049",
      "query": "SELECT 1 FROM ONLY \"public\".\"m_savings_account\" x WHERE \"id\" OPERATOR(pg_catalog.=) $1 FOR KEY SHARE OF x",
      "calls": 1520,
      "rows": 1520,
      "total_exec_ms": "9.061",
      "mean_exec_ms": "0.006"
    },
    {
      "query_id": "-4326993551908409837",
      "query": "UPDATE \"m_savings_account\" SET \"account_balance_derived\" = $1, \"interest_posted_till_date\" = $2, \"total_interest_posted_derived\" = $3, \"last_modified_on_utc\" = $4, \"version\" = $5 WHERE ((\"id\" = $6) AND (\"version\" = $7))",
      "calls": 20,
      "rows": 20,
      "total_exec_ms": "2.568",
      "mean_exec_ms": "0.128"
    },
    {
      "query_id": "2660141429419631261",
      "query": "SELECT \"id\", \"amount\", \"amount_outstanding_derived\", \"amount_paid_derived\", \"calculation_on_amount\", \"amount_waived_derived\", \"amount_writtenoff_derived\", \"charge_calculation_enum\", \"charge_reset_date\", \"charge_time_enum\", \"created_by\", \"cr",
      "calls": 40,
      "rows": 0,
      "total_exec_ms": "1.971",
      "mean_exec_ms": "0.049"
    },
    {
      "query_id": "-3369380060386298047",
      "query": "SELECT \"id\", \"amount\", \"balance_end_date_derived\", \"balance_number_of_days_derived\", \"created_by\", \"created_on_utc\", \"created_date\", \"cumulative_balance_derived\", \"transaction_date\", \"external_id\", \"is_loan_disbursement\", \"is_manual\", \"last",
      "calls": 40,
      "rows": 40,
      "total_exec_ms": "1.475",
      "mean_exec_ms": "0.037"
    },
    {
      "query_id": "-2292662552468773783",
      "query": "SELECT \"id\", \"deposit_type_enum\", \"account_no\", \"account_type_enum\", \"accrued_till_date\", \"activatedon_date\", \"allow_overdraft\", \"approvedon_date\", \"closedon_date\", \"created_by\", \"created_on_utc\", \"enforce_min_required_balance\", \"external_i",
      "calls": 40,
      "rows": 40,
      "total_exec_ms": "1.299",
      "mean_exec_ms": "0.032"
    },
    {
      "query_id": "7530021249212186938",
      "query": "SELECT \"id\", \"amount\", \"savings_account_charge_id\", \"savings_account_transaction_id\" FROM \"m_savings_account_charge_paid_by\" WHERE (\"savings_account_transaction_id\" = $1)",
      "calls": 40,
      "rows": 0,
      "total_exec_ms": "0.339",
      "mean_exec_ms": "0.008"
    },
    {
      "query_id": "-6239219387041743802",
      "query": "SELECT \"id\", \"amount\", \"savings_transaction_id\", \"tax_component_id\" FROM \"m_savings_account_transaction_tax_details\" WHERE (\"savings_transaction_id\" = $1)",
      "calls": 40,
      "rows": 0,
      "total_exec_ms": "0.235",
      "mean_exec_ms": "0.006"
    },
    {
      "query_id": "-5533588332038785924",
      "query": "select att.from_savings_transaction_id from m_account_transfer_transaction att inner join m_account_transfer_details atd on atd.id = att.account_transfer_details_id where atd.from_savings_account_id=$1 and att.is_reversed = $3 and atd.trans",
      "calls": 20,
      "rows": 0,
      "total_exec_ms": "0.195",
      "mean_exec_ms": "0.010"
    },
    {
      "query_id": "6932480285784118430",
      "query": "SELECT sa.id FROM m_savings_account sa\nwhere sa.id > $1 and sa.status_enum  = $2  order by sa.id limit $3",
      "calls": 2,
      "rows": 20,
      "total_exec_ms": "0.050",
      "mean_exec_ms": "0.025"
    }
  ]
}
```

### 回放中实际观察到的现象

**Observed symptom：** 20 个账户；批任务 1.379 s；关键外键检查 1,520 次。

**Historical root cause：** 以 PR #2027 / 1a9ab1960 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`储蓄计息批处理 / SQL 放大` → `V3 时间窗口` → `replay-v3-1495-36fc6056-88f4-4426-b584-ad84117fe63a` → `代表 Trace 8a72213c32ff143b6305d9737ee9a661` → `历史 PR PR #2027 / 1a9ab1960`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.11 FINERACT-1909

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：10 组对向批次产生 14 次死锁；7 组失败；单批 12.7–24.8 s。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T13:00:09.215+08:00` |
| 结束 | `2026-08-19T13:00:41.631+08:00` |
| Correlation ID | `replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36 --since 2026-08-19T13:00:09.215+08:00 --until 2026-08-19T13:00:41.631+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                              
--------------  ---------------------------------------------------
Scope           -                                                  
Service         -                                                  
Correlation ID  replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36
Logs            98                                                 
Traces          20                                                 

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      3       17.077   17.9381  17.077   2026-08-19T13:00:39.215+08:00
container_memory       MiB          3       420.805  561.703  561.703  2026-08-19T13:00:39.215+08:00
jvm_heap               percent      3       53.2754  60.1713  55.906   2026-08-19T13:00:39.215+08:00
database_availability  boolean      3       1        1        1        2026-08-19T13:00:39.215+08:00
database_connections   connections  3       11       18       18       2026-08-19T13:00:39.215+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:00:40.420+08:00  WARN   -         2026-08-19 05:00:40.414 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.417+08:00  WARN   -         2026-08-19 05:00:40.415 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.397+08:00  ERROR  -         2026-08-19 05:00:40.377 -ERROR 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.393+08:00  ERROR  -         2026-08-19 05:00:40.374 -ERROR 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.380+08:00  WARN   -         2026-08-19 05:00:40.364 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.365+08:00  WARN   -         2026-08-19 05:00:40.362 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.324+08:00  ERROR  -         2026-08-19 05:00:40.314 -ERROR 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.317+08:00  ERROR  -         2026-08-19 05:00:40.316 -ERROR 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.290+08:00  WARN   -         2026-08-19 05:00:40.265 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.274+08:00  WARN   -         2026-08-19 05:00:40.259 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...
2026-08-19T13:00:40.235+08:00  WARN   -         2026-08-19 05:00:40.228 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:40.080+08:00  ERROR  -         2026-08-19 05:00:40.071 -ERROR 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:40.057+08:00  WARN   -         2026-08-19 05:00:40.056 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:40.030+08:00  WARN   -         2026-08-19 05:00:40.016 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:39.932+08:00  ERROR  -         2026-08-19 05:00:39.913 -ERROR 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:39.911+08:00  ERROR  -         2026-08-19 05:00:39.800 -ERROR 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:39.826+08:00  WARN   -         2026-08-19 05:00:39.792 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:39.794+08:00  WARN   -         2026-08-19 05:00:39.738 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:38.733+08:00  WARN   -         2026-08-19 05:00:38.703 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [nio-8443-exec-...
2026-08-19T13:00:37.161+08:00  WARN   -         2026-08-19 05:00:37.153 - WARN 1 [replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36] [ default] --- [io-8443-exec-1...

Showing 20 of 98 logs.

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                           Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -----------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:00:16.591+08:00  bcd2d22e0681192f8abe2cc606341f0a  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   23691        -            1                 
2026-08-19T13:00:16.532+08:00  8a087c9a2788eee6fbc414195c626f2e  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   23757        -            1                 
2026-08-19T13:00:16.529+08:00  0eed5469a3ad9b9b35a4ed343c349622  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   20517        -            1                 
2026-08-19T13:00:16.505+08:00  e36d1534eafc8c6b94dfe6e468c41741  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   20700        -            1                 
2026-08-19T13:00:16.500+08:00  0d07893e63334dae9a8e179548b1fd05  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   19693        -            1                 
2026-08-19T13:00:16.469+08:00  01b57f59a7403f9c6e6b2491f9a3dfff  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   11919        -            1                 
2026-08-19T13:00:16.467+08:00  33ebbc258a0f2eddb1791ac1b496a1a3  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   23964        -            1                 
2026-08-19T13:00:16.458+08:00  62cd06bb0d8f5af8155ff9f7734b7610  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   23603        -            1                 
2026-08-19T13:00:16.446+08:00  56167f71786d348689a02a2c9570f5d8  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   20280        -            1                 
2026-08-19T13:00:16.438+08:00  72234ee5a130ca4e604ed0066f786b74  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   23994        -            1                 
2026-08-19T13:00:15.144+08:00  9023c6002337ab2ad4b6291e03b612d5  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  460          -            1                 
2026-08-19T13:00:14.802+08:00  08cb58d2750ab5b42d67ce14e9539727  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               273          -            1                 
2026-08-19T13:00:14.108+08:00  a0f448963b98ec26a56c2e7697b0a15c  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               611          -            1                 
2026-08-19T13:00:13.808+08:00  ee124782fadd2ffa26dd1ed25f9f7d4f  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           249          -            1                 
2026-08-19T13:00:13.185+08:00  1d11a86129a156244eee56c854f75fc7  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  553          -            1                 
2026-08-19T13:00:12.854+08:00  76a60b5c62c8132dc4c273c5e8d88d1b  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               269          -            1                 
2026-08-19T13:00:12.517+08:00  c780c71ec81477cb7ca887840733ae2a  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               261          -            1                 
2026-08-19T13:00:11.589+08:00  632cffd300408426456fa02996e799e4  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           843          -            1                 
2026-08-19T13:00:10.603+08:00  610a67f98f1f827654459e654d3729d8  fineract-replay-unified  POST /fineract-provider/api/v1/clients                                   935          -            1                 
2026-08-19T13:00:10.066+08:00  116bb8946c0246cc4bd90761821b731a  fineract-replay-unified  POST /fineract-provider/api/v1/savingsproducts                           446          -            1
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T13:00:09.215+08:00 --until 2026-08-19T13:00:41.631+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T13:00:09.215+08:00                                                                                           
end     2026-08-19T13:00:41.631+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  3       1        1        1       2026-08-19T13:00:39.215+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T13:00:09.215+08:00  1      true 
2026-08-19T13:00:24.215+08:00  1      true 
2026-08-19T13:00:39.215+08:00  1      true
```

### 完整 Trace

#### 代表请求 `8a087c9a2788eee6fbc414195c626f2e`

```powershell
python telemetry_api_client.py trace 8a087c9a2788eee6fbc414195c626f2e --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  506  

SPANS
Start Time                     Service                  Name                                                                    Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ----------------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T13:00:16.532+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                  23712.5      a4BlEXlBHfo=  -             
2026-08-19T13:00:16.595+08:00  fineract-replay-unified  SELECT fineract_tenants                                                 7.96614      rtbCgw0GomE=  a4BlEXlBHfo=  
2026-08-19T13:00:16.619+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             36.6051      9HRni9yJ8RI=  a4BlEXlBHfo=  
2026-08-19T13:00:16.639+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.683043     80d9nN3kscE=  9HRni9yJ8RI=  
2026-08-19T13:00:16.666+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                    41.0005      SDsxFlqfcTo=  a4BlEXlBHfo=  
2026-08-19T13:00:16.681+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.400722     GVcZBkPjwv8=  SDsxFlqfcTo=  
2026-08-19T13:00:16.694+08:00  fineract-replay-unified  SELECT fineract_default                                                 4.98227      12XqG/+sw+E=  SDsxFlqfcTo=  
2026-08-19T13:00:19.748+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             21.9422      c9oytEdEc3g=  a4BlEXlBHfo=  
2026-08-19T13:00:19.753+08:00  fineract-replay-unified  SELECT fineract_default                                                 2.79182      u+fqzrHjVQU=  c9oytEdEc3g=  
2026-08-19T13:00:19.755+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 3.02956      aaVc/f947ZQ=  c9oytEdEc3g=  
2026-08-19T13:00:20.130+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             8.45415      q4+HeJA9Kak=  a4BlEXlBHfo=  
2026-08-19T13:00:20.137+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.154169     /AU+620GcyQ=  q4+HeJA9Kak=  
2026-08-19T13:00:20.142+08:00  fineract-replay-unified  SELECT fineract_default.job                                             2.33258      oiUOzE/teUI=  a4BlEXlBHfo=  
2026-08-19T13:00:20.175+08:00  fineract-replay-unified  CommandSourceRepository.findByActionNameAndEntityNameAndIdempotencyKey  13.2251      QBG+Bl6jxhU=  a4BlEXlBHfo=  
2026-08-19T13:00:20.179+08:00  fineract-replay-unified  SELECT fineract_default.m_portfolio_command_source                      6.68832      O4dTZzAW1e4=  QBG+Bl6jxhU=  
2026-08-19T13:00:20.242+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             5.40447      d3WYw4LMilQ=  a4BlEXlBHfo=  
2026-08-19T13:00:20.245+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 2.50996      x5oZBZjME7w=  d3WYw4LMilQ=  
2026-08-19T13:00:20.248+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                       94.7356      eADAsooP654=  a4BlEXlBHfo=  
2026-08-19T13:00:20.257+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                               9.18061      ZGQsS3iYdZI=  eADAsooP654=  
2026-08-19T13:00:20.285+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                        32.9981      mc64PpFTUkU=  eADAsooP654=  

Showing 20 of 506 spans.
```

### Java 源码帧

```powershell
python telemetry_api_client.py source 8a087c9a2788eee6fbc414195c626f2e --symbol-prefix org.apache.fineract --api-url http://1.14.96.57:8787
```

实际输出（命令返回多组嵌套异常事件；以下保留首次 deadlock、事务中止事件及另一组 deadlock 的默认源码帧）：

```text
Java source frames extracted from the trace exception and filtered by symbol prefix.
Symbol prefixes: org.apache.fineract

org.springframework.orm.jpa.JpaSystemException: Exception [EclipseLink-4002] (Eclipse Persistence Services - 4.0.9.v202601021151-061974965b9a70b72fdcb96dae36a4d6ef5df9ce): org.eclipse.persistence.exceptions.DatabaseException
Internal Exception: org.postgresql.util.PSQLException: ERROR: deadlock detected
  Detail: Process 9308 waits for ExclusiveLock on tuple (1,28) of relation 18652 of database 16387; blocked by process 8678.
Process 8678 waits for ShareLock on transaction 11186; blocked by process 8677.
Process 8677 waits for ExclusiveLock on tuple (1,21) of relation 18652 of database 16387; blocked by process 8681.
Process 8681 waits for ShareLock on transaction 11188; blocked by process 9308.
  Hint: See server log for query details.
Error Code: 0
Call: UPDATE "m_savings_account" SET "total_deposits_derived" = ?, "account_balance_derived" = ?, "last_modified_on_utc" = ?, "version" = ? WHERE (("id" = ?) AND ("version" = ?))
    bind => [6 parameters bound]
Query: UpdateObjectQuery(org.apache.fineract.portfolio.savings.domain.SavingsAccount@66079e5d)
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
  Detail: Process 9308 waits for ExclusiveLock on tuple (1,28) of relation 18652 of database 16387; blocked by process 8678.
Process 8678 waits for ShareLock on transaction 11186; blocked by process 8677.
Process 8677 waits for ExclusiveLock on tuple (1,21) of relation 18652 of database 16387; blocked by process 8681.
Process 8681 waits for ShareLock on transaction 11188; blocked by process 9308.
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

org.springframework.orm.jpa.JpaSystemException: Exception [EclipseLink-4002] (Eclipse Persistence Services - 4.0.9.v202601021151-061974965b9a70b72fdcb96dae36a4d6ef5df9ce): org.eclipse.persistence.exceptions.DatabaseException
Internal Exception: org.postgresql.util.PSQLException: ERROR: deadlock detected
  Detail: Process 9308 waits for ShareLock on transaction 11203; blocked by process 8678.
Process 8678 waits for ExclusiveLock on tuple (2,2) of relation 18652 of database 16387; blocked by process 8681.
Process 8681 waits for ShareLock on transaction 11198; blocked by process 9308.
  Hint: See server log for query details.
  Where: while updating tuple (1,25) in relation "m_savings_account"
Error Code: 0
Call: UPDATE "m_savings_account" SET "last_modified_on_utc" = ?, "version" = ? WHERE (("id" = ?) AND ("version" = ?))
    bind => [4 parameters bound]
Query: UpdateObjectQuery(org.apache.fineract.portfolio.savings.domain.SavingsAccount@242f9bbc)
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
```

该结果直接给出了死锁异常、PostgreSQL 等待环、受影响的 `m_savings_account` 更新语句，以及从 `SavingsAccountDomainServiceJpa`、储蓄交易命令处理器到批处理执行器的 Java 调用链。根 batch span 即使不是 HTTP 500，子 JPA/JDBC span 仍可记录异常事件并由 `source` 提取。

### 数据库死锁证据

```json
{
  "scenario": "FINERACT-1909",
  "phase": "regression",
  "correlation_id": "replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36",
  "started": "2026-08-19T13:00:09.886914+08:00",
  "ended": "2026-08-19T13:00:40.611154+08:00",
  "accounts": [
    21,
    22
  ],
  "opposing_batches": 10,
  "successful_batches": 3,
  "failed_batches": 7,
  "deadlocks_before": 0,
  "deadlocks_after": 14,
  "deadlocks_delta": 14,
  "results": [
    {
      "status": 200,
      "duration_ms": 21365.316,
      "response": [
        {
          "requestId": 1,
          "statusCode": 409,
          "headers": [
            {
              "name": "Content-Type",
              "value": "application/json"
            }
          ],
          "body": "{\"developerMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"httpStatusCode\":\"409\",\"defaultUserMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"userMessageGlobalisationCode\":\"error.msg.platform.service.query.conflict\"}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 12708.823,
      "response": [
        {
          "requestId": 1,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":22,\"resourceId\":404,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 2,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":22,\"resourceId\":406,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 3,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":21,\"resourceId\":411,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 4,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":21,\"resourceId\":412,\"changes\":{\"paymentTypeId\":1}}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 21036.359,
      "response": [
        {
          "requestId": 1,
          "statusCode": 409,
          "headers": [
            {
              "name": "Content-Type",
              "value": "application/json"
            }
          ],
          "body": "{\"developerMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"httpStatusCode\":\"409\",\"defaultUserMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"userMessageGlobalisationCode\":\"error.msg.platform.service.query.conflict\"}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 24760.207,
      "response": [
        {
          "requestId": 1,
          "statusCode": 409,
          "headers": [
            {
              "name": "Content-Type",
              "value": "application/json"
            }
          ],
          "body": "{\"developerMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"httpStatusCode\":\"409\",\"defaultUserMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"userMessageGlobalisationCode\":\"error.msg.platform.service.query.conflict\"}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 24753.023,
      "response": [
        {
          "requestId": 1,
          "statusCode": 409,
          "headers": [
            {
              "name": "Content-Type",
              "value": "application/json"
            }
          ],
          "body": "{\"developerMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"httpStatusCode\":\"409\",\"defaultUserMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"userMessageGlobalisationCode\":\"error.msg.platform.service.query.conflict\"}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 24366.976,
      "response": [
        {
          "requestId": 1,
          "statusCode": 409,
          "headers": [
            {
              "name": "Content-Type",
              "value": "application/json"
            }
          ],
          "body": "{\"developerMessage\":\"The server is currently unable to handle the request due to concurrent modification  on lock, please try again\",\"httpStatusCode\":\"409\",\"defaultUserMessage\":\"The server is currently unable to handle the request due to concurrent modification  on lock, please try again\",\"userMessageGlobalisationCode\":\"error.msg.platform.service.lock.conflict\"}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 21500.802,
      "response": [
        {
          "requestId": 1,
          "statusCode": 409,
          "headers": [
            {
              "name": "Content-Type",
              "value": "application/json"
            }
          ],
          "body": "{\"developerMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"httpStatusCode\":\"409\",\"defaultUserMessage\":\"The server is currently unable to handle the request due to concurrent modification  on query [unknown], please try again\",\"userMessageGlobalisationCode\":\"error.msg.platform.service.query.conflict\"}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 24566.23,
      "response": [
        {
          "requestId": 3,
          "statusCode": 409,
          "headers": [
            {
              "name": "Content-Type",
              "value": "application/json"
            }
          ],
          "body": "{\"developerMessage\":\"The server is currently unable to handle the request due to concurrent modification  on lock, please try again\",\"httpStatusCode\":\"409\",\"defaultUserMessage\":\"The server is currently unable to handle the request due to concurrent modification  on lock, please try again\",\"userMessageGlobalisationCode\":\"error.msg.platform.service.lock.conflict\"}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 24523.645,
      "response": [
        {
          "requestId": 1,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":21,\"resourceId\":422,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 2,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":21,\"resourceId\":424,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 3,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":22,\"resourceId\":425,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 4,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":22,\"resourceId\":426,\"changes\":{\"paymentTypeId\":1}}"
        }
      ]
    },
    {
      "status": 200,
      "duration_ms": 20452.561,
      "response": [
        {
          "requestId": 1,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":22,\"resourceId\":415,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 2,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":22,\"resourceId\":416,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 3,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":21,\"resourceId\":419,\"changes\":{\"paymentTypeId\":1}}"
        },
        {
          "requestId": 4,
          "statusCode": 200,
          "body": "{\"officeId\":1,\"clientId\":85,\"savingsId\":21,\"resourceId\":420,\"changes\":{\"paymentTypeId\":1}}"
        }
      ]
    }
  ]
}
```

### 回放中实际观察到的现象

**Observed symptom：** 10 组对向批次产生 14 次死锁；7 组失败；单批 12.7–24.8 s。

**Historical root cause：** 以 PR #3589 / ee79c58e1 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`数据库死锁 / 409 冲突` → `V3 时间窗口` → `replay-v3-1909-fa3b3706-83db-43e4-a6ee-f24bda0edf36` → `代表 Trace 8a087c9a2788eee6fbc414195c626f2e` → `历史 PR PR #3589 / ee79c58e1`。

### 解释边界

根 HTTP span 为 batch 包装，业务冲突体是 409，因此不能只用根 span 的 HTTP 500 条件寻找异常。代表 Trace 的子 JPA/JDBC span 已记录 deadlock exception stack；应结合死锁计数、409 响应体、SQL 和 Java source frames 共同判断。

## 5.12 FINERACT-2559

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：200 次调用；代表 Trace 2.377 s，呈现被丢弃查询的固定开销。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T13:01:05.522+08:00` |
| 结束 | `2026-08-19T13:01:08.023+08:00` |
| Correlation ID | `replay-v3-2559-58f4b02f-8c63-4f19-a7fb-ea498e3d0c66` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2559-58f4b02f-8c63-4f19-a7fb-ea498e3d0c66 --since 2026-08-19T13:01:05.522+08:00 --until 2026-08-19T13:01:08.023+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                              
--------------  ---------------------------------------------------
Scope           -                                                  
Service         -                                                  
Correlation ID  replay-v3-2559-58f4b02f-8c63-4f19-a7fb-ea498e3d0c66
Logs            1                                                  
Traces          1                                                  

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      1       16.6088  16.6088  16.6088  2026-08-19T13:01:05.522+08:00
container_memory       MiB          1       508.633  508.633  508.633  2026-08-19T13:01:05.522+08:00
jvm_heap               percent      1       41.3881  41.3881  41.3881  2026-08-19T13:01:05.522+08:00
database_availability  boolean      1       1        1        1        2026-08-19T13:01:05.522+08:00
database_connections   connections  1       18       18       18       2026-08-19T13:01:05.522+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:01:05.821+08:00  INFO   -         2026-08-19 05:01:05.820 - INFO 1 [replay-v3-2559-58f4b02f-8c63-4f19-a7fb-ea498e3d0c66] [ default] --- [nio-8443-exec-...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:01:05.624+08:00  fd996b95d2dd1e7d499d951009187a92  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/classification-mappings  2377         -            1
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T13:01:05.522+08:00 --until 2026-08-19T13:01:08.023+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T13:01:05.522+08:00                                                                                           
end     2026-08-19T13:01:08.023+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  1       1        1        1       2026-08-19T13:01:05.522+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T13:01:05.522+08:00  1      true
```

### 完整 Trace

#### 代表请求 `fd996b95d2dd1e7d499d951009187a92`

```powershell
python telemetry_api_client.py trace fd996b95d2dd1e7d499d951009187a92 --api-url http://1.14.96.57:8787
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
2026-08-19T13:01:05.624+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/classification-mappings                2377.62      A41jXUHIDqA=  -             
2026-08-19T13:01:05.660+08:00  fineract-replay-unified  SELECT fineract_tenants                                                              0.954371     AMXkAC+FuX8=  A41jXUHIDqA=  
2026-08-19T13:01:05.661+08:00  fineract-replay-unified  SELECT fineract_tenants                                                              36.6081      hWt1KH6OKL4=  A41jXUHIDqA=  
2026-08-19T13:01:05.698+08:00  fineract-replay-unified  SELECT fineract_default                                                              23.2667      OuKjB8tMvZE=  ccnmmrkRuV0=  
2026-08-19T13:01:05.698+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                          23.8421      ccnmmrkRuV0=  A41jXUHIDqA=  
2026-08-19T13:01:05.721+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                              0.135925     fboAiAX9Q2g=  ccnmmrkRuV0=  
2026-08-19T13:01:05.744+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                                 18.1566      YTfcTKOxzzw=  A41jXUHIDqA=  
2026-08-19T13:01:05.746+08:00  fineract-replay-unified  SELECT fineract_default                                                              12.2377      d+XPmyLt0lE=  YTfcTKOxzzw=  
2026-08-19T13:01:05.761+08:00  fineract-replay-unified  SELECT fineract_default                                                              0.225223     ozkcp+E4Yr0=  YTfcTKOxzzw=  
2026-08-19T13:01:05.775+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                                  11.7001      9lqKV6nCUy0=  A41jXUHIDqA=  
2026-08-19T13:01:05.779+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                          7.11469      vJjajlTXbnk=  9lqKV6nCUy0=  
2026-08-19T13:01:06.272+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                              1.14252      pFtLmWrXqaY=  0dRMoH/fJ/4=  
2026-08-19T13:01:06.272+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                          1.55502      0dRMoH/fJ/4=  A41jXUHIDqA=  
2026-08-19T13:01:06.295+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllCapitalizedIncomeClassificationsMappings  341.859      3ziQ2bKJT7M=  A41jXUHIDqA=  
2026-08-19T13:01:06.603+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          25.6423      53GHHAzaQug=  3ziQ2bKJT7M=  
2026-08-19T13:01:06.639+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllChargeOffReasonsMappings                  15.2307      HLmiowIiHO4=  A41jXUHIDqA=  
2026-08-19T13:01:06.651+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          1.18402      6ICkISAhuwo=  HLmiowIiHO4=  
2026-08-19T13:01:06.654+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllCapitalizedIncomeClassificationsMappings  4.40009      71btVHvG82c=  A41jXUHIDqA=  
2026-08-19T13:01:06.658+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          0.573436     NWDhkaPiVj4=  71btVHvG82c=  
2026-08-19T13:01:06.659+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllChargeOffReasonsMappings                  3.06011      5A4VyvlvhyM=  A41jXUHIDqA=  

Showing 20 of 813 spans.
```

### 回放中实际观察到的现象

**Observed symptom：** 200 次调用；代表 Trace 2.377 s，呈现被丢弃查询的固定开销。

**Historical root cause：** 以 PR #5724 / ee8d0667e 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`冗余 Repository 查询` → `V3 时间窗口` → `replay-v3-2559-58f4b02f-8c63-4f19-a7fb-ea498e3d0c66` → `代表 Trace fd996b95d2dd1e7d499d951009187a92` → `历史 PR PR #5724 / ee8d0667e`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.13 FINERACT-2348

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：25 万行：Seq Scan 36.913 ms → Index Scan 0.430 ms；API 1118.386 → 141.736 ms。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。
夹具为 250,000 行摊销分配映射；同一查询在缺失索引和加入历史索引两阶段执行。

### 修复前后性能对照

| 观测项 | Regression：缺少历史索引 | Fixed：应用 PR #5085 索引 | 改善 |
|---|---:|---:|---:|
| PostgreSQL 执行计划 | `Parallel Seq Scan` | `Index Scan using idx_m_loan_am_all_map_base_loan_txn_id` | 扫描方式发生根本变化 |
| `EXPLAIN ANALYZE` 执行时间 | 36.913 ms | 0.430 ms | 约 **85.8 倍**；耗时下降约 **98.8%** |
| 业务 API 三次聚合调用总耗时 | 1118.386 ms | 141.736 ms | 约 **7.9 倍**；耗时下降约 **87.3%** |
| 数据访问范围 | 两个 worker 各过滤约 124,500 行，仅返回合计 1,000 行 | 直接由 `base_loan_transaction_id=1` 定位 1,000 行 | 避免扫描绝大多数无关行 |
| Buffer | `shared hit=2841` | `shared hit=15 read=3` | 访问 buffer 从 2,841 降至 18，约减少 **99.4%** |
| 回归阶段表计数 | `seq_scan=4`、`seq_tup_read=277280`、`idx_scan=0` | 固定阶段的决定性证据为执行计划中的 Index Scan | 统计计数与计划一致 |

这里的“修复后更快”不只是端到端时间变短：最关键的数据库证据是执行节点从读取整张映射表的 `Parallel Seq Scan` 改为针对 `base_loan_transaction_id` 的 B-tree `Index Scan`。API 改善幅度小于纯 SQL 改善幅度，是因为 API 还包含鉴权、序列化、网络和重复调用等固定成本。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T13:01:29.481+08:00` |
| 结束 | `2026-08-19T13:01:42.304+08:00` |
| Correlation ID | `replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe` |
| Regression phase | `replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-regression` |
| Fixed phase | `replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-fixed` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-regression --since 2026-08-19T13:01:29.481+08:00 --until 2026-08-19T13:01:42.304+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-regression
Logs            1                                                             
Traces          1                                                             

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      1       14.9749  14.9749  14.9749  2026-08-19T13:01:29.481+08:00
container_memory       MiB          1       480.691  480.691  480.691  2026-08-19T13:01:29.481+08:00
jvm_heap               percent      1       45.2099  45.2099  45.2099  2026-08-19T13:01:29.481+08:00
database_availability  boolean      1       1        1        1        2026-08-19T13:01:29.481+08:00
database_connections   connections  1       18       18       18       2026-08-19T13:01:29.481+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:01:40.418+08:00  INFO   -         2026-08-19 05:01:40.416 - INFO 1 [replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-regression] [ default] --- [io-...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:01:40.221+08:00  7f855f033f17a6a53e5a187656ab6d24  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation  1084         -            1
```

```powershell
python telemetry_api_client.py replay replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-fixed --since 2026-08-19T13:01:29.481+08:00 --until 2026-08-19T13:01:42.304+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                    
--------------  ---------------------------------------------------------
Scope           -                                                        
Service         -                                                        
Correlation ID  replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-fixed
Logs            1                                                        
Traces          1                                                        

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      1       14.9749  14.9749  14.9749  2026-08-19T13:01:29.481+08:00
container_memory       MiB          1       480.691  480.691  480.691  2026-08-19T13:01:29.481+08:00
jvm_heap               percent      1       45.2099  45.2099  45.2099  2026-08-19T13:01:29.481+08:00
database_availability  boolean      1       1        1        1        2026-08-19T13:01:29.481+08:00
database_connections   connections  1       18       18       18       2026-08-19T13:01:29.481+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:01:41.813+08:00  INFO   -         2026-08-19 05:01:41.813 - INFO 1 [replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-fixed] [ default] --- [io-8443-...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:01:41.771+08:00  0cf0f8457fdcb5c61ac1cf2c3fa8e54d  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation  99           -            1
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T13:01:29.481+08:00 --until 2026-08-19T13:01:42.304+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T13:01:29.481+08:00                                                                                           
end     2026-08-19T13:01:42.304+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  1       1        1        1       2026-08-19T13:01:29.481+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T13:01:29.481+08:00  1      true
```

### 完整 Trace

#### 回归阶段 `7f855f033f17a6a53e5a187656ab6d24`

```powershell
python telemetry_api_client.py trace 7f855f033f17a6a53e5a187656ab6d24 --api-url http://1.14.96.57:8787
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
2026-08-19T13:01:40.221+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation        1084.27      1Nw/ALnS7PU=  -             
2026-08-19T13:01:40.228+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      0.892806     YIXfjUeft3w=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.229+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      2.7884       hsTRTi75okE=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.232+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  74.656       mlbyT+G8KEE=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.234+08:00  fineract-replay-unified  SELECT fineract_default                                                      60.733       hia4E2u4elI=  mlbyT+G8KEE=  
2026-08-19T13:01:40.296+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      10.2015      etmpe+F8sFk=  mlbyT+G8KEE=  
2026-08-19T13:01:40.309+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                         88.3717      5L97jijN2Lg=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.311+08:00  fineract-replay-unified  SELECT fineract_default                                                      73.2501      m6McYwX+4sE=  5L97jijN2Lg=  
2026-08-19T13:01:40.386+08:00  fineract-replay-unified  SELECT fineract_default                                                      11.135       HU5DeiZn+TM=  5L97jijN2Lg=  
2026-08-19T13:01:40.400+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                          13.5131      jBz58KCAWDk=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.401+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                  12.5206      ab5uxaiqai4=  jBz58KCAWDk=  
2026-08-19T13:01:40.465+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  1.29053      HlZDYxwjAP0=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.466+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      0.278923     +joRgaEVaXs=  HlZDYxwjAP0=  
2026-08-19T13:01:40.479+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  243.859      jU0/1aHSl94=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.676+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               41.8881      YLN4BJM1YEA=  jU0/1aHSl94=  
2026-08-19T13:01:40.723+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               41.1236      rYDRKRR9EtA=  Keh7B0FEOL8=  
2026-08-19T13:01:40.723+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  41.5251      Keh7B0FEOL8=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.764+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  51.16        /lp36gKNjfs=  1Nw/ALnS7PU=  
2026-08-19T13:01:40.765+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               47.2138      OxbZz+LhGzY=  /lp36gKNjfs=
```

#### 修复阶段 `0cf0f8457fdcb5c61ac1cf2c3fa8e54d`

```powershell
python telemetry_api_client.py trace 0cf0f8457fdcb5c61ac1cf2c3fa8e54d --api-url http://1.14.96.57:8787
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
2026-08-19T13:01:41.771+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation        99.3669      ASSVEoVQv/M=  -             
2026-08-19T13:01:41.778+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      0.894659     wR8eHao1SNk=  ASSVEoVQv/M=  
2026-08-19T13:01:41.779+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      5.46278      foUmuFoHfYI=  ASSVEoVQv/M=  
2026-08-19T13:01:41.786+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  4.0799       ZhheAybWuJ4=  ASSVEoVQv/M=  
2026-08-19T13:01:41.787+08:00  fineract-replay-unified  SELECT fineract_default                                                      2.47031      bv4w4GkbL8E=  ZhheAybWuJ4=  
2026-08-19T13:01:41.789+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      0.152648     7pbRbyKmouM=  ZhheAybWuJ4=  
2026-08-19T13:01:41.791+08:00  fineract-replay-unified  SELECT fineract_default                                                      14.7169      GerETmQj2Ts=  jl8XB3ugsGQ=  
2026-08-19T13:01:41.791+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                         18.9354      jl8XB3ugsGQ=  ASSVEoVQv/M=  
2026-08-19T13:01:41.807+08:00  fineract-replay-unified  SELECT fineract_default                                                      1.37405      oPQ4+cc6/+Y=  jl8XB3ugsGQ=  
2026-08-19T13:01:41.827+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  3.90708      GIwGlolT4LA=  ASSVEoVQv/M=  
2026-08-19T13:01:41.830+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      0.243007     0ul1CO9v9nI=  GIwGlolT4LA=  
2026-08-19T13:01:41.831+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  28.6222      1BV/oeGYQRI=  ASSVEoVQv/M=  
2026-08-19T13:01:41.832+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               27.3608      uvKMVMEXUyU=  1BV/oeGYQRI=  
2026-08-19T13:01:41.859+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  2.42297      xNlOXil74FE=  ASSVEoVQv/M=  
2026-08-19T13:01:41.861+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               1.16972      RHBwk676osM=  xNlOXil74FE=  
2026-08-19T13:01:41.862+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  3.20631      Bh3boJra6SM=  ASSVEoVQv/M=  
2026-08-19T13:01:41.863+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               2.19094      ppWglCcJt80=  Bh3boJra6SM=
```

### EXPLAIN（ANALYZE, BUFFERS）对照

```json
{
  "scenario": "FINERACT-2348",
  "start": "2026-08-19T13:01:29.998+08:00",
  "end": "2026-08-19T13:01:42.227+08:00",
  "correlation_id": "replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe",
  "regression_correlation_id": "replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-regression",
  "fixed_correlation_id": "replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-fixed",
  "fixture_rows": 250000,
  "target_rows": 1000,
  "loan_id": 1,
  "base_transaction_id": 1,
  "regression_plan": "Finalize Aggregate  (cost=6053.48..6053.49 rows=1 width=32) (actual time=32.374..36.880 rows=1.00 loops=1)\n  Buffers: shared hit=2841\n  ->  Gather  (cost=6053.25..6053.46 rows=2 width=32) (actual time=23.540..36.871 rows=2.00 loops=1)\n        Workers Planned: 1\n        Workers Launched: 1\n        Buffers: shared hit=2841\n        ->  Partial Aggregate  (cost=5053.25..5053.26 rows=1 width=32) (actual time=10.506..10.506 rows=1.00 loops=2)\n              Buffers: shared hit=2841\n              ->  Parallel Seq Scan on m_loan_amortization_allocation_mapping  (cost=0.00..5046.88 rows=637 width=12) (actual time=0.006..10.416 rows=500.00 loops=2)\n                    Filter: ((base_loan_transaction_id = '1'::smallint) AND (loan_id = '1'::smallint))\n                    Rows Removed by Filter: 124500\n                    Buffers: shared hit=2841\nPlanning:\n  Buffers: shared hit=50\nPlanning Time: 0.191 ms\nExecution Time: 36.913 ms",
  "fixed_plan": "Aggregate  (cost=61.18..61.19 rows=1 width=32) (actual time=0.412..0.413 rows=1.00 loops=1)\n  Buffers: shared hit=15 read=3\n  ->  Index Scan using idx_m_loan_am_all_map_base_loan_txn_id on m_loan_amortization_allocation_mapping  (cost=0.42..49.26 rows=1192 width=12) (actual time=0.053..0.233 rows=1000.00 loops=1)\n        Index Cond: (base_loan_transaction_id = '1'::smallint)\n        Filter: (loan_id = '1'::smallint)\n        Index Searches: 1\n        Buffers: shared hit=15 read=3\nPlanning:\n  Buffers: shared hit=14 read=3\nPlanning Time: 0.226 ms\nExecution Time: 0.430 ms",
  "regression_table_stats": {
    "seq_scan": 4,
    "idx_scan": 0,
    "seq_tup_read": 277280,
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
      "duration_ms": 1118.386,
      "correlation_id": "replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-regression",
      "response": {
        "loanId": 1,
        "amount": 2348000.001,
        "baseTransactionId": 1,
        "iterations": 3
      }
    },
    {
      "http_status": 200,
      "duration_ms": 141.736,
      "correlation_id": "replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe-fixed",
      "response": {
        "loanId": 1,
        "amount": 2348000.001,
        "baseTransactionId": 1,
        "iterations": 3
      }
    }
  ]
}
```

### 修复后表定义与索引查询

```powershell
python telemetry_api_client.py table-detail m_loan_amortization_allocation_mapping --schema public --api-url http://1.14.96.57:8787
```

实际输出：

```text
Read-only PostgreSQL table definition, indexes, constraints, and statistics.

TABLE
Schema  Name                                    Type
------  --------------------------------------  ----------
public  m_loan_amortization_allocation_mapping  BASE TABLE

STATISTICS
Statistic             Value
--------------------  --------
Estimated Rows        0
Live Rows             0
Dead Rows             0
Sequential Scans      0
Sequential Rows Read  0
Index Scans           0
Index Rows Fetched    0
Table Size Bytes      0
Indexes Size Bytes    10911744
Total Size Bytes      10928128
Table Size Mib        0.000
Indexes Size Mib      10.406
Total Size Mib        10.422
Last Analyze          -
Last Autoanalyze      -
Last Vacuum           -
Last Autovacuum       -

COLUMNS
Ordinal  Name                              Data Type                 Nullable  Default
-------  --------------------------------  ------------------------  --------  -------
1        id                                bigint                    false     -
2        loan_id                           bigint                    false     -
3        base_loan_transaction_id          bigint                    false     -
4        date                              date                      false     -
5        amortization_loan_transaction_id  bigint                    false     -
6        amortization_type                 character varying(20)     false     -
7        amount                            numeric(19,6)             false     -
8        created_by                        bigint                    true      -
9        created_on_utc                    timestamp with time zone  true      -
10       last_modified_by                  bigint                    true      -
11       last_modified_on_utc              timestamp with time zone  true      -

INDEXES
Name                                       Unique  Primary  Method  Valid  Ready  Columns (ordered)                     Predicate
-----------------------------------------  ------  -------  ------  -----  -----  ------------------------------------  ---------
pk_m_loan_amortization_allocation_mapping  true    true     btree   true   true   ["id"]                                -
idx_m_loan_am_all_map_amort_loan_txn_id    false   false    btree   true   true   ["amortization_loan_transaction_id"]  -
idx_m_loan_am_all_map_base_loan_id         false   false    btree   true   true   ["loan_id"]                           -
idx_m_loan_am_all_map_base_loan_txn_id     false   false    btree   true   true   ["base_loan_transaction_id"]          -

CONSTRAINTS
Name                                                             Type         Definition
---------------------------------------------------------------  -----------  ----------------------------------------------------------------------------------------------------------------------
FK_laam_amortization_transaction_id                              FOREIGN KEY  FOREIGN KEY (amortization_loan_transaction_id) REFERENCES m_loan_transaction(id) ON UPDATE RESTRICT ON DELETE RESTRICT
FK_laam_base_transaction_id                                      FOREIGN KEY  FOREIGN KEY (base_loan_transaction_id) REFERENCES m_loan_transaction(id) ON UPDATE RESTRICT ON DELETE RESTRICT
FK_laam_created_by                                               FOREIGN KEY  FOREIGN KEY (created_by) REFERENCES m_appuser(id) ON UPDATE RESTRICT ON DELETE RESTRICT
FK_laam_last_modified_by                                         FOREIGN KEY  FOREIGN KEY (last_modified_by) REFERENCES m_appuser(id) ON UPDATE RESTRICT ON DELETE RESTRICT
FK_laam_loan_id                                                  FOREIGN KEY  FOREIGN KEY (loan_id) REFERENCES m_loan(id) ON UPDATE RESTRICT ON DELETE RESTRICT
m_loan_amortization_allocat_amortization_loan_transact_not_null  NOT NULL     NOT NULL amortization_loan_transaction_id
m_loan_amortization_allocatio_base_loan_transaction_id_not_null  NOT NULL     NOT NULL base_loan_transaction_id
m_loan_amortization_allocation_mappi_amortization_type_not_null  NOT NULL     NOT NULL amortization_type
m_loan_amortization_allocation_mapping_amount_not_null           NOT NULL     NOT NULL amount
m_loan_amortization_allocation_mapping_date_not_null             NOT NULL     NOT NULL date
m_loan_amortization_allocation_mapping_id_not_null               NOT NULL     NOT NULL id
m_loan_amortization_allocation_mapping_loan_id_not_null          NOT NULL     NOT NULL loan_id
pk_m_loan_amortization_allocation_mapping                        PRIMARY KEY  PRIMARY KEY (id)
```

该命令查询的是回放完成后的 fixed 状态。夹具已按回放清理策略删除，所以当前行数为 0；但 PR #5085 引入的三个 B-tree 索引仍存在且均为 `Valid=true`、`Ready=true`。回归阶段的缺索引状态和性能差异由上方同一次回放保存的 regression/fixed `EXPLAIN (ANALYZE, BUFFERS)` 对照证明。

### 回放中实际观察到的现象

**Observed symptom：** 25 万行：Seq Scan 36.913 ms → Index Scan 0.430 ms；API 1118.386 → 141.736 ms。

**Historical root cause：** 以 PR #5085 / 334da61ed 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`缺失索引 / 顺序扫描` → `V3 时间窗口` → `replay-v3-2348-1ea404d9-0d91-4494-aa84-c51e08fe6cfe` → `代表 Trace 7f855f033f17a6a53e5a187656ab6d24` → `历史 PR PR #5085 / 334da61ed`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 5.14 FINERACT-2181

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：100 个关系夹具；JDBC 交叉引用 Trace 17.626 s。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T13:02:04.249+08:00` |
| 结束 | `2026-08-19T13:02:22.037+08:00` |
| Correlation ID | `replay-v3-2181-88f84b0a-5172-4c90-b1b9-3502ea0d6832` |
| Regression phase | `replay-v3-2181-88f84b0a-5172-4c90-b1b9-3502ea0d6832-regression` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2181-88f84b0a-5172-4c90-b1b9-3502ea0d6832-regression --since 2026-08-19T13:02:04.249+08:00 --until 2026-08-19T13:02:22.037+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-2181-88f84b0a-5172-4c90-b1b9-3502ea0d6832-regression
Logs            1                                                             
Traces          1                                                             

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      2       14.0211  14.1468  14.0211  2026-08-19T13:02:19.249+08:00
container_memory       MiB          2       272.238  382.418  272.238  2026-08-19T13:02:19.249+08:00
jvm_heap               percent      2       47.8292  49.796   49.796   2026-08-19T13:02:19.249+08:00
database_availability  boolean      2       1        1        1        2026-08-19T13:02:19.249+08:00
database_connections   connections  2       18       18       18       2026-08-19T13:02:19.249+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:02:04.456+08:00  INFO   -         2026-08-19 05:02:04.456 - INFO 1 [replay-v3-2181-88f84b0a-5172-4c90-b1b9-3502ea0d6832-regression] [ default] --- [nio...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                      Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:02:04.345+08:00  86c4fa84c8c3cb0cd6e05e26720657a5  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/jdbc-cross-reference  17626        -            1
```

#### 重点指标：cpu

```powershell
python telemetry_api_client.py cpu --since 2026-08-19T13:02:04.249+08:00 --until 2026-08-19T13:02:22.037+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-19T13:02:04.249+08:00                            
end     2026-08-19T13:02:22.037+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  2       14.0211  14.1468  14.0211  2026-08-19T13:02:19.249+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-19T13:02:04.249+08:00  14.1468  true 
2026-08-19T13:02:19.249+08:00  14.0211  true
```

### 完整 Trace

#### 代表请求 `86c4fa84c8c3cb0cd6e05e26720657a5`

```powershell
python telemetry_api_client.py trace 86c4fa84c8c3cb0cd6e05e26720657a5 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  114  

SPANS
Start Time                     Service                  Name                                                                Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ------------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T13:02:04.345+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/jdbc-cross-reference  17626.7      VY0Aim5csjQ=  -             
2026-08-19T13:02:04.356+08:00  fineract-replay-unified  SELECT fineract_tenants                                             0.315683     wrIuZ6O6jtQ=  VY0Aim5csjQ=  
2026-08-19T13:02:04.358+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         3.61403      pkpSGbySoFo=  VY0Aim5csjQ=  
2026-08-19T13:02:04.359+08:00  fineract-replay-unified  SELECT fineract_default                                             0.587704     GfNL2p6A3XU=  pkpSGbySoFo=  
2026-08-19T13:02:04.360+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             1.75778      L1ZzXoktNko=  pkpSGbySoFo=  
2026-08-19T13:02:04.369+08:00  fineract-replay-unified  SELECT fineract_default                                             52.3254      FOf44ycISmI=  fpnVUjb+nws=  
2026-08-19T13:02:04.369+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                59.5727      fpnVUjb+nws=  VY0Aim5csjQ=  
2026-08-19T13:02:04.423+08:00  fineract-replay-unified  SELECT fineract_default                                             4.9383       cnoSjEJJv40=  fpnVUjb+nws=  
2026-08-19T13:02:04.438+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                         14.3365      V03hKKc6OC8=  fy5Cg+tIL0E=  
2026-08-19T13:02:04.438+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                 14.6649      fy5Cg+tIL0E=  VY0Aim5csjQ=  
2026-08-19T13:02:04.510+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         3.99795      f6TuRrYlGaM=  VY0Aim5csjQ=  
2026-08-19T13:02:04.511+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             2.69229      7fEZSPlQ5+M=  f6TuRrYlGaM=  
2026-08-19T13:02:04.532+08:00  fineract-replay-unified  SELECT fineract_default                                             242.293      DGw6gNtWKHM=  VY0Aim5csjQ=  
2026-08-19T13:02:04.846+08:00  fineract-replay-unified  SELECT pg_catalog.pg_settings                                       9.12643      0aJgY+xetLM=  VY0Aim5csjQ=  
2026-08-19T13:02:04.877+08:00  fineract-replay-unified  SELECT fineract_default                                             224.497      XC3vJG/YUC8=  VY0Aim5csjQ=  
2026-08-19T13:02:05.102+08:00  fineract-replay-unified  SELECT fineract_default                                             125.615      bzSFokub++o=  VY0Aim5csjQ=  
2026-08-19T13:02:05.228+08:00  fineract-replay-unified  SELECT fineract_default                                             103.072      IEsV86+J9DY=  VY0Aim5csjQ=  
2026-08-19T13:02:05.332+08:00  fineract-replay-unified  SELECT fineract_default                                             103.602      rV1a47g562w=  VY0Aim5csjQ=  
2026-08-19T13:02:05.436+08:00  fineract-replay-unified  SELECT fineract_default                                             159.139      o6v/4fGapPo=  VY0Aim5csjQ=  
2026-08-19T13:02:05.596+08:00  fineract-replay-unified  SELECT fineract_default                                             345.07       IFPk/emM5ow=  VY0Aim5csjQ=  

Showing 20 of 114 spans.
```

### 回放中实际观察到的现象

**Observed symptom：** 100 个关系夹具；JDBC 交叉引用 Trace 17.626 s。

**Historical root cause：** 以 PR #4502 / 479248433 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`JDBC 驱动性能回归` → `V3 时间窗口` → `replay-v3-2181-88f84b0a-5172-4c90-b1b9-3502ea0d6832` → `代表 Trace 86c4fa84c8c3cb0cd6e05e26720657a5` → `历史 PR PR #4502 / 479248433`。

### 解释边界

该场景首先定位 JDBC driver/metadata 路径；不能仅凭 17.626 s Trace 断言 Fineract SQL 本身错误。

## 5.15 FINERACT-2455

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：IN 参数计划形状与 ANY(array) 对照；本轮 fixed 250 批次出现 57.797 s 异常离群值。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。
相同 1/10/50/100/250 batch sizes 比较回归与修复阶段，并保留 PostgreSQL 18 对 SQL 归一化的解释限制。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T13:02:43.583+08:00` |
| 结束 | `2026-08-19T13:04:12.033+08:00` |
| Correlation ID | `replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2` |
| Regression phase | `replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression` |
| Fixed phase | `replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed` |
| Selector | `none` |
| Exit codes / timed out | `0,0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression --since 2026-08-19T13:02:43.583+08:00 --until 2026-08-19T13:04:12.033+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression
Logs            12                                                            
Traces          12                                                            

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      6       12.2335  13.4239  13.0189  2026-08-19T13:03:58.583+08:00
container_memory       MiB          6       301.902  664.262  664.262  2026-08-19T13:03:58.583+08:00
jvm_heap               percent      3       51.9238  60.6355  60.6355  2026-08-19T13:03:13.583+08:00
database_availability  boolean      6       1        1        1        2026-08-19T13:03:58.583+08:00
database_connections   connections  6       17       18       18       2026-08-19T13:03:58.583+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:03:04.124+08:00  INFO   -         2026-08-19 05:03:04.123 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [nio...
2026-08-19T13:03:03.868+08:00  INFO   -         2026-08-19 05:03:03.867 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [io-...
2026-08-19T13:03:01.546+08:00  INFO   -         2026-08-19 05:03:01.544 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [io-...
2026-08-19T13:03:01.053+08:00  INFO   -         2026-08-19 05:03:01.050 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [io-...
2026-08-19T13:02:59.949+08:00  INFO   -         2026-08-19 05:02:59.949 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [io-...
2026-08-19T13:02:59.679+08:00  INFO   -         2026-08-19 05:02:59.677 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [io-...
2026-08-19T13:02:59.246+08:00  INFO   -         2026-08-19 05:02:59.245 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [io-...
2026-08-19T13:02:59.026+08:00  INFO   -         2026-08-19 05:02:59.024 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [nio...
2026-08-19T13:02:58.189+08:00  INFO   -         2026-08-19 05:02:58.188 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [nio...
2026-08-19T13:02:57.497+08:00  INFO   -         2026-08-19 05:02:57.497 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [nio...
2026-08-19T13:02:56.056+08:00  INFO   -         2026-08-19 05:02:56.056 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [nio...
2026-08-19T13:02:44.035+08:00  INFO   -         2026-08-19 05:02:44.033 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression] [ default] --- [nio...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                  Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:03:04.105+08:00  8d21dc7c2f27e27aecdeb68781c4e67c  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  2441         -            1                 
2026-08-19T13:03:03.847+08:00  3c40ca0e7c93a6a688b100f4f6c2eaac  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  184          -            1                 
2026-08-19T13:03:01.463+08:00  fb35d59fb57cc433aed1eef599d5f15c  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  2326         -            1                 
2026-08-19T13:03:01.001+08:00  db9474a85db6469204091e53b3bdc552  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  355          -            1                 
2026-08-19T13:02:59.918+08:00  8b145626c327488780e0166c8856f143  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  982          -            1                 
2026-08-19T13:02:59.653+08:00  bd8d38dc6b54273b379a84cb550cf3ea  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  177          -            1                 
2026-08-19T13:02:59.219+08:00  5ce0b7a584ef754f687925d27e4e1b82  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  339          -            1                 
2026-08-19T13:02:58.988+08:00  eadbc944dfb224a861b9470cc7764af5  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  160          -            1                 
2026-08-19T13:02:58.162+08:00  5974fd16bb7ee08aa47597ff3cfea0cd  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  764          -            1                 
2026-08-19T13:02:57.411+08:00  3de59aba79305afa102700cf46596190  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  669          -            1                 
2026-08-19T13:02:56.009+08:00  59ea38d7d6656312b223884b6345e8a9  fineract-replay-unified  POST /fineract-provider/api/v1/clients                          1432         -            1                 
2026-08-19T13:02:43.987+08:00  8ed9b3dfe920782efbf01ad4b31e8120  fineract-replay-unified  PUT /fineract-provider/api/v1/externalevents/configuration      11928        -            1
```

```powershell
python telemetry_api_client.py replay replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed --since 2026-08-19T13:02:43.583+08:00 --until 2026-08-19T13:04:12.033+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                    
--------------  ---------------------------------------------------------
Scope           -                                                        
Service         -                                                        
Correlation ID  replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed
Logs            12                                                       
Traces          12                                                       

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      6       12.2335  13.4239  13.0189  2026-08-19T13:03:58.583+08:00
container_memory       MiB          6       301.902  664.262  664.262  2026-08-19T13:03:58.583+08:00
jvm_heap               percent      3       51.9238  60.6355  60.6355  2026-08-19T13:03:13.583+08:00
database_availability  boolean      6       1        1        1        2026-08-19T13:03:58.583+08:00
database_connections   connections  6       17       18       18       2026-08-19T13:03:58.583+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:03:11.926+08:00  INFO   -         2026-08-19 05:03:11.925 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [io-8443-...
2026-08-19T13:03:11.719+08:00  INFO   -         2026-08-19 05:03:11.718 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [io-8443-...
2026-08-19T13:03:10.854+08:00  INFO   -         2026-08-19 05:03:10.853 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [nio-8443...
2026-08-19T13:03:10.666+08:00  INFO   -         2026-08-19 05:03:10.666 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [io-8443-...
2026-08-19T13:03:10.065+08:00  INFO   -         2026-08-19 05:03:10.065 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [io-8443-...
2026-08-19T13:03:09.760+08:00  INFO   -         2026-08-19 05:03:09.759 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [nio-8443...
2026-08-19T13:03:09.339+08:00  INFO   -         2026-08-19 05:03:09.330 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [io-8443-...
2026-08-19T13:03:09.115+08:00  INFO   -         2026-08-19 05:03:09.115 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [io-8443-...
2026-08-19T13:03:08.941+08:00  INFO   -         2026-08-19 05:03:08.938 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [nio-8443...
2026-08-19T13:03:08.650+08:00  INFO   -         2026-08-19 05:03:08.644 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [nio-8443...
2026-08-19T13:03:08.064+08:00  INFO   -         2026-08-19 05:03:08.063 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [nio-8443...
2026-08-19T13:03:07.753+08:00  INFO   -         2026-08-19 05:03:07.753 - INFO 1 [replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed] [ default] --- [io-8443-...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                  Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:03:11.910+08:00  8fca57d167d40bb56bb325e857a64fcb  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  57574        -            1                 
2026-08-19T13:03:11.681+08:00  35c628cb20a35012378b4d7a1c54fde1  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  152          -            1                 
2026-08-19T13:03:10.835+08:00  2341df5b8bd9634ef26e40c8f434ed54  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  799          -            1                 
2026-08-19T13:03:10.511+08:00  db113dd0d0651bac22ca4fca0706e1ea  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  269          -            1                 
2026-08-19T13:03:09.983+08:00  dcd840f17bf928b928432d1749933a46  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  443          -            1                 
2026-08-19T13:03:09.618+08:00  615f5d0010c828e97e2cd3c6325fe4c3  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  293          -            1                 
2026-08-19T13:03:09.313+08:00  6435e8b2bf178af85e398d696835a01d  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  221          -            1                 
2026-08-19T13:03:09.097+08:00  b7a5d07647ebc4825e0fa030ab2ed9e3  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  148          -            1                 
2026-08-19T13:03:08.886+08:00  9de53b97b3214705c8ff95bf21423d5e  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  151          -            1                 
2026-08-19T13:03:08.603+08:00  c62e981a82637d61b279f0807104e93b  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  193          -            1                 
2026-08-19T13:03:07.909+08:00  24507290dd975d82922514652fa115fc  fineract-replay-unified  POST /fineract-provider/api/v1/clients                          647          -            1                 
2026-08-19T13:03:07.734+08:00  7c3ff2c7e88352c6b9abee32b06c37e6  fineract-replay-unified  PUT /fineract-provider/api/v1/externalevents/configuration      88           -            1
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T13:02:43.583+08:00 --until 2026-08-19T13:04:12.033+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T13:02:43.583+08:00                                                                                           
end     2026-08-19T13:04:12.033+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  6       1        1        1       2026-08-19T13:03:58.583+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T13:02:43.583+08:00  1      true 
2026-08-19T13:02:58.583+08:00  1      true 
2026-08-19T13:03:13.583+08:00  1      true 
2026-08-19T13:03:28.583+08:00  1      true 
2026-08-19T13:03:43.583+08:00  1      true 
2026-08-19T13:03:58.583+08:00  1      true
```

### 完整 Trace

#### 回归阶段 `8d21dc7c2f27e27aecdeb68781c4e67c`

```powershell
python telemetry_api_client.py trace 8d21dc7c2f27e27aecdeb68781c4e67c --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  268  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T13:03:04.105+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events   2441.29      mhXfj9WhTS4=  -             
2026-08-19T13:03:04.114+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.526659     zVwJ53caaR0=  mhXfj9WhTS4=  
2026-08-19T13:03:04.114+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.439225     k6alsxuWx58=  mhXfj9WhTS4=  
2026-08-19T13:03:04.116+08:00  fineract-replay-unified  SELECT fineract_default                                          0.396354     4nw+ps0WHeQ=  f+zpYPDWrqA=  
2026-08-19T13:03:04.116+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.148378     l6Tu1NniLo8=  f+zpYPDWrqA=  
2026-08-19T13:03:04.116+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.989408     f+zpYPDWrqA=  mhXfj9WhTS4=  
2026-08-19T13:03:04.117+08:00  fineract-replay-unified  SELECT fineract_default                                          1.98765      8Xuh8FDACg0=  6qeBxNZgA/Q=  
2026-08-19T13:03:04.117+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             3.72875      6qeBxNZgA/Q=  mhXfj9WhTS4=  
2026-08-19T13:03:04.119+08:00  fineract-replay-unified  SELECT fineract_default                                          0.505158     nLWyLjvehIM=  6qeBxNZgA/Q=  
2026-08-19T13:03:04.134+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.77283      5Zd9glHiubE=  mhXfj9WhTS4=  
2026-08-19T13:03:04.135+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.350038     Xy9mqurmFRI=  5Zd9glHiubE=  
2026-08-19T13:03:04.136+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.27927      zkNT45qE2U4=  mhXfj9WhTS4=  
2026-08-19T13:03:04.137+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.328627     tm5w+z56pIE=  zkNT45qE2U4=  
2026-08-19T13:03:04.138+08:00  fineract-replay-unified  ExternalEventRepository.findByStatusOrderByBusinessDateAscIdAsc  159.139      GgMRjBtXcBo=  mhXfj9WhTS4=  
2026-08-19T13:03:04.141+08:00  fineract-replay-unified  SELECT fineract_default.m_external_event                         24.9364      GIImKDY3bnI=  GgMRjBtXcBo=  
2026-08-19T13:03:04.627+08:00  fineract-replay-unified  fineract.replay.events publish                                   15.0418      jEZmyqFKTGs=  mhXfj9WhTS4=  
2026-08-19T13:03:04.643+08:00  fineract-replay-unified  fineract.replay.events publish                                   10.7648      IZdquwRn2AU=  mhXfj9WhTS4=  
2026-08-19T13:03:04.654+08:00  fineract-replay-unified  fineract.replay.events publish                                   10.3802      5Pxt9JbNs1o=  mhXfj9WhTS4=  
2026-08-19T13:03:04.665+08:00  fineract-replay-unified  fineract.replay.events publish                                   9.54595      Oo4n0OVRN6w=  mhXfj9WhTS4=  
2026-08-19T13:03:04.679+08:00  fineract-replay-unified  fineract.replay.events publish                                   21.7699      71BqFuHZ6PY=  mhXfj9WhTS4=  

Showing 20 of 268 spans.
```

#### 修复阶段 `8fca57d167d40bb56bb325e857a64fcb`

```powershell
python telemetry_api_client.py trace 8fca57d167d40bb56bb325e857a64fcb --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  267  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T13:03:11.910+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events   57574.5      Gd62GeAX96E=  -             
2026-08-19T13:03:11.913+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.263786     uBbEjqeSl+4=  Gd62GeAX96E=  
2026-08-19T13:03:11.915+08:00  fineract-replay-unified  SELECT fineract_default                                          1.03305      zy/T6lFkoGY=  HPTaY+ydXHE=  
2026-08-19T13:03:11.915+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      2.24628      HPTaY+ydXHE=  Gd62GeAX96E=  
2026-08-19T13:03:11.916+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.115596     kh4DGFM7YTI=  HPTaY+ydXHE=  
2026-08-19T13:03:11.919+08:00  fineract-replay-unified  SELECT fineract_default                                          2.72301      sSnG3DP4W3s=  5yixrAnUYOw=  
2026-08-19T13:03:11.919+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             3.91179      5yixrAnUYOw=  Gd62GeAX96E=  
2026-08-19T13:03:11.922+08:00  fineract-replay-unified  SELECT fineract_default                                          0.791356     H0Cjqu3yj6A=  5yixrAnUYOw=  
2026-08-19T13:03:11.936+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.97392      qe39NYmmBgw=  Gd62GeAX96E=  
2026-08-19T13:03:11.937+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          1.22975      x2E39PilQKQ=  qe39NYmmBgw=  
2026-08-19T13:03:11.939+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.35739      Ldz/5tWgFdc=  +cHBH0Ip1/I=  
2026-08-19T13:03:11.939+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.1362       +cHBH0Ip1/I=  Gd62GeAX96E=  
2026-08-19T13:03:11.941+08:00  fineract-replay-unified  ExternalEventRepository.findByStatusOrderByBusinessDateAscIdAsc  1677.85      mgbfr/FVrdA=  Gd62GeAX96E=  
2026-08-19T13:03:11.949+08:00  fineract-replay-unified  SELECT fineract_default.m_external_event                         17.5328      IAbVqwkKWGc=  mgbfr/FVrdA=  
2026-08-19T13:03:13.845+08:00  fineract-replay-unified  fineract.replay.events publish                                   7.57011      qr8iO6dHoUE=  Gd62GeAX96E=  
2026-08-19T13:03:13.853+08:00  fineract-replay-unified  fineract.replay.events publish                                   10.5408      wfP4hO8ye6Q=  Gd62GeAX96E=  
2026-08-19T13:03:13.864+08:00  fineract-replay-unified  fineract.replay.events publish                                   8.65582      usLToNbRXl0=  Gd62GeAX96E=  
2026-08-19T13:03:13.873+08:00  fineract-replay-unified  fineract.replay.events publish                                   8.60835      1KP7/EzTeUM=  Gd62GeAX96E=  
2026-08-19T13:03:13.882+08:00  fineract-replay-unified  fineract.replay.events publish                                   7.33087      W+uSivRyUZE=  Gd62GeAX96E=  
2026-08-19T13:03:13.894+08:00  fineract-replay-unified  fineract.replay.events publish                                   6.51193      6dz+xPzQwbE=  Gd62GeAX96E=  

Showing 20 of 267 spans.
```

### SQL 形状与 planning / execution 证据

回归阶段：

```json
{
  "scenario": "FINERACT-2455",
  "phase": "regression",
  "correlation_id": "replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-regression",
  "start": "2026-08-19T13:02:43.891+08:00",
  "end": "2026-08-19T13:03:06.556+08:00",
  "duration_seconds": 22.665,
  "event_count": 411,
  "distinct_batch_sizes": 5,
  "requests": [
    {
      "batch_size": 1,
      "duration_ms": 854.441
    },
    {
      "batch_size": 10,
      "duration_ms": 404.522
    },
    {
      "batch_size": 50,
      "duration_ms": 1052.048
    },
    {
      "batch_size": 100,
      "duration_ms": 2433.289
    },
    {
      "batch_size": 250,
      "duration_ms": 2495.576
    }
  ],
  "statement_shape_count": 3,
  "statements": [
    {
      "query_id": "-8266693906794928444",
      "query": "UPDATE \"m_external_event\" SET \"sent_at\" = $1, \"status\" = $2 WHERE (\"id\" IN ($3 /*, ... */))",
      "calls": 5,
      "plans": 5,
      "total_plan_ms": "16.077",
      "total_exec_ms": "28.480",
      "mean_exec_ms": "5.696",
      "rows": 460
    },
    {
      "query_id": "5491178844708332182",
      "query": "UPDATE m_external_event SET status = $1, sent_at = now() WHERE status = $2",
      "calls": 2,
      "plans": 2,
      "total_plan_ms": "0.389",
      "total_exec_ms": "0.095",
      "mean_exec_ms": "0.048",
      "rows": 2
    },
    {
      "query_id": "-8624410448473343778",
      "query": "UPDATE \"m_external_event\" SET \"sent_at\" = $1, \"status\" = $2 WHERE (\"id\" IN ($3))",
      "calls": 1,
      "plans": 1,
      "total_plan_ms": "0.066",
      "total_exec_ms": "0.078",
      "mean_exec_ms": "0.078",
      "rows": 1
    }
  ]
}
```

修复阶段：

```json
{
  "scenario": "FINERACT-2455",
  "phase": "fixed",
  "correlation_id": "replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2-fixed",
  "start": "2026-08-19T13:03:07.648+08:00",
  "end": "2026-08-19T13:04:09.924+08:00",
  "duration_seconds": 62.276,
  "event_count": 411,
  "distinct_batch_sizes": 5,
  "requests": [
    {
      "batch_size": 1,
      "duration_ms": 228.58
    },
    {
      "batch_size": 10,
      "duration_ms": 283.659
    },
    {
      "batch_size": 50,
      "duration_ms": 508.005
    },
    {
      "batch_size": 100,
      "duration_ms": 845.637
    },
    {
      "batch_size": 250,
      "duration_ms": 57797.236
    }
  ],
  "statement_shape_count": 3,
  "statements": [
    {
      "query_id": "-8266693906794928444",
      "query": "UPDATE \"m_external_event\" SET \"sent_at\" = $1, \"status\" = $2 WHERE (\"id\" IN ($3 /*, ... */))",
      "calls": 4,
      "plans": 4,
      "total_plan_ms": "36.401",
      "total_exec_ms": "64.526",
      "mean_exec_ms": "16.131",
      "rows": 410
    },
    {
      "query_id": "5491178844708332182",
      "query": "UPDATE m_external_event SET status = $1, sent_at = now() WHERE status = $2",
      "calls": 2,
      "plans": 2,
      "total_plan_ms": "0.430",
      "total_exec_ms": "0.192",
      "mean_exec_ms": "0.096",
      "rows": 2
    },
    {
      "query_id": "-8624410448473343778",
      "query": "UPDATE \"m_external_event\" SET \"sent_at\" = $1, \"status\" = $2 WHERE (\"id\" IN ($3))",
      "calls": 1,
      "plans": 1,
      "total_plan_ms": "0.078",
      "total_exec_ms": "0.075",
      "mean_exec_ms": "0.075",
      "rows": 1
    }
  ]
}
```

### 回放中实际观察到的现象

**Observed symptom：** IN 参数计划形状与 ANY(array) 对照；本轮 fixed 250 批次出现 57.797 s 异常离群值。

**Historical root cause：** 以 PR #5977 / 8edd05ca8 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`SQL 计划形状膨胀` → `V3 时间窗口` → `replay-v3-2455-f8b05d41-21b7-4ed7-9b31-61e890e521e2` → `代表 Trace 8d21dc7c2f27e27aecdeb68781c4e67c` → `历史 PR PR #5977 / 8edd05ca8`。

### 解释边界

本轮 fixed 阶段 250 批次出现 57.797 s 离群值，因此不能把本轮端到端时延解释为修复必然更快；SQL shape/planning 仍是核心证据，且 PostgreSQL 18 会归一化 `IN` 形状。

## 5.16 FINERACT-2081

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

本轮使用统一 V5 selector 镜像和场景专用 runner，工作负载保持有界；主要复现信号为：500 万行：20,000,004 次顺序读取 → 1 次索引扫描；API 9.313 s → 0.588 s（首请求）。每个请求由本轮 correlation ID 精确关联，不使用 Trace 排名猜测。
夹具为 5,000,000 行 `m_calendar_instance`；同一 Calendar API 先在缺失复合索引时执行，再创建历史修复索引后重复。

### 修复前后性能对照

| 观测项 | Regression：缺少复合索引 | Fixed：应用 PR #4390 复合索引 | 改善 |
|---|---:|---:|---:|
| PostgreSQL 执行计划 | `Parallel Seq Scan on m_calendar_instance` | `Index Scan using idx_m_calendar_instance_entity_id_entity_type` | 从全表扫描切换为精确复合索引查找 |
| `EXPLAIN ANALYZE` 执行时间 | 1926.471 ms | 1.013 ms | 约 **1901.7 倍**；耗时下降约 **99.95%** |
| 首次 Calendar API 请求 | 9313.449 ms | 588.114 ms | 约 **15.8 倍**；耗时下降约 **93.7%** |
| 第二次 Calendar API 请求 | 1680.795 ms | 241.608 ms | 约 **7.0 倍**；耗时下降约 **85.6%** |
| 第三次 Calendar API 请求 | 1585.445 ms | 535.641 ms | 约 **3.0 倍**；耗时下降约 **66.2%** |
| PostgreSQL 表统计 | `seq_scan=12`、`seq_tup_read=20,000,004`、`idx_scan=0` | `seq_scan=0`、`seq_tup_read=0`、`idx_scan=1`、`idx_tup_fetch=1` | 从读取约两千万个 tuple 转为一次索引命中 |
| 目标谓词 | 扫描 500 万行后判断 `entity_id` 与 `entity_type_enum` | B-tree 按 `entity_id, entity_type_enum` 有序键直接定位 | 工作量不再随整表行数线性增长 |

首次 API 请求包含连接预热、缓存和应用层固定成本，因此不能把 9.313 s 全部归因于 SQL；更纯粹的数据库对照是相同查询计划的 1926.471 ms → 1.013 ms，以及 `seq_tup_read=20,000,004` → `idx_tup_fetch=1`。这两项直接说明索引减少了数据库实际工作量。

### 回放标识

| 字段 | 值 |
|---|---|
| 开始 | `2026-08-19T13:04:38.028+08:00` |
| 结束 | `2026-08-19T13:07:13.567+08:00` |
| Correlation ID | `replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745` |
| Regression phase | `replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression` |
| Fixed phase | `replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed` |
| Selector | `none` |
| Exit codes / timed out | `0` / `False` |

### 遥测查询与实际输出

#### Correlation 聚合

```powershell
python telemetry_api_client.py replay replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression --since 2026-08-19T13:04:38.028+08:00 --until 2026-08-19T13:07:13.567+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                         
--------------  --------------------------------------------------------------
Scope           -                                                             
Service         -                                                             
Correlation ID  replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression
Logs            4                                                             
Traces          3                                                             

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      11      4.97555  8.65651  5.04427  2026-08-19T13:07:08.028+08:00
container_memory       MiB          11      211.152  523.109  363.426  2026-08-19T13:07:08.028+08:00
jvm_heap               percent      11      38.2491  50.0443  50.0443  2026-08-19T13:07:08.028+08:00
database_availability  boolean      11      1        1        1        2026-08-19T13:07:08.028+08:00
database_connections   connections  11      17       18       17       2026-08-19T13:07:08.028+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:06:17.947+08:00  INFO   -         2026-08-19 05:06:17.942 - INFO 1 [replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression] [ default] --- [nio...
2026-08-19T13:06:16.364+08:00  INFO   -         2026-08-19 05:06:16.359 - INFO 1 [replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression] [ default] --- [io-...
2026-08-19T13:06:12.425+08:00  INFO   -         2026-08-19 05:06:12.421 - INFO 1 [replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression] [ default] --- [nio...
2026-08-19T13:06:07.323+08:00  INFO   -         2026-08-19 05:06:07.320 - INFO 1 [replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression] [ default] --- [nio...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:06:17.790+08:00  808c4c89f97f9cf746b2596ae5c1f9cc  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  1529         -            1                 
2026-08-19T13:06:16.114+08:00  7653c5776fdd5abf0f922ed30900d011  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  1620         -            1                 
2026-08-19T13:06:06.813+08:00  7ce129ea96d0b24428ed701a021966c4  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  9210         -            1
```

```powershell
python telemetry_api_client.py replay replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed --since 2026-08-19T13:04:38.028+08:00 --until 2026-08-19T13:07:13.567+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Replay telemetry exactly correlated by the replay execution ID.

Field           Value                                                    
--------------  ---------------------------------------------------------
Scope           -                                                        
Service         -                                                        
Correlation ID  replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed
Logs            3                                                        
Traces          3                                                        

METRICS
Name                   Unit         Points  Minimum  Maximum  Latest   Latest time                  
---------------------  -----------  ------  -------  -------  -------  -----------------------------
cpu                    percent      11      4.97555  8.65651  5.04427  2026-08-19T13:07:08.028+08:00
container_memory       MiB          11      211.152  523.109  363.426  2026-08-19T13:07:08.028+08:00
jvm_heap               percent      11      38.2491  50.0443  50.0443  2026-08-19T13:07:08.028+08:00
database_availability  boolean      11      1        1        1        2026-08-19T13:07:08.028+08:00
database_connections   connections  11      17       18       17       2026-08-19T13:07:08.028+08:00

LOGS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-19T13:06:50.991+08:00  INFO   -         2026-08-19 05:06:50.988 - INFO 1 [replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed] [ default] --- [nio-8443...
2026-08-19T13:06:50.571+08:00  INFO   -         2026-08-19 05:06:50.570 - INFO 1 [replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed] [ default] --- [io-8443-...
2026-08-19T13:06:50.208+08:00  INFO   -         2026-08-19 05:06:50.204 - INFO 1 [replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed] [ default] --- [nio-8443...

TRACES
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-19T13:06:50.778+08:00  08cc689814d4578be75500467eeee111  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  502          -            1                 
2026-08-19T13:06:50.547+08:00  79df8c302bf9db041e1c0d96e657638a  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  197          -            1                 
2026-08-19T13:06:49.970+08:00  bdf9dde228869d905fb23dae68889546  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  532          -            1
```

#### 重点指标：database

```powershell
python telemetry_api_client.py database --since 2026-08-19T13:04:38.028+08:00 --until 2026-08-19T13:07:13.567+08:00 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Whether the PostgreSQL exporter can reach the database.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_availability                                                                                                 
unit    boolean                                                                                                                 
start   2026-08-19T13:04:38.028+08:00                                                                                           
end     2026-08-19T13:07:13.567+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit     Points  Minimum  Maximum  Latest  Latest time                  
-----------------------  -------  ------  -------  -------  ------  -----------------------------
postgresql_availability  boolean  11      1        1        1       2026-08-19T13:07:08.028+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-19T13:04:38.028+08:00  1      true 
2026-08-19T13:04:53.028+08:00  1      true 
2026-08-19T13:05:08.028+08:00  1      true 
2026-08-19T13:05:23.028+08:00  1      true 
2026-08-19T13:05:38.028+08:00  1      true 
2026-08-19T13:05:53.028+08:00  1      true 
2026-08-19T13:06:08.028+08:00  1      true 
2026-08-19T13:06:23.028+08:00  1      true 
2026-08-19T13:06:38.028+08:00  1      true 
2026-08-19T13:06:53.028+08:00  1      true 
2026-08-19T13:07:08.028+08:00  1      true
```

### 完整 Trace

#### 回归阶段 `7ce129ea96d0b24428ed701a021966c4`

```powershell
python telemetry_api_client.py trace 7ce129ea96d0b24428ed701a021966c4 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  20   

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T13:06:06.813+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  9210.71      Vx/cjCuOUCE=  -             
2026-08-19T13:06:06.932+08:00  fineract-replay-unified  SELECT fineract_tenants                                          1.24859      Ie5lr9ux6KQ=  Vx/cjCuOUCE=  
2026-08-19T13:06:06.935+08:00  fineract-replay-unified  SELECT fineract_tenants                                          13.5644      duY+9vXzwp4=  Vx/cjCuOUCE=  
2026-08-19T13:06:06.950+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      15.2773      lozwPW7aTj0=  Vx/cjCuOUCE=  
2026-08-19T13:06:06.952+08:00  fineract-replay-unified  SELECT fineract_default                                          11.4269      BPeoY/BCqnE=  lozwPW7aTj0=  
2026-08-19T13:06:06.963+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          1.11508      X/zwjdf0l48=  lozwPW7aTj0=  
2026-08-19T13:06:07.033+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             125.115      WYVE4/1eJ30=  Vx/cjCuOUCE=  
2026-08-19T13:06:07.048+08:00  fineract-replay-unified  SELECT fineract_default                                          26.8164      dcirOzbZ/j4=  WYVE4/1eJ30=  
2026-08-19T13:06:07.119+08:00  fineract-replay-unified  SELECT fineract_default                                          15.8971      Dj5YOOHkOiM=  WYVE4/1eJ30=  
2026-08-19T13:06:07.206+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              31.7201      5CWiLvarRvQ=  Vx/cjCuOUCE=  
2026-08-19T13:06:07.220+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      15.0829      kEeBL52QVQg=  5CWiLvarRvQ=  
2026-08-19T13:06:08.470+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      7.316        CeYSFln2+3o=  Vx/cjCuOUCE=  
2026-08-19T13:06:08.472+08:00  fineract-replay-unified  SELECT fineract_default                                          4.53643      +kx/tX9Bn24=  CeYSFln2+3o=  
2026-08-19T13:06:08.477+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.207159     Or4zHm8D4a8=  CeYSFln2+3o=  
2026-08-19T13:06:09.697+08:00  fineract-replay-unified  SELECT fineract_default                                          0.902453     BZZXbmsa/6w=  Vx/cjCuOUCE=  
2026-08-19T13:06:09.725+08:00  fineract-replay-unified  SELECT fineract_default                                          1205.06      YEVaBLrAhpY=  Vx/cjCuOUCE=  
2026-08-19T13:06:14.299+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      5.0364       1VlFjSwrB7g=  Vx/cjCuOUCE=  
2026-08-19T13:06:14.300+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          1.72868      GGWTjuizq/8=  1VlFjSwrB7g=  
2026-08-19T13:06:15.272+08:00  fineract-replay-unified  SELECT fineract_default                                          1.72945      5DpfKlz6EOw=  Vx/cjCuOUCE=  
2026-08-19T13:06:15.275+08:00  fineract-replay-unified  SELECT fineract_default.m_calendar_history                       13.0011      oL9o0msu3yM=  Vx/cjCuOUCE=
```

#### 修复阶段 `bdf9dde228869d905fb23dae68889546`

```powershell
python telemetry_api_client.py trace bdf9dde228869d905fb23dae68889546 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  17   

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-19T13:06:49.970+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  532.51       1+3ZJwS7K88=  -             
2026-08-19T13:06:49.984+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.270658     Hd/7Z/k+TbE=  1+3ZJwS7K88=  
2026-08-19T13:06:49.984+08:00  fineract-replay-unified  SELECT fineract_tenants                                          2.70606      xL6lJG9kHio=  1+3ZJwS7K88=  
2026-08-19T13:06:49.992+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      48.4623      tiA6BbskYzE=  1+3ZJwS7K88=  
2026-08-19T13:06:49.994+08:00  fineract-replay-unified  SELECT fineract_default                                          21.7518      g6YWOKEW3Yc=  tiA6BbskYzE=  
2026-08-19T13:06:50.018+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          22.2929      whfgiF3VGks=  tiA6BbskYzE=  
2026-08-19T13:06:50.043+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             140.244      wZcAP+nOaoM=  1+3ZJwS7K88=  
2026-08-19T13:06:50.046+08:00  fineract-replay-unified  SELECT fineract_default                                          117.587      qMr+1msGE3s=  wZcAP+nOaoM=  
2026-08-19T13:06:50.165+08:00  fineract-replay-unified  SELECT fineract_default                                          16.2898      u7qcI4pCiBg=  wZcAP+nOaoM=  
2026-08-19T13:06:50.185+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              14.1744      P81RnPSzd+A=  1+3ZJwS7K88=  
2026-08-19T13:06:50.186+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      12.5755      9wY7l8FtQ60=  P81RnPSzd+A=  
2026-08-19T13:06:50.243+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      4.96774      dN4SCyUKOgs=  1+3ZJwS7K88=  
2026-08-19T13:06:50.247+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.989387     ySS3cF/hHWw=  dN4SCyUKOgs=  
2026-08-19T13:06:50.261+08:00  fineract-replay-unified  SELECT fineract_default                                          53.875       GRx1Yr13Bw4=  1+3ZJwS7K88=  
2026-08-19T13:06:50.320+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.95636      ZDKH7nzeZoE=  1+3ZJwS7K88=  
2026-08-19T13:06:50.321+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.185578     nnXhlpy3zqw=  ZDKH7nzeZoE=  
2026-08-19T13:06:50.471+08:00  fineract-replay-unified  SELECT fineract_default.m_calendar_history                       4.70948      BHhDH6CCclU=  1+3ZJwS7K88=
```

### 数据库 / SQL / EXPLAIN / 索引元数据证据

#### 当前表定义与索引状态（`table-detail`）

```powershell
python telemetry_api_client.py table-detail m_calendar_instance --schema public --api-url http://1.14.96.57:8787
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
Estimated Rows        4999992
Live Rows             0
Dead Rows             0
Sequential Scans      0
Sequential Rows Read  0
Index Scans           124
Index Rows Fetched    4
Table Size Bytes      301178880
Indexes Size Bytes    302080000
Total Size Bytes      603357184
Table Size Mib        287.227
Indexes Size Mib      288.086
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

该查询反映回放结束后的 fixed 状态：复合索引存在、`Valid=true`、`Ready=true`，且列顺序明确为 `entity_id` → `entity_type_enum`。回归阶段缺失索引的状态仍由下方保存的 `regression-table-detail.json` 给出。

#### `regression-plan.txt`

```text
Sort  (cost=69033.20..69033.21 rows=1 width=66) (actual time=1841.965..1926.428 rows=1.00 loops=1)
  Sort Key: c.start_date
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=2403 read=34367 dirtied=6765 written=9824
  ->  Nested Loop  (cost=1000.28..69033.19 rows=1 width=66) (actual time=1841.413..1926.418 rows=1.00 loops=1)
        Buffers: shared hit=2403 read=34367 dirtied=6765 written=9824
        ->  Nested Loop  (cost=1000.14..69024.64 rows=1 width=74) (actual time=1841.409..1926.413 rows=1.00 loops=1)
              Buffers: shared hit=2401 read=34367 dirtied=6765 written=9824
              ->  Nested Loop  (cost=1000.00..69016.10 rows=1 width=82) (actual time=1841.384..1926.387 rows=1.00 loops=1)
                    Join Filter: (c.id = ci.calendar_id)
                    Rows Removed by Join Filter: 1
                    Buffers: shared hit=2399 read=34367 dirtied=6765 written=9824
                    ->  Gather  (cost=1000.00..69015.05 rows=1 width=26) (actual time=1841.371..1926.372 rows=1.00 loops=1)
                          Workers Planned: 2
                          Workers Launched: 2
                          Buffers: shared hit=2398 read=34367 dirtied=6765 written=9824
                          ->  Parallel Seq Scan on m_calendar_instance ci  (cost=0.00..68014.95 rows=1 width=26) (actual time=1638.814..1638.815 rows=0.33 loops=3)
                                Filter: ((entity_id = '9005000000'::bigint) AND (entity_type_enum = 1))
                                Rows Removed by Filter: 1666667
                                Buffers: shared hit=2398 read=34367 dirtied=6765 written=9824
                    ->  Seq Scan on m_calendar c  (cost=0.00..1.02 rows=2 width=64) (actual time=0.008..0.009 rows=2.00 loops=1)
                          Buffers: shared hit=1
              ->  Index Only Scan using m_appuser_pkey on m_appuser creating_user  (cost=0.14..8.16 rows=1 width=8) (actual time=0.022..0.022 rows=1.00 loops=1)
                    Index Cond: (id = c.created_by)
                    Heap Fetches: 1
                    Index Searches: 1
                    Buffers: shared hit=2
        ->  Index Only Scan using m_appuser_pkey on m_appuser updating_user  (cost=0.14..8.16 rows=1 width=8) (actual time=0.002..0.002 rows=1.00 loops=1)
              Index Cond: (id = c.last_modified_by)
              Heap Fetches: 1
              Index Searches: 1
              Buffers: shared hit=2
Planning:
  Buffers: shared hit=107 read=3
Planning Time: 3.109 ms
Execution Time: 1926.471 ms
```

#### `fixed-plan.txt`

```text
Sort  (cost=26.60..26.61 rows=1 width=66) (actual time=0.414..0.415 rows=1.00 loops=1)
  Sort Key: c.start_date
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=11 read=1
  ->  Nested Loop  (cost=0.71..26.59 rows=1 width=66) (actual time=0.408..0.410 rows=1.00 loops=1)
        Buffers: shared hit=11 read=1
        ->  Nested Loop  (cost=0.57..18.05 rows=1 width=74) (actual time=0.406..0.407 rows=1.00 loops=1)
              Buffers: shared hit=9 read=1
              ->  Nested Loop  (cost=0.43..9.50 rows=1 width=82) (actual time=0.400..0.402 rows=1.00 loops=1)
                    Join Filter: (c.id = ci.calendar_id)
                    Rows Removed by Join Filter: 1
                    Buffers: shared hit=7 read=1
                    ->  Index Scan using idx_m_calendar_instance_entity_id_entity_type on m_calendar_instance ci  (cost=0.43..8.45 rows=1 width=26) (actual time=0.391..0.392 rows=1.00 loops=1)
                          Index Cond: ((entity_id = '9005000000'::bigint) AND (entity_type_enum = 1))
                          Index Searches: 1
                          Buffers: shared hit=6 read=1
                    ->  Seq Scan on m_calendar c  (cost=0.00..1.02 rows=2 width=64) (actual time=0.005..0.005 rows=2.00 loops=1)
                          Buffers: shared hit=1
              ->  Index Only Scan using m_appuser_pkey on m_appuser creating_user  (cost=0.14..8.16 rows=1 width=8) (actual time=0.004..0.005 rows=1.00 loops=1)
                    Index Cond: (id = c.created_by)
                    Heap Fetches: 1
                    Index Searches: 1
                    Buffers: shared hit=2
        ->  Index Only Scan using m_appuser_pkey on m_appuser updating_user  (cost=0.14..8.16 rows=1 width=8) (actual time=0.001..0.001 rows=1.00 loops=1)
              Index Cond: (id = c.last_modified_by)
              Heap Fetches: 1
              Index Searches: 1
              Buffers: shared hit=2
Planning:
  Buffers: shared hit=45 read=2
Planning Time: 5.028 ms
Execution Time: 1.013 ms
```

#### `regression-table-detail.json`

```text
{
  "description": "Read-only PostgreSQL table definition, indexes, constraints, and statistics.",
  "table": {
    "schema_name": "public",
    "table_name": "m_calendar_instance",
    "table_type": "BASE TABLE"
  },
  "columns": [
    {
      "name": "id",
      "ordinal_position": 1,
      "data_type": "bigint",
      "nullable": false,
      "default_value": null
    },
    {
      "name": "calendar_id",
      "ordinal_position": 2,
      "data_type": "bigint",
      "nullable": false,
      "default_value": null
    },
    {
      "name": "entity_id",
      "ordinal_position": 3,
      "data_type": "bigint",
      "nullable": false,
      "default_value": null
    },
    {
      "name": "entity_type_enum",
      "ordinal_position": 4,
      "data_type": "smallint",
      "nullable": false,
      "default_value": null
    }
  ],
  "indexes": [
    {
      "index_name": "m_calendar_instance_pkey",
      "unique": true,
      "primary_key": true,
      "method": "btree",
      "valid": true,
      "ready": true,
      "columns": [
        "id"
      ],
      "predicate": null,
      "definition": "CREATE UNIQUE INDEX m_calendar_instance_pkey ON public.m_calendar_instance USING btree (id)"
    },
    {
      "index_name": "FK_m_calendar_m_calendar_instance",
      "unique": false,
      "primary_key": false,
      "method": "btree",
      "valid": true,
      "ready": true,
      "columns": [
        "calendar_id"
      ],
      "predicate": null,
      "definition": "CREATE INDEX \"FK_m_calendar_m_calendar_instance\" ON public.m_calendar_instance USING btree (calendar_id)"
    }
  ],
  "constraints": [
    {
      "name": "FK_m_calendar_m_calendar_instance",
      "type": "FOREIGN KEY",
      "definition": "FOREIGN KEY (calendar_id) REFERENCES m_calendar(id) ON UPDATE RESTRICT ON DELETE RESTRICT"
    },
    {
      "name": "m_calendar_instance_calendar_id_not_null",
      "type": "NOT NULL",
      "definition": "NOT NULL calendar_id"
    },
    {
      "name": "m_calendar_instance_entity_id_not_null",
      "type": "NOT NULL",
      "definition": "NOT NULL entity_id"
    },
    {
      "name": "m_calendar_instance_entity_type_enum_not_null",
      "type": "NOT NULL",
      "definition": "NOT NULL entity_type_enum"
    },
    {
      "name": "m_calendar_instance_id_not_null",
      "type": "NOT NULL",
      "definition": "NOT NULL id"
    },
    {
      "name": "m_calendar_instance_pkey",
      "type": "PRIMARY KEY",
      "definition": "PRIMARY KEY (id)"
    }
  ],
  "statistics": {
    "estimated_rows": 4999992,
    "live_rows": 0,
    "dead_rows": 0,
    "sequential_scans": 12,
    "sequential_rows_read": 20000004,
    "index_scans": 0,
    "index_rows_fetched": 0,
    "table_size_bytes": 301178880,
    "indexes_size_bytes": 144564224,
    "total_size_bytes": 445841408,
    "table_size_mib": "287.227",
    "indexes_size_mib": "137.867",
    "total_size_mib": "425.188",
    "last_analyze": null,
    "last_autoanalyze": null,
    "last_vacuum": null,
    "last_autovacuum": null
  }
}
```

#### `fixed-table-detail.json`

```text
{
  "description": "Read-only PostgreSQL table definition, indexes, constraints, and statistics.",
  "table": {
    "schema_name": "public",
    "table_name": "m_calendar_instance",
    "table_type": "BASE TABLE"
  },
  "columns": [
    {
      "name": "id",
      "ordinal_position": 1,
      "data_type": "bigint",
      "nullable": false,
      "default_value": null
    },
    {
      "name": "calendar_id",
      "ordinal_position": 2,
      "data_type": "bigint",
      "nullable": false,
      "default_value": null
    },
    {
      "name": "entity_id",
      "ordinal_position": 3,
      "data_type": "bigint",
      "nullable": false,
      "default_value": null
    },
    {
      "name": "entity_type_enum",
      "ordinal_position": 4,
      "data_type": "smallint",
      "nullable": false,
      "default_value": null
    }
  ],
  "indexes": [
    {
      "index_name": "m_calendar_instance_pkey",
      "unique": true,
      "primary_key": true,
      "method": "btree",
      "valid": true,
      "ready": true,
      "columns": [
        "id"
      ],
      "predicate": null,
      "definition": "CREATE UNIQUE INDEX m_calendar_instance_pkey ON public.m_calendar_instance USING btree (id)"
    },
    {
      "index_name": "FK_m_calendar_m_calendar_instance",
      "unique": false,
      "primary_key": false,
      "method": "btree",
      "valid": true,
      "ready": true,
      "columns": [
        "calendar_id"
      ],
      "predicate": null,
      "definition": "CREATE INDEX \"FK_m_calendar_m_calendar_instance\" ON public.m_calendar_instance USING btree (calendar_id)"
    },
    {
      "index_name": "idx_m_calendar_instance_entity_id_entity_type",
      "unique": false,
      "primary_key": false,
      "method": "btree",
      "valid": true,
      "ready": true,
      "columns": [
        "entity_id",
        "entity_type_enum"
      ],
      "predicate": null,
      "definition": "CREATE INDEX idx_m_calendar_instance_entity_id_entity_type ON public.m_calendar_instance USING btree (entity_id, entity_type_enum)"
    }
  ],
  "constraints": [
    {
      "name": "FK_m_calendar_m_calendar_instance",
      "type": "FOREIGN KEY",
      "definition": "FOREIGN KEY (calendar_id) REFERENCES m_calendar(id) ON UPDATE RESTRICT ON DELETE RESTRICT"
    },
    {
      "name": "m_calendar_instance_calendar_id_not_null",
      "type": "NOT NULL",
      "definition": "NOT NULL calendar_id"
    },
    {
      "name": "m_calendar_instance_entity_id_not_null",
      "type": "NOT NULL",
      "definition": "NOT NULL entity_id"
    },
    {
      "name": "m_calendar_instance_entity_type_enum_not_null",
      "type": "NOT NULL",
      "definition": "NOT NULL entity_type_enum"
    },
    {
      "name": "m_calendar_instance_id_not_null",
      "type": "NOT NULL",
      "definition": "NOT NULL id"
    },
    {
      "name": "m_calendar_instance_pkey",
      "type": "PRIMARY KEY",
      "definition": "PRIMARY KEY (id)"
    }
  ],
  "statistics": {
    "estimated_rows": 4999992,
    "live_rows": 0,
    "dead_rows": 0,
    "sequential_scans": 0,
    "sequential_rows_read": 0,
    "index_scans": 1,
    "index_rows_fetched": 1,
    "table_size_bytes": 301178880,
    "indexes_size_bytes": 302080000,
    "total_size_bytes": 603357184,
    "table_size_mib": "287.227",
    "indexes_size_mib": "288.086",
    "total_size_mib": "575.406",
    "last_analyze": null,
    "last_autoanalyze": null,
    "last_vacuum": null,
    "last_autovacuum": null
  }
}
```

#### `summary.json`

```text
{
  "replay": "FINERACT-2081",
  "started_at": "2026-08-19T13:04:38.467+08:00",
  "ended_at": "2026-08-19T13:07:12.355+08:00",
  "correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745",
  "regression_correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression",
  "fixed_correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed",
  "fixture_rows": 5000000,
  "observation_seconds": 20,
  "target_entity_id": 9005000000,
  "index": "idx_m_calendar_instance_entity_id_entity_type",
  "regression_table_stats": {
    "seq_scan": 12,
    "idx_scan": 0,
    "seq_tup_read": 20000004,
    "idx_tup_fetch": 0
  },
  "fixed_table_stats": {
    "seq_scan": 0,
    "idx_scan": 1,
    "seq_tup_read": 0,
    "idx_tup_fetch": 1
  },
  "regression_indexes": [
    "m_calendar_instance_pkey",
    "FK_m_calendar_m_calendar_instance"
  ],
  "fixed_indexes": [
    "m_calendar_instance_pkey",
    "FK_m_calendar_m_calendar_instance",
    "idx_m_calendar_instance_entity_id_entity_type"
  ],
  "requests": [
    {
      "phase": "regression",
      "request": 1,
      "http_status": 200,
      "duration_ms": 9313.449,
      "response_bytes": 2290,
      "correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression"
    },
    {
      "phase": "regression",
      "request": 2,
      "http_status": 200,
      "duration_ms": 1680.795,
      "response_bytes": 2290,
      "correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression"
    },
    {
      "phase": "regression",
      "request": 3,
      "http_status": 200,
      "duration_ms": 1585.445,
      "response_bytes": 2290,
      "correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-regression"
    },
    {
      "phase": "fixed",
      "request": 1,
      "http_status": 200,
      "duration_ms": 588.114,
      "response_bytes": 2290,
      "correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed"
    },
    {
      "phase": "fixed",
      "request": 2,
      "http_status": 200,
      "duration_ms": 241.608,
      "response_bytes": 2290,
      "correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed"
    },
    {
      "phase": "fixed",
      "request": 3,
      "http_status": 200,
      "duration_ms": 535.641,
      "response_bytes": 2290,
      "correlation_id": "replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745-fixed"
    }
  ]
}
```

### 回放中实际观察到的现象

**Observed symptom：** 500 万行：20,000,004 次顺序读取 → 1 次索引扫描；API 9.313 s → 0.588 s（首请求）。

**Historical root cause：** 以 PR #4390 / 710ba39d9 的历史代码变更为依据；上述指标/Trace 证明受影响路径与运行时症状，不单独证明源码根因。

**为何一致：** correlation ID 将本轮业务请求、日志、Trace 与同一窗口的资源/数据库指标绑定；代表 Trace 的 operation/span 或 SQL 证据落在历史修复涉及的子系统。

### 诊断链

`缺失复合索引 / 全表扫描` → `V3 时间窗口` → `replay-v3-2081-bcb833c4-e5ba-4919-b6da-3f3be31fc745` → `代表 Trace 7ce129ea96d0b24428ed701a021966c4` → `历史 PR PR #4390 / 710ba39d9`。

### 解释边界

单次受控 VPS 结果受 1C/2G 主机、JIT、缓存和共享负载影响；应结合历史修复、重复试验与对照阶段解释，不能只依据一个峰值。

## 6. FINERACT-2390：V2 与 V3 Selector 对照

| Evidence | V2（旧统一二进制） | V3（selector 隔离） |
|---|---|---|
| 2390 时的 1981 memoization | 回归同时激活，memoization 关闭 | 保留/启用 |
| 请求结果 | 达到 3600 s 边界仍未形成完成 Trace | 约 30.225 s 后 HTTP 500 |
| LoopGuard exception | 未到达/未导出 | `Loop exceeded 2400 iterations. Possible infinite loop.` |
| target Trace | 无完成目标 Trace | `57c21cbd1f5ae229b2b058b19fdd72a6` |
| Java source | 无 | `LoopGuard.runSafeDoWhileLoop(LoopGuard.java:41)` 起共 36 个 Fineract frames |
| CPU | 长时间交叉放大，旧数据不作为 V3 指标 | V3 峰值 55.0547% |

结论：V3 恢复了历史上有界的 LoopGuard 失败。它不是“让 2390 通过”，而是消除了 1981 回归对每轮 EMI 计算的非历史性放大，使 2390 自身的缺陷能够在可恢复窗口内被观测。

## 7. Java Source Coverage

| Replay | Exception/Error Trace | Source Frames | 首个有用 Fineract frame | 说明 |
|---|---|---|---|---|
| FINERACT-2390 | 是 | 是 | `LoopGuard.runSafeDoWhileLoop:41` | 20/36 默认显示 |
| FINERACT-2665 | 是 | 是 | `InterestMethod.fromInt:45` | 20/27 默认显示 |
| FINERACT-1909 | 业务 409/死锁 | 是 | `SavingsAccountDomainServiceJpa.saveTransactionToGenerateTransactionId:256` | 子 JPA/JDBC span 记录 deadlock；默认显示 20/38 或 20/40 frames |
| FINERACT-2668 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-2111 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-1678 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-1724 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-1981 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-2234 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-1926 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-1495 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-2559 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-2348 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-2181 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-2455 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |
| FINERACT-2081 | 否（性能/数据库场景） | 否 | - | 正常 Trace/SQL/指标为有效证据，不虚构异常栈 |

## 8. 跨场景可观测性比较

| Replay | Primary abnormal metric | Strongest secondary evidence | Diagnostic path |
|---|---|---|---|
| FINERACT-2390 | CPU / 长请求 / 循环保护 | LoopGuard 在 2400 次后抛异常；目标 POST 30.225 s；CPU 峰值 55.05% | correlation → Trace/SQL/log → PR #5108 / b32837e9b |
| FINERACT-2665 | HTTP 500 / 空指针 | 贷款修改返回 HTTP 500；NPE 位于 InterestMethod.fromInt:45 | correlation → Trace/SQL/log → PR #6059 / 9ceb65fda |
| FINERACT-2668 | JVM Heap / 工作集增长 | 300 客户、30 活跃贷款、4 路模板下载；下载阶段约 31.5 s，Heap/工作集明显增长 | correlation → Trace/SQL/log → PR #6071 / ca99db60b |
| FINERACT-2111 | N+1 SQL / HTTP 延迟 | 60 次还款后读取贷款；66 条相关 Trace，目标 GET 981 ms | correlation → Trace/SQL/log → PR #3997 / bd19f28cb |
| FINERACT-1678 | 逐贷款逾期重算 | 100 次逾期计算；服务端 76 ms，端到端 401.635 ms | correlation → Trace/SQL/log → PR #2542 / 950f6489f |
| FINERACT-1724 | JMS Session 生命周期泄漏 | 200×4×1024 消息负载；请求 9.05 s，Heap 从 365,819,424 增至 382,175,416 B | correlation → Trace/SQL/log → PR #3081 / f0d2e9326 |
| FINERACT-1981 | 重复摊销计算 / 长请求 | 独立 selector 下贷款请求最长 16.728 s，暴露重复摊销计算 | correlation → Trace/SQL/log → PR #4103 / f94e293d1 |
| FINERACT-2234 | 贷款交易全量加载 | 100 次交易读取；HTTP 23.711 s，Heap 从 389,026,960 增至 415,497,408 B | correlation → Trace/SQL/log → PR #4770 / cb6a15c3d |
| FINERACT-1926 | 报表 SQL / 顺序扫描 | 50,000 行夹具；报表 HTTP 2.266 s，Trace 2.209 s | correlation → Trace/SQL/log → PR #3848 / 60b4a618a |
| FINERACT-1495 | 储蓄计息批处理 / SQL 放大 | 20 个账户；批任务 1.379 s；关键外键检查 1,520 次 | correlation → Trace/SQL/log → PR #2027 / 1a9ab1960 |
| FINERACT-1909 | 数据库死锁 / 409 冲突 | 10 组对向批次产生 14 次死锁；7 组失败；单批 12.7–24.8 s | correlation → Trace/SQL/log → PR #3589 / ee79c58e1 |
| FINERACT-2559 | 冗余 Repository 查询 | 200 次调用；代表 Trace 2.377 s，呈现被丢弃查询的固定开销 | correlation → Trace/SQL/log → PR #5724 / ee8d0667e |
| FINERACT-2348 | 缺失索引 / 顺序扫描 | 25 万行：Seq Scan 36.913 ms → Index Scan 0.430 ms；API 1118.386 → 141.736 ms | correlation → Trace/SQL/log → PR #5085 / 334da61ed |
| FINERACT-2181 | JDBC 驱动性能回归 | 100 个关系夹具；JDBC 交叉引用 Trace 17.626 s | correlation → Trace/SQL/log → PR #4502 / 479248433 |
| FINERACT-2455 | SQL 计划形状膨胀 | IN 参数计划形状与 ANY(array) 对照；本轮 fixed 250 批次出现 57.797 s 异常离群值 | correlation → Trace/SQL/log → PR #5977 / 8edd05ca8 |
| FINERACT-2081 | 缺失复合索引 / 全表扫描 | 500 万行：20,000,004 次顺序读取 → 1 次索引扫描；API 9.313 s → 0.588 s（首请求） | correlation → Trace/SQL/log → PR #4390 / 710ba39d9 |

- **CPU-loop vs repeated recomputation：** 2390 由 LoopGuard exception/source 定位循环；1981 虽同样表现为长请求，却由 selector=`1981` 和还款期重复计算 Trace 识别。
- **内存压力 vs 资源泄漏：** 2668 是大批量模板对象图/并发下载；1724 是 JMS Session 生命周期。Heap/working set 相似时，operation 和 GC/资源路径用于区分。
- **N+1 vs 冗余查询：** 2111 的 SQL span 数随贷款交易增加；2559 是每次调用都执行但结果被丢弃的固定查询。
- **缺失索引 vs 报表 SQL：** 2081/2348 用 Seq Scan→Index Scan 与 EXPLAIN 对照；1926 的关键证据是报表 SQL/计划，不应只看 DB CPU。
- **死锁 vs 普通 HTTP 错误：** 1909 有 PostgreSQL deadlocks delta、409 lock/query conflict 和长批次；2665 是确定性的 500+NPE。
- **驱动回归 vs SQL 回归：** 2181 落在 pgjdbc metadata/cross-reference 路径；2455 则关注 SQL 参数形状、plans 与 planning time。

统一诊断流程为：`异常指标` → `时间窗口` → `correlation ID` → `Trace/日志/数据库证据` → `组件` → `源码` → `历史修复`。性能型场景不强求 Java exception；错误型场景才以 `source` 为强证据。

## 9. 复现命令约定

本文命令均使用 telemetry client 默认 terminal table 和默认 rows；未使用 `--format markdown`、`--rows 3/8/all`。Correlation 查询直接指向：

```powershell
python telemetry_api_client.py replay <CORRELATION_ID> --since <START> --until <END> --api-url http://1.14.96.57:8787
```

完整 Trace 和异常源码查询：

```powershell
python telemetry_api_client.py trace <TRACE_ID> --api-url http://1.14.96.57:8787
python telemetry_api_client.py source <TRACE_ID> --symbol-prefix org.apache.fineract --api-url http://1.14.96.57:8787
```

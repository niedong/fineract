# Apache Fineract 十六类历史回归回放与遥测分析报告

> 数据源：受控 VPS `ubuntu@1.14.96.57` 上的 `replay-unified`  
> 公网 telemetry API：`http://1.14.96.57:8787`（2026-08-18 验证 `/healthz` 为 HTTP 200）  
> 回放时间：2026-08-18（Asia/Shanghai，UTC+8）  
> CLI：默认 `table` 格式、默认前 20 行；正文不使用 `--format markdown` 或缩短 `--rows`。
> 本文全部遥测命令及其输出均已通过当前 `replay-unified` telemetry API 重新执行确认。

## 1. 执行摘要

本轮在 1 vCPU、约 2 GiB RAM 的受控 VPS 顺序执行 16 个历史回归。FINERACT-2390 的有界超时与 FINERACT-2665 的 HTTP 500 是预期回放结果；其余场景结束后 Fineract 仍健康，未发生 OOM 或容器重启。最终镜像为 `apache/fineract:replay-unified-v4-sixteen`，digest 为 `sha256:b8d86d603da741bed3a3a0914e0fe64d6e975831fd9d3cd5665f834e154557ef`。

| 回放 | 类型 | 历史根因 | 最强证据 | 修复 PR |
|---|---|---|---|---|
| FINERACT-2390 | CPU / 挂起 | EMI 状态不收敛 | 180 s 超时；CPU 58.64% | PR #5108 |
| FINERACT-2665 | HTTP 500 | nullable schedule enum | NPE source frames | PR #6059 |
| FINERACT-2668 | Heap | 全租户 XLSX 物化 | 733.516 MiB；44 s traces | PR #6071 |
| FINERACT-2111 | N+1 SQL | 逐交易查询 | 180 tx；1,657 ms | PR #3997 |
| FINERACT-1678 | 租户级查询 | per-loan 全租户 read | 100 次；145 commits/s | PR #2542 |
| FINERACT-1724 | JMS 资源 | Session 未关闭 | 28 s trace | PR #3081 |
| FINERACT-1981 | CPU 重算 | 公式无 memoization | 54.897 s | PR #4103 |
| FINERACT-2234 | 对象物化 | 完整交易集合过滤 | 100 次；1,967 ms | PR #4770 |
| FINERACT-1926 | 报表 SQL | 低效 join/aggregation | 10.338 s；51k rows | PR #3848 |
| FINERACT-1495 | JPA batch | 重实体逐账户持久化 | 87.923 s；380 INSERT | PR #2027 |
| FINERACT-1909 | Deadlock | 缺少重试 | deadlock +18 | PR #3589 |
| FINERACT-2559 | 冗余 SQL | 丢弃查询结果 | 200 reads | PR #5724 |
| FINERACT-2348 | 缺索引 | mapping 外键列无索引 | 98.230→0.412 ms | PR #5085 |
| FINERACT-2181 | JDBC 依赖 | pgjdbc 42.7.5 | 31.034 s metadata | PR #4502 |
| FINERACT-2455 | Plan shape | 变长 IN | 5 batch sizes | PR #5977 |
| FINERACT-2081 | 缺复合索引 | Calendar Seq Scan | 20M rows；3311→0.615 ms | PR #4390 |

## 2. 回放标识

| 回放 | 开始 | 结束 | Correlation ID | 代表 Trace |
|---|---|---|---|---|
| FINERACT-2390 | 2026-08-18T16:59:35.415+08:00 | 2026-08-18T17:03:43.359+08:00 | `replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae` | `无已完成目标 trace` |
| FINERACT-2665 | 2026-08-18T17:03:54.454+08:00 | 2026-08-18T17:06:39.386+08:00 | `replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232` | `42eacb59636419669a009b4f7a5a2ebb` |
| FINERACT-2668 | 2026-08-18T17:06:57.856+08:00 | 2026-08-18T17:15:36.046+08:00 | `replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970` | `3ad754b41425277947c21c123372e666` |
| FINERACT-2111 | 2026-08-18T17:19:03.070+08:00 | 2026-08-18T17:23:22.540+08:00 | `replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30` | `bac27d46da6aa938f472358a6b3687d1` |
| FINERACT-1678 | 2026-08-18T17:26:39.717+08:00 | 2026-08-18T17:26:50.845+08:00 | `replay-1678-4c04a35e-d552-43bd-bb63-2ed76bcdf396-regression` | `无匹配项` |
| FINERACT-1724 | 2026-08-18T17:28:03.152+08:00 | 2026-08-18T17:28:33.201+08:00 | `replay-1724-49d4bc9c-9d53-491b-94dd-4b99b6c7b44a-regression` | `7259e4f9722b2c64ddccd91773b9c8c3` |
| FINERACT-1981 | 2026-08-18T17:29:07.161+08:00 | 2026-08-18T17:30:16.933+08:00 | `replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression` | `b703198956d863f0d3684c0d7d66c848` |
| FINERACT-2234 | 2026-08-18T17:30:47.800+08:00 | 2026-08-18T17:30:50.361+08:00 | `replay-2234-2aed7169-e924-49b2-beb7-ceba3c335cd0-regression` | `b3f153d12f9e821ba8a03147f617728f` |
| FINERACT-1926 | 2026-08-18T17:31:19.761+08:00 | 2026-08-18T17:31:51.254+08:00 | `replay-1926-0ddfc372-5206-402c-8eea-331c2739df68-regression` | `ff3ecd8feaf07b498b5801c0f8c0f9c6` |
| FINERACT-1495 | 2026-08-18T17:32:20.278+08:00 | 2026-08-18T17:35:04.147+08:00 | `replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788` | `bf4da2c5d9855740b94f99d927263cdf` |
| FINERACT-1909 | 2026-08-18T17:36:44.194+08:00 | 2026-08-18T17:37:25.568+08:00 | `replay-1909-c36bc490-b81c-4409-987b-6477b97f712a` | `08bcf329478f8a94509e0a96fb7f7422` |
| FINERACT-2559 | 2026-08-18T17:37:33.168+08:00 | 2026-08-18T17:37:35.985+08:00 | `replay-2559-8893345f-5597-4e6e-b636-6b9ff22eade5` | `a802443c12fd450bf2535d960e868e3d` |
| FINERACT-2348 | 2026-08-18T17:45:56.330+08:00 | 2026-08-18T17:46:23.918+08:00 | `base replay-2348-538c154a-821f-4998-9394-db9f46c53a22；regression/fixed 后缀` | `回归 b37bceed7dd5c30dba5137bf3fce3712；修复 653a9cceba35f0f99629cbadcc4e3323` |
| FINERACT-2181 | 2026-08-18T17:39:10.380+08:00 | 2026-08-18T17:39:44.382+08:00 | `replay-2181-a01a995d-dbe2-4176-8f7b-d77a8d70faa4-regression` | `ad6b714e18103b2f007af66c685cd373` |
| FINERACT-2455 | 2026-08-18T17:40:14.688+08:00 | 2026-08-18T17:40:44.364+08:00 | `replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16` | `6f4443c3a14da034157130e26c9d833f` |
| FINERACT-2081 | 2026-08-18T17:40:49.420+08:00 | 2026-08-18T17:44:47.368+08:00 | `base replay-2081-261bb509-53bc-4650-aa59-5845d1c3e211；regression/fixed 后缀` | `回归 2eb7a4b3dca147e3eafc7238105f919b；修复 6d74faa62cacb2bd103711232bf79ed8` |

指标说明运行症状；trace/log/database 说明参与的请求或子系统；历史 PR/diff 才建立源代码根因。空 trace、短窗口未上涨或 Prometheus 未采到尖峰均按实际结果保留。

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

### 回放标识

- 开始：`2026-08-18T16:59:35.415+08:00`
- 结束：`2026-08-18T17:03:43.359+08:00`
- Correlation：`replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae`
- Trace：`无已完成目标 trace`

### 遥测查询与实际输出

#### CPU

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T16:59:35+08:00" --until "2026-08-18T17:03:43+08:00" --step 15s
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-18T16:59:35.000+08:00                            
end     2026-08-18T17:03:43.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  17      44.9454  58.6382  58.6382  2026-08-18T17:03:35.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T16:59:35.000+08:00  50.0759  true 
2026-08-18T16:59:50.000+08:00  49.4939  true 
2026-08-18T17:00:05.000+08:00  47.5949  true 
2026-08-18T17:00:20.000+08:00  46.6483  true 
2026-08-18T17:00:35.000+08:00  45.2298  true 
2026-08-18T17:00:50.000+08:00  44.9454  true 
2026-08-18T17:01:05.000+08:00  45.6787  true 
2026-08-18T17:01:20.000+08:00  47.0701  true 
2026-08-18T17:01:35.000+08:00  48.3097  true 
2026-08-18T17:01:50.000+08:00  48.7368  true 
2026-08-18T17:02:05.000+08:00  49.857   true 
2026-08-18T17:02:20.000+08:00  51.6947  true 
2026-08-18T17:02:35.000+08:00  53.1469  true 
2026-08-18T17:02:50.000+08:00  54.5664  true 
2026-08-18T17:03:05.000+08:00  56.0796  true 
2026-08-18T17:03:20.000+08:00  57.1672  true 
2026-08-18T17:03:35.000+08:00  58.6382  true 
```

#### Correlation Trace

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T16:59:35+08:00" --until "2026-08-18T17:03:43+08:00" --correlation-id replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T16:59:35.000+08:00                                                                                           
end      2026-08-18T17:03:43.000+08:00                                                                                           
count    37                                                                                                                      
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2390-9ab8fa9b-67a9-46e2-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                            Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:03:42.619+08:00  d1f647b544acce9facf4f39596472ac7  fineract-replay-unified  PUT /fineract-provider/api/v1/jobs/{jobId}                144          {}           1                 
2026-08-18T17:03:42.218+08:00  bbbe18e6df8e0b9efcf0ebee52ef9a2d  fineract-replay-unified  GET /fineract-provider/api/v1/jobs                        241          {}           1                 
2026-08-18T17:03:41.974+08:00  4721581daf6b4c7e883a8f0ef653d189  fineract-replay-unified  POST /fineract-provider/api/v1/scheduler                  149          {}           1                 
2026-08-18T17:03:41.847+08:00  dd4ad4cfb5833bb66b783662ddd7cf76  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  18           {}           1                 
2026-08-18T17:03:41.717+08:00  5eb3e7621bdee58fe56546a1121b702d  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   50           {}           1                 
2026-08-18T17:03:41.604+08:00  0915bfefbd204e17d85cc6c5efa22be8  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  22           {}           1                 
2026-08-18T17:03:41.448+08:00  dd88aa4193d463f840d510b425bd7c83  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  40           {}           1                 
2026-08-18T17:03:41.017+08:00  692a7434a6cf3db29f5a3466d947d8dc  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   359          {}           1                 
2026-08-18T17:03:40.836+08:00  112d6b9ac696b1bfc9510e6896acd319  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  91           {}           1                 
2026-08-18T17:03:40.699+08:00  bd4619871dc78e5ccfaed44e599ad247  fineract-replay-unified  GET /fineract-provider/api/v1/businessdate/{type}         44           {}           1                 
2026-08-18T17:03:38.797+08:00  d6d9a30ca0f4de2dd4b84d56084b6ce6  fineract-replay-unified  POST /fineract-provider/api/v1/businessdate               1814         {}           1                 
2026-08-18T17:03:38.679+08:00  0fed43a3dee395bfae0e8593bcc9925d  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  21           {}           1                 
2026-08-18T17:03:37.545+08:00  2d02ab3233de2675fde8db888298b0c3  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   1505         {}           1                 
2026-08-18T17:03:35.491+08:00  d74e0a10e014e37d0f77c9fc47396d82  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  1979         {}           1                 
2026-08-18T17:00:33.667+08:00  e62a32e07da1230e2863c33b8f0b22f1  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                444          {}           1                 
2026-08-18T17:00:32.295+08:00  6e7fa62ddb95bc40800e2a94307c2616  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                1168         {}           1                 
2026-08-18T17:00:31.759+08:00  089ded1925607b3ded46672fa788f8c5  fineract-replay-unified  GET /fineract-provider/api/v1/clients/{clientId}          411          {}           1                 
2026-08-18T17:00:29.848+08:00  0039b8141bffa7138785c96669ded41d  fineract-replay-unified  POST /fineract-provider/api/v1/clients                    2012         {}           1                 
2026-08-18T17:00:29.552+08:00  dfe35f91ae3c32437bcae93158fa4ce5  fineract-replay-unified  GET /fineract-provider/api/v1/businessdate/{type}         174          {}           1                 
2026-08-18T17:00:29.134+08:00  43e440c01da968ce34bdbf2db4db08d7  fineract-replay-unified  POST /fineract-provider/api/v1/businessdate               321          {}           1                 

Showing 20 of 37 results.
```

#### Correlation 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T16:59:35+08:00" --until "2026-08-18T17:03:43+08:00" --correlation-id replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T16:59:35.000+08:00                                                                                           
end      2026-08-18T17:03:43.000+08:00                                                                                           
count    45                                                                                                                      
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:00:05.114+08:00  INFO   -         2026-08-18 09:00:05.094 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:00:08.085+08:00  INFO   -         2026-08-18 09:00:08.084 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:00:13.096+08:00  INFO   -         2026-08-18 09:00:13.089 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-30] ...
2026-08-18T17:00:15.877+08:00  INFO   -         2026-08-18 09:00:15.663 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-21] ...
2026-08-18T17:00:18.256+08:00  INFO   -         2026-08-18 09:00:18.255 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [nio-8443-exec-6] ...
2026-08-18T17:00:18.657+08:00  INFO   -         2026-08-18 09:00:18.656 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [nio-8443-exec-5] ...
2026-08-18T17:00:18.952+08:00  INFO   -         2026-08-18 09:00:18.951 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-20] ...
2026-08-18T17:00:19.875+08:00  INFO   -         2026-08-18 09:00:19.874 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:00:20.591+08:00  INFO   -         2026-08-18 09:00:20.590 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:00:21.075+08:00  INFO   -         2026-08-18 09:00:21.073 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:00:23.897+08:00  INFO   -         2026-08-18 09:00:23.896 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-29] ...
2026-08-18T17:00:24.065+08:00  INFO   -         2026-08-18 09:00:24.063 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:00:24.559+08:00  INFO   -         2026-08-18 09:00:24.541 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-30] ...
2026-08-18T17:00:24.761+08:00  INFO   -         2026-08-18 09:00:24.759 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:00:26.333+08:00  INFO   -         2026-08-18 09:00:26.333 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [nio-8443-exec-6] ...
2026-08-18T17:00:26.518+08:00  INFO   -         2026-08-18 09:00:26.517 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [nio-8443-exec-5] ...
2026-08-18T17:00:26.642+08:00  INFO   -         2026-08-18 09:00:26.642 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-20] ...
2026-08-18T17:00:26.913+08:00  INFO   -         2026-08-18 09:00:26.912 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:00:27.057+08:00  INFO   -         2026-08-18 09:00:27.057 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:00:27.220+08:00  INFO   -         2026-08-18 09:00:27.220 - INFO 1 [replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae] [ default] --- [io-8443-exec-14] ...

Showing 20 of 45 results.
```

#### Java 源码帧

先将同一 correlation ID 进一步限定到发生超时的贷款交易路由：

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T16:59:35+08:00" --until "2026-08-18T17:03:43+08:00" --correlation-id replay-2390-9ab8fa9b-67a9-46e2-809b-435df8feb9ae --http-method POST --route "/fineract-provider/api/v1/loans/{loanId}/transactions" --limit 1000
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T16:59:35.000+08:00
end      2026-08-18T17:03:43.000+08:00
count    0
scope    {"service":"fineract-replay-unified"}
filters  {"status":"any","http_status":null,"http_method":"POST","route":"/fineract-provider/api/v1/loans/{loanId}/transaction...

RESULTS
No results.

Showing 0 of 0 results; requested rows start at 1.
```

本轮没有可供 `source TRACE_ID` 使用的目标 trace ID，因此无法从本轮 Tempo 数据中提取 Java 源码帧。原因是目标 `POST` 在 180 秒边界仍未完成；OpenTelemetry 没有导出该请求的已完成根 span。上面的 37 条 correlation trace 属于准备和清理请求，不能用其中任意一个替代目标请求，否则会得到无关的源码帧。

历史代码证据仍将故障路径定位到 `ProgressiveEMICalculator.calculateLastUnpaidRepaymentPeriodEMI`；这是由 PR #5108 的生产代码差异确认的根因位置，不是本轮 trace 自动提取出的 Java frame。若后续需要稳定获得源码帧，回放应在服务端循环保护器抛出异常并完成 span 后结束，而不是仅由客户端超时中断等待。

### 回放中实际观察到的现象

目标 POST 在 180 秒边界超时；CPU 从约 45% 升至 58.64%。未完成请求没有根 trace，45 条相关日志与 CPU 窗口构成真实但不完整的证据。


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

### 回放标识

- 开始：`2026-08-18T17:03:54.454+08:00`
- 结束：`2026-08-18T17:06:39.386+08:00`
- Correlation：`replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232`
- Trace：`42eacb59636419669a009b4f7a5a2ebb`

### 遥测查询与实际输出

#### CPU

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T17:03:54+08:00" --until "2026-08-18T17:06:39+08:00" --step 15s
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-18T17:03:54.000+08:00                            
end     2026-08-18T17:06:39.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  12      47.5033  63.101   47.5033  2026-08-18T17:06:39.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:03:54.000+08:00  60.4188  true 
2026-08-18T17:04:09.000+08:00  62.2508  true 
2026-08-18T17:04:24.000+08:00  63.101   true 
2026-08-18T17:04:39.000+08:00  62.9316  true 
2026-08-18T17:04:54.000+08:00  61.3155  true 
2026-08-18T17:05:09.000+08:00  60.2257  true 
2026-08-18T17:05:24.000+08:00  58.1627  true 
2026-08-18T17:05:39.000+08:00  56.2505  true 
2026-08-18T17:05:54.000+08:00  53.6192  true 
2026-08-18T17:06:09.000+08:00  51.1431  true 
2026-08-18T17:06:24.000+08:00  48.3954  true 
2026-08-18T17:06:39.000+08:00  47.5033  true 
```

#### Trace 搜索

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:03:54+08:00" --until "2026-08-18T17:06:39+08:00" --correlation-id replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232 --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:03:54.000+08:00                                                                                           
end      2026-08-18T17:06:39.000+08:00                                                                                           
count    46                                                                                                                      
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2665-3c299c33-f632-4f98-a...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                            Duration Ms  Span Status                   Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------------------  -----------  ----------------------------  ------------------
2026-08-18T17:06:38.613+08:00  9d22157d6a00215f87631e88a5bbb5fa  fineract-replay-unified  PUT /fineract-provider/api/v1/jobs/{jobId}                158          {}                            1                 
2026-08-18T17:06:38.355+08:00  e0b2fd94a69aaa558b77b2c39b726e54  fineract-replay-unified  GET /fineract-provider/api/v1/jobs                        72           {}                            1                 
2026-08-18T17:06:38.238+08:00  0d2b2c49fcaf6e551d119690ef7ccb0b  fineract-replay-unified  POST /fineract-provider/api/v1/scheduler                  32           {}                            1                 
2026-08-18T17:06:38.105+08:00  91f0ae051fac0af2232987a682a0ef79  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  31           {}                            1                 
2026-08-18T17:06:37.945+08:00  5b77da060e72d8dbb5f2125af794624b  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   75           {}                            1                 
2026-08-18T17:06:37.838+08:00  1402b006da54de3037b0d8c0dabe1c24  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  27           {}                            1                 
2026-08-18T17:06:37.729+08:00  08022719a046a9de9e44da163e02ed7e  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  23           {}                            1                 
2026-08-18T17:06:37.528+08:00  ac723233d76d261e9171d5eed788a877  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   122          {}                            1                 
2026-08-18T17:06:37.409+08:00  a3f6a06b7446720e65b3a551a4444b6f  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  40           {}                            1                 
2026-08-18T17:06:37.255+08:00  d0a811acae6ca22e52a2b7e71e90717e  fineract-replay-unified  GET /fineract-provider/api/v1/businessdate/{type}         73           {}                            1                 
2026-08-18T17:06:35.991+08:00  70d43bdc855be5178269c4ae856f1912  fineract-replay-unified  POST /fineract-provider/api/v1/businessdate               1128         {}                            1                 
2026-08-18T17:06:35.874+08:00  db3b840ef023b7c643a997c5a851f385  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  34           {}                            1                 
2026-08-18T17:06:35.655+08:00  3fa45e1e6c98850a105858e5f7a477cc  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/{configId}   137          {}                            1                 
2026-08-18T17:06:35.488+08:00  72ffe5ec2e9d11286fc7ec33aa466935  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}  66           {}                            1                 
2026-08-18T17:06:28.272+08:00  42eacb59636419669a009b4f7a5a2ebb  fineract-replay-unified  PUT /fineract-provider/api/v1/loans/{loanId}              6288         {"code":"STATUS_CODE_ERROR"}  1                 
2026-08-18T17:06:27.211+08:00  030157080cfdb5cb24096b85f4f93e08  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}              881          {}                            1                 
2026-08-18T17:06:23.414+08:00  02dfaff925f58df97ba94d2d9f8c8ce0  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}              3588         {}                            1                 
2026-08-18T17:04:25.247+08:00  fa1c73baf814555b1cae2e035ad1fee2  fineract-replay-unified  POST /fineract-provider/api/v1/loans                      118112       {}                            1                 
2026-08-18T17:04:23.915+08:00  56c5482e86eec97c448894f995b85638  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                1015         {}                            1                 
2026-08-18T17:04:22.545+08:00  dc554655054ca4731c37da5adc7823d3  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                1154         {}                            1                 

Showing 20 of 46 results.
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 42eacb59636419669a009b4f7a5a2ebb --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  78   

SPANS
Start Time                     Service                  Name                                                                    Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ----------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:06:28.272+08:00  fineract-replay-unified  PUT /fineract-provider/api/v1/loans/{loanId}                            6288.08      WC+Wwr5PpyE=  -             
2026-08-18T17:06:28.278+08:00  fineract-replay-unified  SELECT fineract_tenants                                                 0.674786     9NFpUaBgBRo=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.284+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             22.315       58O/t9RnJn0=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.286+08:00  fineract-replay-unified  SELECT fineract_default                                                 2.38463      jgxTJO1Btxw=  58O/t9RnJn0=  
2026-08-18T17:06:28.289+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 17.7745      66oa2k3iOJs=  58O/t9RnJn0=  
2026-08-18T17:06:28.307+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                                 1.94957      /7fB4qH0RAg=  tEPSmV0izog=  
2026-08-18T17:06:28.307+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                          2.52286      tEPSmV0izog=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.310+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                    17.1159      3POmcFZDKKc=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.317+08:00  fineract-replay-unified  SELECT fineract_default                                                 8.17538      J58xTXv5lDk=  3POmcFZDKKc=  
2026-08-18T17:06:28.326+08:00  fineract-replay-unified  SELECT fineract_default                                                 1.067        55HVIheSsL8=  3POmcFZDKKc=  
2026-08-18T17:06:28.386+08:00  fineract-replay-unified  ProgressiveLoanModelRepository.findLoanIdsRequiringModelRecalculation   166.702      sJL+ELtBrLI=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.502+08:00  fineract-replay-unified  SELECT fineract_default                                                 50.5721      ErhyHMv6qtI=  sJL+ELtBrLI=  
2026-08-18T17:06:28.566+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.243156     zqnWwxDvuLs=  XpTfmRDVk98=  
2026-08-18T17:06:28.566+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             0.498135     XpTfmRDVk98=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.610+08:00  fineract-replay-unified  SELECT fineract_default.job                                             1.25624      JpLjkD93iMI=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.622+08:00  fineract-replay-unified  CommandSourceRepository.findByActionNameAndEntityNameAndIdempotencyKey  12.8361      pNmbIq9sh4Y=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.627+08:00  fineract-replay-unified  SELECT fineract_default.m_portfolio_command_source                      3.21781      hBqGdD5uRRA=  pNmbIq9sh4Y=  
2026-08-18T17:06:28.634+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             2.64378      uud4vJOpsVo=  WC+Wwr5PpyE=  
2026-08-18T17:06:28.635+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 1.65598      IE+aBtKvKj4=  uud4vJOpsVo=  
2026-08-18T17:06:28.641+08:00  fineract-replay-unified  CommandSourceRepository.saveAndFlush                                    22.1777      w8CVJiN2zwc=  WC+Wwr5PpyE=  

Showing 20 of 78 spans.
```

#### Java 源码帧

```powershell
python telemetry_api_client.py source --symbol-prefix org.apache.fineract 42eacb59636419669a009b4f7a5a2ebb --api-url http://1.14.96.57:8787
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

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:03:54+08:00" --until "2026-08-18T17:06:39+08:00" --correlation-id replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:03:54.000+08:00                                                                                           
end      2026-08-18T17:06:39.000+08:00                                                                                           
count    48                                                                                                                      
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:04:12.282+08:00  INFO   -         2026-08-18 09:04:12.282 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:04:12.599+08:00  INFO   -         2026-08-18 09:04:12.599 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:04:13.109+08:00  INFO   -         2026-08-18 09:04:13.109 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:04:13.342+08:00  INFO   -         2026-08-18 09:04:13.342 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:04:13.596+08:00  INFO   -         2026-08-18 09:04:13.596 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-29] ...
2026-08-18T17:04:13.752+08:00  INFO   -         2026-08-18 09:04:13.752 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-30] ...
2026-08-18T17:04:13.927+08:00  INFO   -         2026-08-18 09:04:13.927 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:04:14.388+08:00  INFO   -         2026-08-18 09:04:14.387 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:04:17.016+08:00  INFO   -         2026-08-18 09:04:17.016 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [nio-8443-exec-5] ...
2026-08-18T17:04:17.134+08:00  INFO   -         2026-08-18 09:04:17.134 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-20] ...
2026-08-18T17:04:17.264+08:00  INFO   -         2026-08-18 09:04:17.264 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:04:17.404+08:00  INFO   -         2026-08-18 09:04:17.404 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:04:17.667+08:00  INFO   -         2026-08-18 09:04:17.667 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:04:17.797+08:00  INFO   -         2026-08-18 09:04:17.796 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:04:17.907+08:00  INFO   -         2026-08-18 09:04:17.907 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-29] ...
2026-08-18T17:04:18.051+08:00  INFO   -         2026-08-18 09:04:18.051 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-30] ...
2026-08-18T17:04:18.166+08:00  INFO   -         2026-08-18 09:04:18.166 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:04:18.274+08:00  INFO   -         2026-08-18 09:04:18.274 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:04:18.575+08:00  INFO   -         2026-08-18 09:04:18.574 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [nio-8443-exec-6] ...
2026-08-18T17:04:18.692+08:00  INFO   -         2026-08-18 09:04:18.691 - INFO 1 [replay-2665-3c299c33-f632-4f98-a33e-5badd18d3232] [ default] --- [nio-8443-exec-5] ...

Showing 20 of 48 results.
```

### 回放中实际观察到的现象

PUT `/loans/{loanId}` 返回 500；trace 6,288 ms，异常栈从 `InterestMethod.java:45` 经过 schedule assembler 和 command handler；容器无重启。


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

### 回放标识

- 开始：`2026-08-18T17:06:57.856+08:00`
- 结束：`2026-08-18T17:15:36.046+08:00`
- Correlation：`replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970`
- Trace：`3ad754b41425277947c21c123372e666`

### 遥测查询与实际输出

#### Working Set

```powershell
python telemetry_api_client.py memory --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T17:06:57+08:00" --until "2026-08-18T17:15:36+08:00" --step 15s
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-18T17:06:57.000+08:00                            
end     2026-08-18T17:15:36.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   35      399.082  733.516  585.027  2026-08-18T17:15:27.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:06:57.000+08:00  428.988  true 
2026-08-18T17:07:12.000+08:00  435.055  true 
2026-08-18T17:07:27.000+08:00  428.133  true 
2026-08-18T17:07:42.000+08:00  476.305  true 
2026-08-18T17:07:57.000+08:00  494.266  true 
2026-08-18T17:08:12.000+08:00  504.898  true 
2026-08-18T17:08:27.000+08:00  503.512  true 
2026-08-18T17:08:42.000+08:00  487.832  true 
2026-08-18T17:08:57.000+08:00  498.402  true 
2026-08-18T17:09:12.000+08:00  500.137  true 
2026-08-18T17:09:27.000+08:00  495.75   true 
2026-08-18T17:09:42.000+08:00  485.902  true 
2026-08-18T17:09:57.000+08:00  490.004  true 
2026-08-18T17:10:12.000+08:00  454.578  true 
2026-08-18T17:10:27.000+08:00  399.082  true 
2026-08-18T17:10:42.000+08:00  466.738  true 
2026-08-18T17:10:57.000+08:00  482.711  true 
2026-08-18T17:11:12.000+08:00  538.121  true 
2026-08-18T17:11:27.000+08:00  556.449  true 
2026-08-18T17:11:42.000+08:00  507.578  true 

Showing 20 of 35 samples.
```

#### JVM Heap

```powershell
python telemetry_api_client.py jvm --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T17:06:57+08:00" --until "2026-08-18T17:15:36+08:00" --step 15s
```

实际输出：

```text
Percentage of maximum Fineract JVM heap currently used.

Field   Value                                                                    
------  -------------------------------------------------------------------------
metric  jvm_heap_percent                                                         
unit    percent                                                                  
start   2026-08-18T17:06:57.000+08:00                                            
end     2026-08-18T17:15:36.000+08:00                                            
scope   {"name":"fineract-replay-unified","job":"fineract-replay-unified-server"}

SUMMARY
Metric            Unit     Points  Minimum  Maximum  Latest   Latest time                  
----------------  -------  ------  -------  -------  -------  -----------------------------
jvm_heap_percent  percent  32      30.7576  57.5673  56.9215  2026-08-18T17:15:27.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:06:57.000+08:00  56.4704  true 
2026-08-18T17:07:12.000+08:00  33.98    true 
2026-08-18T17:07:27.000+08:00  34.5769  true 
2026-08-18T17:07:42.000+08:00  40.4805  true 
2026-08-18T17:07:57.000+08:00  40.0519  true 
2026-08-18T17:08:12.000+08:00  45.6805  true 
2026-08-18T17:08:27.000+08:00  37.9933  true 
2026-08-18T17:08:42.000+08:00  41.303   true 
2026-08-18T17:08:57.000+08:00  45.8028  true 
2026-08-18T17:09:12.000+08:00  53.3354  true 
2026-08-18T17:09:27.000+08:00  57.5673  true 
2026-08-18T17:09:42.000+08:00  57.2848  true 
2026-08-18T17:09:57.000+08:00  47.351   true 
2026-08-18T17:10:12.000+08:00  37.3449  true 
2026-08-18T17:10:27.000+08:00  41.5621  true 
2026-08-18T17:10:42.000+08:00  39.9608  true 
2026-08-18T17:10:57.000+08:00  50.3808  true 
2026-08-18T17:11:12.000+08:00  41.0771  true 
2026-08-18T17:11:27.000+08:00  47.2071  true 
2026-08-18T17:11:42.000+08:00  51.2569  true 

Showing 20 of 32 samples.
```

#### 模板 Traces

```powershell
python telemetry_api_client.py traces --http-method GET --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:06:57+08:00" --until "2026-08-18T17:15:36+08:00" --correlation-id replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970 --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:06:57.000+08:00                                                                                           
end      2026-08-18T17:15:36.000+08:00                                                                                           
count    100                                                                                                                     
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":"GET","route":null,"correlation_id":"replay-2668-6b2a5694-5319-4a31-...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:15:34.690+08:00  5a5df38710e6a0cb889154cbdbf6c653  fineract-replay-unified  GET /fineract-provider/api/v1/jobs                               302          {}           1                 
2026-08-18T17:15:34.232+08:00  c9698fa0d76417ca7882536871931260  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         41           {}           1                 
2026-08-18T17:15:33.546+08:00  7c8ee4b1a810c82c0ae4a36c00e172ff  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         220          {}           1                 
2026-08-18T17:15:32.645+08:00  74eb3b38ffcab0704fc9b7d89ab3abe3  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         247          {}           1                 
2026-08-18T17:15:32.513+08:00  ad3455f37231c5ff09447dd11dda99d9  fineract-replay-unified  GET /fineract-provider/api/v1/businessdate/{type}                42           {}           1                 
2026-08-18T17:15:30.358+08:00  80cb96c319353195c27f74e57594dda6  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         29           {}           1                 
2026-08-18T17:15:28.461+08:00  70f2f66b17a587aa6a9cd37267dc1bd7  fineract-replay-unified  GET /fineract-provider/api/v1/configurations/name/{name}         634          {}           1                 
2026-08-18T17:14:24.464+08:00  3ad754b41425277947c21c123372e666  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  44071        {}           1                 
2026-08-18T17:14:24.457+08:00  75d90ea80984fac60a62ea9d54d5436e  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  44083        {}           1                 
2026-08-18T17:14:24.455+08:00  7e8401f7854817cf8983aca5d33bdce4  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  44083        {}           1                 
2026-08-18T17:14:24.455+08:00  55ec98b47a4724185c60b8e6b19ceb47  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  44082        {}           1                 
2026-08-18T17:14:24.453+08:00  33cc1f51a03dc5efd62832e4101833b9  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  44085        {}           1                 
2026-08-18T17:14:24.095+08:00  0480af90230d9c1b2707ee2263f89118  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  44439        {}           1                 
2026-08-18T17:14:23.820+08:00  7c699e4df9155e6dfabc64b4a88a9afb  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  44716        {}           1                 
2026-08-18T17:14:22.684+08:00  00ae7e2d975449f09adc853d680ea0aa  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                       110          {}           1                 
2026-08-18T17:14:21.099+08:00  413514fa0436ae3c4cd0fca9a9a770e4  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                       366          {}           1                 
2026-08-18T17:14:19.519+08:00  441a29b59528260d6815ae751f84f868  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                       206          {}           1                 
2026-08-18T17:14:17.745+08:00  a5baedfc4bb52954e684fca0b0b3d076  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                       126          {}           1                 
2026-08-18T17:14:16.113+08:00  8f27a199a3db1ae053e0adaea485cee8  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                       323          {}           1                 
2026-08-18T17:14:14.092+08:00  7882ec90127d5a8ece05330aa58e61fa  fineract-replay-unified  GET /fineract-provider/api/v1/loanproducts                       150          {}           1                 

Showing 20 of 100 results.
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 3ad754b41425277947c21c123372e666 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  272  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:14:24.464+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/loans/repayments/downloadtemplate  44071.6      E4wE4NbeoZg=  -             
2026-08-18T17:14:24.513+08:00  fineract-replay-unified  SELECT fineract_tenants                                          4.56131      Ma5Il/qQwSE=  E4wE4NbeoZg=  
2026-08-18T17:14:24.543+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.149911     OTGjXpVH8M0=  /vOJOjwKA2w=  
2026-08-18T17:14:24.543+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.693762     /vOJOjwKA2w=  E4wE4NbeoZg=  
2026-08-18T17:14:24.544+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                          0.71355      aXrBiMpN+z4=  xTJPYGbWm74=  
2026-08-18T17:14:24.544+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                   0.872087     xTJPYGbWm74=  E4wE4NbeoZg=  
2026-08-18T17:14:24.555+08:00  fineract-replay-unified  SELECT fineract_default                                          8.23799      XqjuC26YaSs=  Vj+hlBTpOiE=  
2026-08-18T17:14:24.555+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             8.71665      Vj+hlBTpOiE=  E4wE4NbeoZg=  
2026-08-18T17:14:24.563+08:00  fineract-replay-unified  SELECT fineract_default                                          0.296286     qKKH6f5N3hI=  Vj+hlBTpOiE=  
2026-08-18T17:14:33.016+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      3.27836      WHskdHNEZA8=  E4wE4NbeoZg=  
2026-08-18T17:14:33.016+08:00  fineract-replay-unified  SELECT fineract_default                                          0.592411     k35Gz5DIrVE=  WHskdHNEZA8=  
2026-08-18T17:14:33.016+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          2.61251      +6eqX3o5SQo=  WHskdHNEZA8=  
2026-08-18T17:14:33.125+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.375535     cc5o3QjzjJo=  E4wE4NbeoZg=  
2026-08-18T17:14:33.125+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.334549     rE5uJDh3dpc=  cc5o3QjzjJo=  
2026-08-18T17:14:33.129+08:00  fineract-replay-unified  SELECT fineract_default.m_fund                                   2.43617      4cSfak0Isds=  E4wE4NbeoZg=  
2026-08-18T17:14:33.153+08:00  fineract-replay-unified  PaymentTypeRepository.findAllByOrderByPositionAsc                10.5393      umth2miQhLs=  E4wE4NbeoZg=  
2026-08-18T17:14:33.163+08:00  fineract-replay-unified  SELECT fineract_default.m_payment_type                           0.537098     A4LJdR7IilA=  umth2miQhLs=  
2026-08-18T17:14:33.198+08:00  fineract-replay-unified  SELECT fineract_default.m_currency                               29.0783      Dy+DXdkuCII=  E4wE4NbeoZg=  
2026-08-18T17:14:33.429+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.09218      0oe+gQGfr00=  E4wE4NbeoZg=  
2026-08-18T17:14:33.429+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          1.03634      y24MdP4u3G0=  0oe+gQGfr00=  

Showing 20 of 272 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:06:57+08:00" --until "2026-08-18T17:15:36+08:00" --correlation-id replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:06:57.000+08:00                                                                                           
end      2026-08-18T17:15:36.000+08:00                                                                                           
count    200                                                                                                                     
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:07:18.377+08:00  INFO   -         2026-08-18 09:07:18.376 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:07:19.172+08:00  INFO   -         2026-08-18 09:07:19.171 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:07:20.736+08:00  INFO   -         2026-08-18 09:07:20.736 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:07:22.012+08:00  INFO   -         2026-08-18 09:07:22.012 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [nio-8443-exec-5] ...
2026-08-18T17:07:22.710+08:00  INFO   -         2026-08-18 09:07:22.710 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:07:22.927+08:00  INFO   -         2026-08-18 09:07:22.925 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:07:23.207+08:00  INFO   -         2026-08-18 09:07:23.198 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:07:23.840+08:00  INFO   -         2026-08-18 09:07:23.840 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-30] ...
2026-08-18T17:07:26.564+08:00  INFO   -         2026-08-18 09:07:26.564 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:07:26.707+08:00  INFO   -         2026-08-18 09:07:26.707 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:07:27.035+08:00  INFO   -         2026-08-18 09:07:27.035 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-35] ...
2026-08-18T17:07:27.179+08:00  INFO   -         2026-08-18 09:07:27.179 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:07:27.521+08:00  INFO   -         2026-08-18 09:07:27.521 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [nio-8443-exec-5] ...
2026-08-18T17:07:27.654+08:00  INFO   -         2026-08-18 09:07:27.654 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:07:27.752+08:00  INFO   -         2026-08-18 09:07:27.752 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:07:27.935+08:00  INFO   -         2026-08-18 09:07:27.935 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:07:28.069+08:00  INFO   -         2026-08-18 09:07:28.069 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-30] ...
2026-08-18T17:07:28.167+08:00  INFO   -         2026-08-18 09:07:28.166 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:07:28.312+08:00  INFO   -         2026-08-18 09:07:28.311 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:07:28.416+08:00  INFO   -         2026-08-18 09:07:28.416 - INFO 1 [replay-2668-6b2a5694-5319-4a31-be8e-7b6fc39ee970] [ default] --- [io-8443-exec-32] ...

Showing 20 of 200 results.
```

### 回放中实际观察到的现象

800 客户、80 活动贷款、8 个并发模板共 13,283,328 bytes；working set 峰值 733.516 MiB，heap 峰值 57.5673%，模板 traces 约 44 秒；无 OOM/restart。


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

### 回放标识

- 开始：`2026-08-18T17:19:03.070+08:00`
- 结束：`2026-08-18T17:23:22.540+08:00`
- Correlation：`replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30`
- Trace：`bac27d46da6aa938f472358a6b3687d1`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric commits_rate --api-url http://1.14.96.57:8787 --since "2026-08-18T17:19:03+08:00" --until "2026-08-18T17:23:22+08:00" --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T17:19:03.000+08:00                                                                                           
end     2026-08-18T17:23:22.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  18      15.2441  180.369  180.369  2026-08-18T17:23:18.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:19:03.000+08:00  29.2441  true 
2026-08-18T17:19:18.000+08:00  21.1797  true 
2026-08-18T17:19:33.000+08:00  16.2915  true 
2026-08-18T17:19:48.000+08:00  15.2441  true 
2026-08-18T17:20:03.000+08:00  16.4102  true 
2026-08-18T17:20:18.000+08:00  16.4271  true 
2026-08-18T17:20:33.000+08:00  16.2339  true 
2026-08-18T17:20:48.000+08:00  19.6441  true 
2026-08-18T17:21:03.000+08:00  23.6678  true 
2026-08-18T17:21:18.000+08:00  32.0983  true 
2026-08-18T17:21:33.000+08:00  41.1966  true 
2026-08-18T17:21:48.000+08:00  53.1017  true 
2026-08-18T17:22:03.000+08:00  65.7322  true 
2026-08-18T17:22:18.000+08:00  84.7322  true 
2026-08-18T17:22:33.000+08:00  103.088  true 
2026-08-18T17:22:48.000+08:00  129.349  true 
2026-08-18T17:23:03.000+08:00  149.658  true 
2026-08-18T17:23:18.000+08:00  180.369  true 
```

#### 目标 GET Trace

```powershell
python telemetry_api_client.py traces --http-method GET --route "/fineract-provider/api/v1/loans/{loanId}" --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:19:03+08:00" --until "2026-08-18T17:23:22+08:00" --correlation-id replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30 --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:19:03.000+08:00                                                                                           
end      2026-08-18T17:23:22.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":"GET","route":"/fineract-provider/api/v1/loans/{loanId}","correlatio...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:23:15.557+08:00  bac27d46da6aa938f472358a6b3687d1  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}  1657         {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace bac27d46da6aa938f472358a6b3687d1 --api-url http://1.14.96.57:8787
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
2026-08-18T17:23:15.557+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/loans/{loanId}                                                                             1657.13      L3IugCw+UpA=  -             
2026-08-18T17:23:15.558+08:00  fineract-replay-unified  SELECT fineract_tenants                                                                                                  0.610336     WZnORq2L64Q=  L3IugCw+UpA=  
2026-08-18T17:23:15.559+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.800102     DB8el6jgqQo=  cRSLH3gHKGA=  
2026-08-18T17:23:15.559+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.917492     cRSLH3gHKGA=  L3IugCw+UpA=  
2026-08-18T17:23:15.560+08:00  fineract-replay-unified  SELECT fineract_default.m_business_date                                                                                  1.44573      c1ynrkXISSw=  Prs2stBMSRA=  
2026-08-18T17:23:15.560+08:00  fineract-replay-unified  BusinessDateRepository.findAll                                                                                           1.57977      Prs2stBMSRA=  L3IugCw+UpA=  
2026-08-18T17:23:15.561+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  0.218249     Kd62ryyfSXs=  GJAW3Og0oJ0=  
2026-08-18T17:23:15.561+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                                                                     0.564239     GJAW3Og0oJ0=  L3IugCw+UpA=  
2026-08-18T17:23:15.562+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  0.181943     OXRBK3Ssaa8=  GJAW3Og0oJ0=  
2026-08-18T17:23:15.632+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.241693     IoC1RdQ4Eiw=  y7S+9DPA4rI=  
2026-08-18T17:23:15.632+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.497965     y7S+9DPA4rI=  L3IugCw+UpA=  
2026-08-18T17:23:15.634+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.099166     tb+oF+0P3cI=  3zBMJUxiQk8=  
2026-08-18T17:23:15.634+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  25.1688      rm0yYRFM08M=  L3IugCw+UpA=  
2026-08-18T17:23:15.634+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                                                              0.150112     3zBMJUxiQk8=  L3IugCw+UpA=  
2026-08-18T17:23:15.659+08:00  fineract-replay-unified  LoanRepository.getReferenceById                                                                                          42.8806      egscbtn0LVc=  L3IugCw+UpA=  
2026-08-18T17:23:15.702+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_delinquency_tag_history                                                                   0.57542      PYrNbjAO/5E=  c1VbPgcBwds=  
2026-08-18T17:23:15.702+08:00  fineract-replay-unified  LoanDelinquencyTagHistoryRepository.findByLoanAndLiftedOnDate                                                            0.970641     c1VbPgcBwds=  L3IugCw+UpA=  
2026-08-18T17:23:15.710+08:00  fineract-replay-unified  LoanRepaymentScheduleInstallmentRepository.countLoanRepaymentScheduleInstallmentsByLoan_IdAndAdditionalAndIsDownPayment  21.4995      ljarUA2B3Pg=  L3IugCw+UpA=  
2026-08-18T17:23:15.727+08:00  fineract-replay-unified  SELECT fineract_default                                                                                                  0.50636      a45c5STNjbM=  ljarUA2B3Pg=  
2026-08-18T17:23:15.735+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                                                                  0.98056      qTaUeG8L03A=  s/UyEL7ZRng=  

Showing 20 of 393 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:19:03+08:00" --until "2026-08-18T17:23:22+08:00" --correlation-id replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:19:03.000+08:00                                                                                           
end      2026-08-18T17:23:22.000+08:00                                                                                           
count    200                                                                                                                     
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:19:26.019+08:00  INFO   -         2026-08-18 09:19:26.009 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:19:29.264+08:00  INFO   -         2026-08-18 09:19:29.262 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [nio-8443-exec-5] ...
2026-08-18T17:19:35.099+08:00  INFO   -         2026-08-18 09:19:35.099 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:19:38.333+08:00  INFO   -         2026-08-18 09:19:38.333 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:19:42.358+08:00  INFO   -         2026-08-18 09:19:42.357 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-35] ...
2026-08-18T17:19:42.773+08:00  INFO   -         2026-08-18 09:19:42.768 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:19:43.246+08:00  INFO   -         2026-08-18 09:19:43.246 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:19:44.195+08:00  INFO   -         2026-08-18 09:19:44.187 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:19:45.302+08:00  INFO   -         2026-08-18 09:19:45.301 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:19:45.905+08:00  INFO   -         2026-08-18 09:19:45.901 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:19:46.596+08:00  INFO   -         2026-08-18 09:19:46.596 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:19:47.142+08:00  INFO   -         2026-08-18 09:19:47.138 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-30] ...
2026-08-18T17:19:49.758+08:00  INFO   -         2026-08-18 09:19:49.757 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:19:50.036+08:00  INFO   -         2026-08-18 09:19:50.036 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-35] ...
2026-08-18T17:19:50.778+08:00  INFO   -         2026-08-18 09:19:50.777 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:19:50.993+08:00  INFO   -         2026-08-18 09:19:50.992 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:19:52.197+08:00  INFO   -         2026-08-18 09:19:52.196 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:19:52.426+08:00  INFO   -         2026-08-18 09:19:52.425 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [nio-8443-exec-5] ...
2026-08-18T17:19:52.591+08:00  INFO   -         2026-08-18 09:19:52.591 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:19:52.825+08:00  INFO   -         2026-08-18 09:19:52.824 - INFO 1 [replay-2111-3a7fb158-6f33-4e49-97f0-44255c5bcb30] [ default] --- [io-8443-exec-34] ...

Showing 20 of 200 results.
```

### 回放中实际观察到的现象

180 笔还款后 GET 返回 181 条交易；runner 1,848 ms、trace 1,657 ms，commits_rate 峰值 180.369/s，SQL spans 主导请求。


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

### 回放标识

- 开始：`2026-08-18T17:26:39.717+08:00`
- 结束：`2026-08-18T17:26:50.845+08:00`
- Correlation：`replay-1678-4c04a35e-d552-43bd-bb63-2ed76bcdf396-regression`
- Trace：`无匹配项`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric commits_rate --api-url http://1.14.96.57:8787 --since "2026-08-18T17:26:39+08:00" --until "2026-08-18T17:26:50+08:00" --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T17:26:39.000+08:00                                                                                           
end     2026-08-18T17:26:50.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  1       145.092  145.092  145.092  2026-08-18T17:26:39.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:26:39.000+08:00  145.092  true 
```

#### Trace（空）

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:26:39+08:00" --until "2026-08-18T17:26:50+08:00" --correlation-id replay-1678-4c04a35e-d552-43bd-bb63-2ed76bcdf396-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:26:39.000+08:00                                                                                           
end      2026-08-18T17:26:50.000+08:00                                                                                           
count    0                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1678-4c04a35e-d552-43bd-b...

RESULTS
No results.

Showing 0 of 0 results; requested rows start at 1.
```

#### 日志（空）

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:26:39+08:00" --until "2026-08-18T17:26:50+08:00" --correlation-id replay-1678-4c04a35e-d552-43bd-bb63-2ed76bcdf396-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:26:39.000+08:00                                                                                           
end      2026-08-18T17:26:50.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1678-4c04a35e-d552-43bd-bb63-2ed76bcdf396-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:26:43.301+08:00  INFO   -         2026-08-18 09:26:43.246 - INFO 1 [replay-1678-4c04a35e-d552-43bd-bb63-2ed76bcdf396-regression] [ default] --- [io-844...
```

### 回放中实际观察到的现象

真实业务步骤执行 100 次，内部 2,969 ms、HTTP 约 11,009 ms，提交率样本 145.092/s；精确 phase correlation 的 Tempo/Loki 返回 0，报告保留这个缺口。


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

### 回放标识

- 开始：`2026-08-18T17:28:03.152+08:00`
- 结束：`2026-08-18T17:28:33.201+08:00`
- Correlation：`replay-1724-49d4bc9c-9d53-491b-94dd-4b99b6c7b44a-regression`
- Trace：`7259e4f9722b2c64ddccd91773b9c8c3`

### 遥测查询与实际输出

#### Working Set

```powershell
python telemetry_api_client.py memory --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T17:28:03+08:00" --until "2026-08-18T17:28:33+08:00" --step 15s
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-18T17:28:03.000+08:00                            
end     2026-08-18T17:28:33.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   3       312.352  338.145  312.441  2026-08-18T17:28:33.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:28:03.000+08:00  312.352  true 
2026-08-18T17:28:18.000+08:00  338.145  true 
2026-08-18T17:28:33.000+08:00  312.441  true 
```

#### JVM Heap

```powershell
python telemetry_api_client.py jvm --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T17:28:03+08:00" --until "2026-08-18T17:28:33+08:00" --step 15s
```

实际输出：

```text
Percentage of maximum Fineract JVM heap currently used.

Field   Value                                                                    
------  -------------------------------------------------------------------------
metric  jvm_heap_percent                                                         
unit    percent                                                                  
start   2026-08-18T17:28:03.000+08:00                                            
end     2026-08-18T17:28:33.000+08:00                                            
scope   {"name":"fineract-replay-unified","job":"fineract-replay-unified-server"}

SUMMARY
Metric            Unit     Points  Minimum  Maximum  Latest   Latest time                  
----------------  -------  ------  -------  -------  -------  -----------------------------
jvm_heap_percent  percent  3       49.0288  70.266   49.0288  2026-08-18T17:28:33.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:28:03.000+08:00  70.266   true 
2026-08-18T17:28:18.000+08:00  61.846   true 
2026-08-18T17:28:33.000+08:00  49.0288  true 
```

#### Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:28:03+08:00" --until "2026-08-18T17:28:33+08:00" --correlation-id replay-1724-49d4bc9c-9d53-491b-94dd-4b99b6c7b44a-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:28:03.000+08:00                                                                                           
end      2026-08-18T17:28:33.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1724-49d4bc9c-9d53-491b-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:28:04.945+08:00  7259e4f9722b2c64ddccd91773b9c8c3  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/jms-session-leak  28025        {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 7259e4f9722b2c64ddccd91773b9c8c3 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  814  

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:28:04.945+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/jms-session-leak  28025.8      E4aD5R1SbNw=  -             
2026-08-18T17:28:05.153+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.239931     bs/dWXcjI2Y=  E4aD5R1SbNw=  
2026-08-18T17:28:05.156+08:00  fineract-replay-unified  SELECT fineract_tenants                                          8.04745      H1ApUedEgd0=  E4aD5R1SbNw=  
2026-08-18T17:28:05.164+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      50.5624      iKHBGxCokJI=  E4aD5R1SbNw=  
2026-08-18T17:28:05.170+08:00  fineract-replay-unified  SELECT fineract_default                                          24.2962      f7bAoSG3Ciw=  iKHBGxCokJI=  
2026-08-18T17:28:05.196+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          18.5703      vdFFtxysdgI=  iKHBGxCokJI=  
2026-08-18T17:28:05.300+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             320.173      0fvJa4yD4PE=  E4aD5R1SbNw=  
2026-08-18T17:28:05.333+08:00  fineract-replay-unified  SELECT fineract_default                                          78.2863      0B9PNFrmRFU=  0fvJa4yD4PE=  
2026-08-18T17:28:05.528+08:00  fineract-replay-unified  SELECT fineract_default                                          11.0518      e+nNVXYiUF4=  0fvJa4yD4PE=  
2026-08-18T17:28:05.704+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              91.0187      ImO/A8nH6VU=  E4aD5R1SbNw=  
2026-08-18T17:28:05.730+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      27.3545      lzk3JlcWIv0=  ImO/A8nH6VU=  
2026-08-18T17:28:07.729+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      63.0153      fq7DOakE0hY=  E4aD5R1SbNw=  
2026-08-18T17:28:07.786+08:00  fineract-replay-unified  SELECT fineract_default                                          1.4832       bicdfucd260=  fq7DOakE0hY=  
2026-08-18T17:28:07.787+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          1.02831      aUWQznAloCY=  fq7DOakE0hY=  
2026-08-18T17:28:08.843+08:00  fineract-replay-unified  fineract.replay.events publish                                   573.078      zh72jhNk9wY=  E4aD5R1SbNw=  
2026-08-18T17:28:09.416+08:00  fineract-replay-unified  fineract.replay.events publish                                   25.9778      b2RZRVPYqcg=  E4aD5R1SbNw=  
2026-08-18T17:28:09.442+08:00  fineract-replay-unified  fineract.replay.events publish                                   15.4162      uvp/lhzoR1A=  E4aD5R1SbNw=  
2026-08-18T17:28:09.457+08:00  fineract-replay-unified  fineract.replay.events publish                                   20.085       wrQu81XZYws=  E4aD5R1SbNw=  
2026-08-18T17:28:09.561+08:00  fineract-replay-unified  fineract.replay.events publish                                   19.3338      PejixxEp1N4=  E4aD5R1SbNw=  
2026-08-18T17:28:09.581+08:00  fineract-replay-unified  fineract.replay.events publish                                   14.4952      u1Ow9JKRXgY=  E4aD5R1SbNw=  

Showing 20 of 814 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:28:03+08:00" --until "2026-08-18T17:28:33+08:00" --correlation-id replay-1724-49d4bc9c-9d53-491b-94dd-4b99b6c7b44a-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:28:03.000+08:00                                                                                           
end      2026-08-18T17:28:33.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1724-49d4bc9c-9d53-491b-94dd-4b99b6c7b44a-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:28:05.901+08:00  INFO   -         2026-08-18 09:28:05.899 - INFO 1 [replay-1724-49d4bc9c-9d53-491b-94dd-4b99b6c7b44a-regression] [ default] --- [io-844...
```

### 回放中实际观察到的现象

200 batches × 4 events，内部 24,609 ms、HTTP 29,932 ms、trace 28,025 ms；working set 312.352→338.145→312.441 MiB。短窗口回落，不能单次证明长期泄漏。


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

### 回放标识

- 开始：`2026-08-18T17:29:07.161+08:00`
- 结束：`2026-08-18T17:30:16.933+08:00`
- Correlation：`replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression`
- Trace：`b703198956d863f0d3684c0d7d66c848`

### 遥测查询与实际输出

#### CPU

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T17:29:07+08:00" --until "2026-08-18T17:30:16+08:00" --step 15s
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-18T17:29:07.000+08:00                            
end     2026-08-18T17:30:16.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest   Latest time                  
------------------------  -------  ------  -------  -------  -------  -----------------------------
container_cpu_limit_used  percent  5       48.3176  56.6516  56.6516  2026-08-18T17:30:07.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:29:07.000+08:00  48.3176  true 
2026-08-18T17:29:22.000+08:00  49.9909  true 
2026-08-18T17:29:37.000+08:00  52.1234  true 
2026-08-18T17:29:52.000+08:00  54.4483  true 
2026-08-18T17:30:07.000+08:00  56.6516  true 
```

#### Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:29:07+08:00" --until "2026-08-18T17:30:16+08:00" --correlation-id replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:29:07.000+08:00                                                                                           
end      2026-08-18T17:30:16.000+08:00                                                                                           
count    5                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1981-0344495c-c2a5-43a7-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                               Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:29:59.604+08:00  b703198956d863f0d3684c0d7d66c848  fineract-replay-unified  POST /fineract-provider/api/v1/loans         16986        {}           1                 
2026-08-18T17:29:42.587+08:00  7b256b09dd01c9fbf37b3bb1630e0e4b  fineract-replay-unified  POST /fineract-provider/api/v1/loans         16606        {}           1                 
2026-08-18T17:29:22.279+08:00  dc160ea99d7f210be4d139de2ae2d380  fineract-replay-unified  POST /fineract-provider/api/v1/loans         19859        {}           1                 
2026-08-18T17:29:14.428+08:00  08d5cc4d41f1883177456938fa7ad18c  fineract-replay-unified  POST /fineract-provider/api/v1/loanproducts  7286         {}           1                 
2026-08-18T17:29:08.107+08:00  b78f9d8e46fea8db03228186455e9d11  fineract-replay-unified  POST /fineract-provider/api/v1/clients       6234         {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace b703198956d863f0d3684c0d7d66c848 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  64   

SPANS
Start Time                     Service                  Name                                                                Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:29:59.604+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/loans                                16986.3      /JWC7gQRKYg=  -             
2026-08-18T17:29:59.607+08:00  fineract-replay-unified  SELECT fineract_tenants                                             2.23338      GSP9ArKWGnQ=  /JWC7gQRKYg=  
2026-08-18T17:29:59.611+08:00  fineract-replay-unified  SELECT fineract_tenants                                             0.137798     dUD9iTf0f40=  /JWC7gQRKYg=  
2026-08-18T17:29:59.612+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         20.1389      can0IBiLRK4=  /JWC7gQRKYg=  
2026-08-18T17:29:59.613+08:00  fineract-replay-unified  SELECT fineract_default                                             5.42368      w6rSd8PHzoA=  can0IBiLRK4=  
2026-08-18T17:29:59.622+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             10.0077      ytvjB7aMVRk=  can0IBiLRK4=  
2026-08-18T17:29:59.632+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                59.4276      Wk5hYdfFSgk=  /JWC7gQRKYg=  
2026-08-18T17:29:59.638+08:00  fineract-replay-unified  SELECT fineract_default                                             52.6741      ZSJPLplM3Ps=  Wk5hYdfFSgk=  
2026-08-18T17:29:59.691+08:00  fineract-replay-unified  SELECT fineract_default                                             0.627668     aELJW9Sw9kk=  Wk5hYdfFSgk=  
2026-08-18T17:29:59.692+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                 21.1407      5HRcYiRqvtE=  /JWC7gQRKYg=  
2026-08-18T17:29:59.695+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                         17.3457      OiH6Jn02uhM=  5HRcYiRqvtE=  
2026-08-18T17:29:59.723+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         1.30871      GqW+vDHeApI=  /JWC7gQRKYg=  
2026-08-18T17:29:59.724+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             0.27647      pmBLO1/d0zM=  GqW+vDHeApI=  
2026-08-18T17:29:59.724+08:00  fineract-replay-unified  LoanProductRepository.findById                                      87.504       Vng/+ovVEG0=  /JWC7gQRKYg=  
2026-08-18T17:29:59.730+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan                              17.8349      SaOSMjVmns0=  Vng/+ovVEG0=  
2026-08-18T17:29:59.748+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_floating_rates               9.169        xTUg0MNITbE=  Vng/+ovVEG0=  
2026-08-18T17:29:59.757+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_configurable_attributes      6.43442      F+1Q8uDRfiE=  Vng/+ovVEG0=  
2026-08-18T17:29:59.764+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_guarantee_details            5.04114      2Ykw65pEVao=  Vng/+ovVEG0=  
2026-08-18T17:29:59.769+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_recalculation_details        3.16874      Pq9VidE0CMY=  Vng/+ovVEG0=  
2026-08-18T17:29:59.772+08:00  fineract-replay-unified  SELECT fineract_default.m_product_loan_variable_installment_config  5.62777      h8hKl/49kD4=  Vng/+ovVEG0=  

Showing 20 of 64 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:29:07+08:00" --until "2026-08-18T17:30:16+08:00" --correlation-id replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:29:07.000+08:00                                                                                           
end      2026-08-18T17:30:16.000+08:00                                                                                           
count    5                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:29:09.163+08:00  INFO   -         2026-08-18 09:29:09.162 - INFO 1 [replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression] [ default] --- [io-844...
2026-08-18T17:29:14.759+08:00  INFO   -         2026-08-18 09:29:14.759 - INFO 1 [replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression] [ default] --- [io-844...
2026-08-18T17:29:22.463+08:00  INFO   -         2026-08-18 09:29:22.463 - INFO 1 [replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression] [ default] --- [io-844...
2026-08-18T17:29:42.598+08:00  INFO   -         2026-08-18 09:29:42.598 - INFO 1 [replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression] [ default] --- [io-844...
2026-08-18T17:29:59.713+08:00  INFO   -         2026-08-18 09:29:59.713 - INFO 1 [replay-1981-0344495c-c2a5-43a7-88b6-c0cdc93bddcf-regression] [ default] --- [io-844...
```

### 回放中实际观察到的现象

12 installments 路径三次共 54.897 秒；CPU 48.318%→56.652%，代表 trace 19.862 秒。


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

### 回放标识

- 开始：`2026-08-18T17:30:47.800+08:00`
- 结束：`2026-08-18T17:30:50.361+08:00`
- Correlation：`replay-2234-2aed7169-e924-49b2-beb7-ceba3c335cd0-regression`
- Trace：`b3f153d12f9e821ba8a03147f617728f`

### 遥测查询与实际输出

#### Working Set

```powershell
python telemetry_api_client.py memory --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T17:30:47+08:00" --until "2026-08-18T17:30:50+08:00" --step 15s
```

实际输出：

```text
Fineract container memory actively in use, in MiB.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_memory_working_set                             
unit    MiB                                                      
start   2026-08-18T17:30:47.000+08:00                            
end     2026-08-18T17:30:50.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                        Unit  Points  Minimum  Maximum  Latest   Latest time                  
----------------------------  ----  ------  -------  -------  -------  -----------------------------
container_memory_working_set  MiB   1       468.426  468.426  468.426  2026-08-18T17:30:47.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:30:47.000+08:00  468.426  true 
```

#### Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:30:47+08:00" --until "2026-08-18T17:30:50+08:00" --correlation-id replay-2234-2aed7169-e924-49b2-beb7-ceba3c335cd0-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:30:47.000+08:00                                                                                           
end      2026-08-18T17:30:50.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2234-2aed7169-e924-49b2-b...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                             Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -------------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:30:48.073+08:00  b3f153d12f9e821ba8a03147f617728f  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/transaction-materialization  1967         {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace b3f153d12f9e821ba8a03147f617728f --api-url http://1.14.96.57:8787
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
2026-08-18T17:30:48.073+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/transaction-materialization  1967.49      Apd9oMeDiVE=  -             
2026-08-18T17:30:48.080+08:00  fineract-replay-unified  SELECT fineract_tenants                                                    0.632017     FBbWV7yI7fQ=  Apd9oMeDiVE=  
2026-08-18T17:30:48.080+08:00  fineract-replay-unified  SELECT fineract_tenants                                                    1.73663      hkOA50C6w7Q=  Apd9oMeDiVE=  
2026-08-18T17:30:48.082+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                3.20422      55UahNtMzIE=  Apd9oMeDiVE=  
2026-08-18T17:30:48.085+08:00  fineract-replay-unified  SELECT fineract_default                                                    0.158849     SnlXFRuPZMw=  55UahNtMzIE=  
2026-08-18T17:30:48.085+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                    0.106851     JLUgiCbe/Yo=  55UahNtMzIE=  
2026-08-18T17:30:48.086+08:00  fineract-replay-unified  SELECT fineract_default                                                    0.713669     6ACUB1TNQqM=  mLz+aooqe0c=  
2026-08-18T17:30:48.086+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                       1.41878      mLz+aooqe0c=  Apd9oMeDiVE=  
2026-08-18T17:30:48.087+08:00  fineract-replay-unified  SELECT fineract_default                                                    0.198993     8w5F006hzzg=  mLz+aooqe0c=  
2026-08-18T17:30:48.087+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                0.182322     ylmxTDl3N9I=  0eFJqTD1lsE=  
2026-08-18T17:30:48.087+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                        0.237986     0eFJqTD1lsE=  Apd9oMeDiVE=  
2026-08-18T17:30:48.378+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                2.26266      nxwpPOcyCJM=  Apd9oMeDiVE=  
2026-08-18T17:30:48.379+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                    1.65025      qwCrlBLRO9U=  nxwpPOcyCJM=  
2026-08-18T17:30:48.399+08:00  fineract-replay-unified  LoanRepository.findById                                                    183.403      mC7WpO8Vj/Y=  Apd9oMeDiVE=  
2026-08-18T17:30:48.404+08:00  fineract-replay-unified  SELECT fineract_default.m_loan                                             24.5726      khdrIEa/LO4=  mC7WpO8Vj/Y=  
2026-08-18T17:30:48.525+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                           11.1853      Q5qOoOOhy3s=  mC7WpO8Vj/Y=  
2026-08-18T17:30:48.537+08:00  fineract-replay-unified  SELECT fineract_default.m_office                                           0.098655     8qm+SSG0dV8=  mC7WpO8Vj/Y=  
2026-08-18T17:30:48.593+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_repayment_schedule                          13.9907      S3YihDTt8Sw=  Apd9oMeDiVE=  
2026-08-18T17:30:48.656+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_transaction                                 91.9983      TeLHEZe2F7M=  Apd9oMeDiVE=  
2026-08-18T17:30:48.748+08:00  fineract-replay-unified  SELECT fineract_default.m_loan                                             1.92907      uyKsPwyinLU=  GD0/miu7c1g=  

Showing 20 of 613 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:30:47+08:00" --until "2026-08-18T17:30:50+08:00" --correlation-id replay-2234-2aed7169-e924-49b2-beb7-ceba3c335cd0-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:30:47.000+08:00                                                                                           
end      2026-08-18T17:30:50.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2234-2aed7169-e924-49b2-beb7-ceba3c335cd0-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:30:48.088+08:00  INFO   -         2026-08-18 09:30:48.088 - INFO 1 [replay-2234-2aed7169-e924-49b2-beb7-ceba3c335cd0-regression] [ default] --- [io-844...
```

### 回放中实际观察到的现象

真实路径 100 次物化 1,224 ms，HTTP 2,436 ms、trace 1,967 ms；working set 468.426 MiB 单样本，无 OOM。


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

### 回放标识

- 开始：`2026-08-18T17:31:19.761+08:00`
- 结束：`2026-08-18T17:31:51.254+08:00`
- Correlation：`replay-1926-0ddfc372-5206-402c-8eea-331c2739df68-regression`
- Trace：`ff3ecd8feaf07b498b5801c0f8c0f9c6`

### 遥测查询与实际输出

#### 顺序读取行

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric rows_seq_read --table acc_gl_journal_entry --api-url http://1.14.96.57:8787 --since "2026-08-18T17:31:19+08:00" --until "2026-08-18T17:31:51+08:00" --step 15s
```

实际输出：

```text
Rows read by sequential scans of the selected PostgreSQL table.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_rows_seq_read                                                                                                
unit    rows                                                                                                                    
start   2026-08-18T17:31:19.000+08:00                                                                                           
end     2026-08-18T17:31:51.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"acc_gl_...

SUMMARY
Metric                    Unit  Points  Minimum  Maximum  Latest  Latest time                  
------------------------  ----  ------  -------  -------  ------  -----------------------------
postgresql_rows_seq_read  rows  3       0        51044    51044   2026-08-18T17:31:49.000+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-18T17:31:19.000+08:00  0      true 
2026-08-18T17:31:34.000+08:00  0      true 
2026-08-18T17:31:49.000+08:00  51044  true 
```

#### Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:31:19+08:00" --until "2026-08-18T17:31:51+08:00" --correlation-id replay-1926-0ddfc372-5206-402c-8eea-331c2739df68-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:31:19.000+08:00                                                                                           
end      2026-08-18T17:31:51.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1926-0ddfc372-5206-402c-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -----------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:31:36.040+08:00  ff3ecd8feaf07b498b5801c0f8c0f9c6  fineract-replay-unified  GET /fineract-provider/api/v1/runreports/{reportName}  9836         {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace ff3ecd8feaf07b498b5801c0f8c0f9c6 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  21   

SPANS
Start Time                     Service                  Name                                                   Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  -----------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:31:36.040+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/runreports/{reportName}  9836.11      siyxQfJ56nQ=  -             
2026-08-18T17:31:36.062+08:00  fineract-replay-unified  SELECT fineract_tenants                                0.688923     BTOkCGhFv/I=  siyxQfJ56nQ=  
2026-08-18T17:31:36.079+08:00  fineract-replay-unified  SELECT fineract_tenants                                51.4856      r+a7OPTbveA=  siyxQfJ56nQ=  
2026-08-18T17:31:36.144+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName            229.794      FqY5eJ+3WVA=  siyxQfJ56nQ=  
2026-08-18T17:31:36.145+08:00  fineract-replay-unified  SELECT fineract_default                                224.218      ARWYlM3HszU=  FqY5eJ+3WVA=  
2026-08-18T17:31:36.369+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                4.73006      JAgA+iwoOLk=  FqY5eJ+3WVA=  
2026-08-18T17:31:36.374+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled   68.7603      X2fSXUmUXcE=  siyxQfJ56nQ=  
2026-08-18T17:31:36.375+08:00  fineract-replay-unified  SELECT fineract_default                                60.1246      ajlDlwGNwaY=  X2fSXUmUXcE=  
2026-08-18T17:31:36.435+08:00  fineract-replay-unified  SELECT fineract_default                                7.16343      n3GMm5BNVsM=  X2fSXUmUXcE=  
2026-08-18T17:31:36.443+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications    38.4081      J7qyBrFR++c=  siyxQfJ56nQ=  
2026-08-18T17:31:36.444+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper            37.0865      DiK6fpTvXok=  J7qyBrFR++c=  
2026-08-18T17:31:37.377+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName            2.59421      tMW789n+Tdw=  siyxQfJ56nQ=  
2026-08-18T17:31:37.378+08:00  fineract-replay-unified  SELECT fineract_default                                1.77966      O1TRxTQnsRs=  tMW789n+Tdw=  
2026-08-18T17:31:37.380+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                0.112592     2rbCmMTtdaA=  tMW789n+Tdw=  
2026-08-18T17:31:37.463+08:00  fineract-replay-unified  SELECT fineract_default                                12.0251      x9EnPwXTz90=  siyxQfJ56nQ=  
2026-08-18T17:31:37.905+08:00  fineract-replay-unified  SELECT fineract_default                                49.876       tbPL4P4lKw4=  siyxQfJ56nQ=  
2026-08-18T17:31:37.981+08:00  fineract-replay-unified  SELECT fineract_default                                145.538      kJsJXXZFRuE=  siyxQfJ56nQ=  
2026-08-18T17:31:38.253+08:00  fineract-replay-unified  SELECT fineract_default                                2.30022      ZYB0Nr2yQjY=  siyxQfJ56nQ=  
2026-08-18T17:31:38.436+08:00  fineract-replay-unified  SELECT fineract_default                                8.38381      BGZKKIBKAco=  siyxQfJ56nQ=  
2026-08-18T17:31:38.461+08:00  fineract-replay-unified  SELECT fineract_default                                19.4575      ILLcOdvW4/k=  siyxQfJ56nQ=  

Showing 20 of 21 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:31:19+08:00" --until "2026-08-18T17:31:51+08:00" --correlation-id replay-1926-0ddfc372-5206-402c-8eea-331c2739df68-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:31:19.000+08:00                                                                                           
end      2026-08-18T17:31:51.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1926-0ddfc372-5206-402c-8eea-331c2739df68-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:31:36.484+08:00  INFO   -         2026-08-18 09:31:36.482 - INFO 1 [replay-1926-0ddfc372-5206-402c-8eea-331c2739df68-regression] [ default] --- [io-844...
```

### 回放中实际观察到的现象

50,000 行 fixture；真实 API 200、1 行、1,916 bytes，10,337.634 ms；rows_seq_read 51,044，trace 10,001 ms。本轮 `plan_output=null`，不伪造 EXPLAIN。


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

### 回放标识

- 开始：`2026-08-18T17:32:20.278+08:00`
- 结束：`2026-08-18T17:35:04.147+08:00`
- Correlation：`replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788`
- Trace：`bf4da2c5d9855740b94f99d927263cdf`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric commits_rate --api-url http://1.14.96.57:8787 --since "2026-08-18T17:32:20+08:00" --until "2026-08-18T17:35:04+08:00" --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T17:32:20.000+08:00                                                                                           
end     2026-08-18T17:35:04.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  11      9.12542  22.2712  21.7458  2026-08-18T17:34:50.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:32:20.000+08:00  9.12542  true 
2026-08-18T17:32:35.000+08:00  9.72437  true 
2026-08-18T17:32:50.000+08:00  12.2814  true 
2026-08-18T17:33:05.000+08:00  15.0846  true 
2026-08-18T17:33:20.000+08:00  18.2881  true 
2026-08-18T17:33:35.000+08:00  21.739   true 
2026-08-18T17:33:50.000+08:00  22.2712  true 
2026-08-18T17:34:05.000+08:00  22.2576  true 
2026-08-18T17:34:20.000+08:00  21.9593  true 
2026-08-18T17:34:35.000+08:00  21.8746  true 
2026-08-18T17:34:50.000+08:00  21.7458  true 
```

#### 目标 Trace

```powershell
python telemetry_api_client.py traces --http-method POST --route "/fineract-provider/api/v1/internal/replay/savings-interest" --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:32:20+08:00" --until "2026-08-18T17:35:04+08:00" --correlation-id replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788 --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:32:20.000+08:00                                                                                           
end      2026-08-18T17:35:04.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":"POST","route":"/fineract-provider/api/v1/internal/replay/savings-in...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:33:35.908+08:00  bf4da2c5d9855740b94f99d927263cdf  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/savings-interest  87537        {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace bf4da2c5d9855740b94f99d927263cdf --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  1751 

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:33:35.908+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/savings-interest  87537.3      n6x0v+QeNCQ=  -             
2026-08-18T17:33:35.911+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.244249     4wbcL0SXueE=  n6x0v+QeNCQ=  
2026-08-18T17:33:35.911+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.159419     PrSTxBayI40=  n6x0v+QeNCQ=  
2026-08-18T17:33:35.911+08:00  fineract-replay-unified  SELECT fineract_default                                          0.890742     quo0Ehxe3fs=  C/78zC/8rqY=  
2026-08-18T17:33:35.911+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      2.25408      C/78zC/8rqY=  n6x0v+QeNCQ=  
2026-08-18T17:33:35.912+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          1.23506      y400U0t3t8Q=  C/78zC/8rqY=  
2026-08-18T17:33:35.914+08:00  fineract-replay-unified  SELECT fineract_default                                          0.339247     OYoDkRK6jVc=  6D3d20cpXMY=  
2026-08-18T17:33:35.914+08:00  fineract-replay-unified  SELECT fineract_default                                          0.200437     dhLvRyFT/k0=  6D3d20cpXMY=  
2026-08-18T17:33:35.914+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             0.728889     6D3d20cpXMY=  n6x0v+QeNCQ=  
2026-08-18T17:33:35.986+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          3.53648      o2UggXchqXo=  p0w+PnDdPSk=  
2026-08-18T17:33:35.986+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      3.75095      p0w+PnDdPSk=  n6x0v+QeNCQ=  
2026-08-18T17:33:35.999+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.480923     I4rPzSYBHDc=  xV38AJ9B5NU=  
2026-08-18T17:33:35.999+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      1.64838      xV38AJ9B5NU=  n6x0v+QeNCQ=  
2026-08-18T17:33:36.002+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                        6.57427      zfGfoav0eds=  n6x0v+QeNCQ=  
2026-08-18T17:33:37.659+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                11.8772      pDSuiLfOLeg=  n6x0v+QeNCQ=  
2026-08-18T17:33:37.659+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                12.9026      I/58eJ+nhGs=  n6x0v+QeNCQ=  
2026-08-18T17:33:37.660+08:00  fineract-replay-unified  SELECT fineract_default                                          7.07205      IIsiJcGtHds=  I/58eJ+nhGs=  
2026-08-18T17:33:37.662+08:00  fineract-replay-unified  SELECT fineract_default                                          6.5619       tGsajgKNoOo=  pDSuiLfOLeg=  
2026-08-18T17:33:37.668+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                        0.222678     kOnK0psJ4uQ=  I/58eJ+nhGs=  
2026-08-18T17:33:37.668+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                 0.120296     OTvTsdJ2gqc=  I/58eJ+nhGs=  

Showing 20 of 1751 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:32:20+08:00" --until "2026-08-18T17:35:04+08:00" --correlation-id replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:32:20.000+08:00                                                                                           
end      2026-08-18T17:35:04.000+08:00                                                                                           
count    102                                                                                                                     
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:32:22.518+08:00  INFO   -         2026-08-18 09:32:22.517 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [nio-8443-exec-5] ...
2026-08-18T17:32:25.736+08:00  INFO   -         2026-08-18 09:32:25.736 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:32:27.464+08:00  INFO   -         2026-08-18 09:32:27.464 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:32:32.097+08:00  INFO   -         2026-08-18 09:32:32.094 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-35] ...
2026-08-18T17:32:32.960+08:00  INFO   -         2026-08-18 09:32:32.960 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:32:33.847+08:00  INFO   -         2026-08-18 09:32:33.847 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:32:35.796+08:00  INFO   -         2026-08-18 09:32:35.795 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:32:36.741+08:00  INFO   -         2026-08-18 09:32:36.741 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:32:37.468+08:00  INFO   -         2026-08-18 09:32:37.467 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:32:38.616+08:00  INFO   -         2026-08-18 09:32:38.616 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:32:39.220+08:00  INFO   -         2026-08-18 09:32:39.219 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-35] ...
2026-08-18T17:32:39.840+08:00  INFO   -         2026-08-18 09:32:39.840 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:32:40.447+08:00  INFO   -         2026-08-18 09:32:40.447 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:32:41.105+08:00  INFO   -         2026-08-18 09:32:41.104 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:32:41.755+08:00  INFO   -         2026-08-18 09:32:41.755 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:32:42.332+08:00  INFO   -         2026-08-18 09:32:42.332 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-35] ...
2026-08-18T17:32:42.956+08:00  INFO   -         2026-08-18 09:32:42.954 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:32:43.774+08:00  INFO   -         2026-08-18 09:32:43.773 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:32:44.629+08:00  INFO   -         2026-08-18 09:32:44.629 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:32:45.431+08:00  INFO   -         2026-08-18 09:32:45.431 - INFO 1 [replay-1495-032661e9-ad44-4b9b-b27f-a4fc75552788] [ default] --- [io-8443-exec-34] ...

Showing 20 of 102 results.
```

### 回放中实际观察到的现象

20 账户耗时 87,923.454 ms；380 INSERT、20 UPDATE、1,520 key-share SELECT；trace 87,537 ms，commits_rate 峰值 22.5627/s。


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

### 回放标识

- 开始：`2026-08-18T17:36:44.194+08:00`
- 结束：`2026-08-18T17:37:25.568+08:00`
- Correlation：`replay-1909-c36bc490-b81c-4409-987b-6477b97f712a`
- Trace：`08bcf329478f8a94509e0a96fb7f7422`

### 遥测查询与实际输出

#### DB 回滚率

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric rollbacks_rate --api-url http://1.14.96.57:8787 --since "2026-08-18T17:36:44+08:00" --until "2026-08-18T17:37:25+08:00" --step 15s
```

实际输出：

```text
Rolled-back PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_rollbacks_rate                                                                                               
unit    transactions/second                                                                                                     
start   2026-08-18T17:36:44.000+08:00                                                                                           
end     2026-08-18T17:37:25.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                     Unit                 Points  Minimum  Maximum  Latest  Latest time                  
-------------------------  -------------------  ------  -------  -------  ------  -----------------------------
postgresql_rollbacks_rate  transactions/second  3       0        0        0       2026-08-18T17:37:14.000+08:00

SAMPLES
Timestamp                      Value  Valid
-----------------------------  -----  -----
2026-08-18T17:36:44.000+08:00  0      true 
2026-08-18T17:36:59.000+08:00  0      true 
2026-08-18T17:37:14.000+08:00  0      true 
```

#### Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:36:44+08:00" --until "2026-08-18T17:37:25+08:00" --correlation-id replay-1909-c36bc490-b81c-4409-987b-6477b97f712a --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:36:44.000+08:00                                                                                           
end      2026-08-18T17:37:25.000+08:00                                                                                           
count    20                                                                                                                      
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-1909-c36bc490-b81c-4409-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                           Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  -----------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:37:01.665+08:00  08bcf329478f8a94509e0a96fb7f7422  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   10960        {}           1                 
2026-08-18T17:37:01.608+08:00  94b9c7fe9d852625b365da82d5e16716  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   22553        {}           1                 
2026-08-18T17:37:01.605+08:00  d34eeb9a0c95721556c7015f67a53450  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   18876        {}           1                 
2026-08-18T17:37:01.603+08:00  c4db0cbcfe042b011dd5f86ddcec761b  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   22389        {}           1                 
2026-08-18T17:37:01.601+08:00  a4519eeceec000f810b906ee65afb931  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   21668        {}           1                 
2026-08-18T17:37:01.601+08:00  5a3c50dcd2214bf4128a9fd8b94b26a0  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   22268        {}           1                 
2026-08-18T17:37:01.601+08:00  67ec3908de35fa18316bc995fcc9ae64  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   22561        {}           1                 
2026-08-18T17:37:01.600+08:00  219e6437e2e168452277ec53bb6d3e9b  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   20869        {}           1                 
2026-08-18T17:37:01.597+08:00  0802060c974d1ca2d8e7d45f55927be2  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   20696        {}           1                 
2026-08-18T17:37:01.589+08:00  7860f773c76410a5816c19760067c642  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                   21451        {}           1                 
2026-08-18T17:36:59.391+08:00  af99ac4f04f970513fd785637da47599  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  479          {}           1                 
2026-08-18T17:36:57.892+08:00  4663969fa648c0f9a754d2598e4d5dfa  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               976          {}           1                 
2026-08-18T17:36:57.259+08:00  825acdaab2a4d1ee76d875dbc8fadcfc  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               88           {}           1                 
2026-08-18T17:36:56.548+08:00  0c81113c7301e31b8e46fa07d7944533  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           151          {}           1                 
2026-08-18T17:36:55.420+08:00  e0a3b6882ff9acfded0315d9f434ee83  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{savingsId}/transactions  509          {}           1                 
2026-08-18T17:36:54.507+08:00  cd3e76c50b2ca4e4a6ccffdcd7bfa41f  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               486          {}           1                 
2026-08-18T17:36:52.863+08:00  be5133e0bc813c66c6182b776ab1475f  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts/{accountId}               1155         {}           1                 
2026-08-18T17:36:51.246+08:00  1b780c79bd28bc89682cb1848311afc7  fineract-replay-unified  POST /fineract-provider/api/v1/savingsaccounts                           1130         {}           1                 
2026-08-18T17:36:48.930+08:00  869bcffb5f6783f1761c1e91cf9891a9  fineract-replay-unified  POST /fineract-provider/api/v1/clients                                   2233         {}           1                 
2026-08-18T17:36:45.287+08:00  367ae44358fa333400275b6e7e2fbd4d  fineract-replay-unified  POST /fineract-provider/api/v1/savingsproducts                           3240         {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 08bcf329478f8a94509e0a96fb7f7422 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  230  

SPANS
Start Time                     Service                  Name                                                                    Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ----------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:37:01.665+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/batches                                  10960.5      2vf977wTGp0=  -             
2026-08-18T17:37:01.668+08:00  fineract-replay-unified  SELECT fineract_tenants                                                 1.1236       ePbYYKGJm2o=  2vf977wTGp0=  
2026-08-18T17:37:01.670+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 0.646854     vdmIf9uDxQU=  C8CgVGpVGZU=  
2026-08-18T17:37:01.670+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             1.45796      C8CgVGpVGZU=  2vf977wTGp0=  
2026-08-18T17:37:01.681+08:00  fineract-replay-unified  SELECT fineract_default                                                 1.7068       zXGEvI4a8q4=  vv5vm79A5zM=  
2026-08-18T17:37:01.681+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                    2.02032      vv5vm79A5zM=  2vf977wTGp0=  
2026-08-18T17:37:01.683+08:00  fineract-replay-unified  SELECT fineract_default                                                 0.21331      FBx5Fj9j9Cc=  vv5vm79A5zM=  
2026-08-18T17:37:04.301+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                             203.663      hreMZAEoYmc=  2vf977wTGp0=  
2026-08-18T17:37:04.301+08:00  fineract-replay-unified  SELECT fineract_default                                                 4.89066      fh0/iI+BEj8=  hreMZAEoYmc=  
2026-08-18T17:37:04.306+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                 1.56872      smuB5QFrDfc=  hreMZAEoYmc=  
2026-08-18T17:37:07.098+08:00  fineract-replay-unified  SELECT fineract_default                                                 1.03516      RqfJa8WLl/E=  2vf977wTGp0=  
2026-08-18T17:37:07.099+08:00  fineract-replay-unified  SELECT fineract_default.job                                             4.54674      ONwc8v212lA=  2vf977wTGp0=  
2026-08-18T17:37:07.146+08:00  fineract-replay-unified  SELECT fineract_default.m_portfolio_command_source                      0.929614     7BlY/mfnWs4=  HC5ClNSeM0s=  
2026-08-18T17:37:07.146+08:00  fineract-replay-unified  CommandSourceRepository.findByActionNameAndEntityNameAndIdempotencyKey  1.0183       HC5ClNSeM0s=  2vf977wTGp0=  
2026-08-18T17:37:07.339+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account                               0.165651     Ad9JHh1mmRE=  Kz/F9EVLg+U=  
2026-08-18T17:37:07.339+08:00  fineract-replay-unified  SELECT fineract_default.m_client                                        2.1534       e2CS8Abfvhg=  Kz/F9EVLg+U=  
2026-08-18T17:37:07.339+08:00  fineract-replay-unified  SavingsAccountRepository.findById                                       25.0742      Kz/F9EVLg+U=  2vf977wTGp0=  
2026-08-18T17:37:07.342+08:00  fineract-replay-unified  SELECT fineract_default.m_office                                        19.0471      o0TVpyzDq/U=  Kz/F9EVLg+U=  
2026-08-18T17:37:07.361+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_product                               1.65058      66DtpsK0RXI=  Kz/F9EVLg+U=  
2026-08-18T17:37:07.369+08:00  fineract-replay-unified  SELECT fineract_default.m_savings_account_transaction                   0.892365     poLva137aQk=  2vf977wTGp0=  

Showing 20 of 230 spans.
```

#### 冲突日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:36:44+08:00" --until "2026-08-18T17:37:25+08:00" --correlation-id replay-1909-c36bc490-b81c-4409-987b-6477b97f712a --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:36:44.000+08:00                                                                                           
end      2026-08-18T17:37:25.000+08:00                                                                                           
count    95                                                                                                                      
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-1909-c36bc490-b81c-4409-987b-6477b97f712a","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:36:46.175+08:00  INFO   -         2026-08-18 09:36:46.171 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:36:48.943+08:00  INFO   -         2026-08-18 09:36:48.943 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:36:51.263+08:00  INFO   -         2026-08-18 09:36:51.263 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:36:52.989+08:00  INFO   -         2026-08-18 09:36:52.989 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:36:54.544+08:00  INFO   -         2026-08-18 09:36:54.543 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:36:55.429+08:00  INFO   -         2026-08-18 09:36:55.429 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:36:56.586+08:00  INFO   -         2026-08-18 09:36:56.586 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:36:57.265+08:00  INFO   -         2026-08-18 09:36:57.265 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:36:57.944+08:00  INFO   -         2026-08-18 09:36:57.944 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:36:59.433+08:00  INFO   -         2026-08-18 09:36:59.433 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:37:01.632+08:00  INFO   -         2026-08-18 09:37:01.631 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:37:01.644+08:00  INFO   -         2026-08-18 09:37:01.635 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:37:01.650+08:00  INFO   -         2026-08-18 09:37:01.650 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:37:01.655+08:00  INFO   -         2026-08-18 09:37:01.654 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:37:01.660+08:00  INFO   -         2026-08-18 09:37:01.656 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-36] ...
2026-08-18T17:37:01.685+08:00  INFO   -         2026-08-18 09:37:01.684 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-14] ...
2026-08-18T17:37:01.686+08:00  INFO   -         2026-08-18 09:37:01.686 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-33] ...
2026-08-18T17:37:01.688+08:00  INFO   -         2026-08-18 09:37:01.686 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-35] ...
2026-08-18T17:37:01.768+08:00  INFO   -         2026-08-18 09:37:01.767 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:37:01.831+08:00  INFO   -         2026-08-18 09:37:01.830 - INFO 1 [replay-1909-c36bc490-b81c-4409-987b-6477b97f712a] [ default] --- [io-8443-exec-37] ...

Showing 20 of 95 results.
```

### 回放中实际观察到的现象

10 组仅 3 成功、7 失败；deadlock counter +18，日志有 WARN/ERROR 与 409，请求约 11.5–23.15 秒。Prometheus rollback_rate 采样为 0，不能否定短时 deadlock。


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

### 回放标识

- 开始：`2026-08-18T17:37:33.168+08:00`
- 结束：`2026-08-18T17:37:35.985+08:00`
- Correlation：`replay-2559-8893345f-5597-4e6e-b636-6b9ff22eade5`
- Trace：`a802443c12fd450bf2535d960e868e3d`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric commits_rate --api-url http://1.14.96.57:8787 --since "2026-08-18T17:37:33+08:00" --until "2026-08-18T17:37:35+08:00" --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T17:37:33.000+08:00                                                                                           
end     2026-08-18T17:37:35.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  1       22.0475  22.0475  22.0475  2026-08-18T17:37:33.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:37:33.000+08:00  22.0475  true 
```

#### Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:37:33+08:00" --until "2026-08-18T17:37:35+08:00" --correlation-id replay-2559-8893345f-5597-4e6e-b636-6b9ff22eade5 --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:37:33.000+08:00                                                                                           
end      2026-08-18T17:37:35.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2559-8893345f-5597-4e6e-b...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:37:33.851+08:00  a802443c12fd450bf2535d960e868e3d  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/classification-mappings  1895         {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace a802443c12fd450bf2535d960e868e3d --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  814  

SPANS
Start Time                     Service                  Name                                                                                 Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  -----------------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:37:33.851+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/classification-mappings                1895.74      LmAvzSTiR0o=  -             
2026-08-18T17:37:33.878+08:00  fineract-replay-unified  SELECT fineract_tenants                                                              7.92393      WvS2OO1jnLs=  LmAvzSTiR0o=  
2026-08-18T17:37:33.886+08:00  fineract-replay-unified  SELECT fineract_tenants                                                              19.4576      2eDGBK3Gv+s=  LmAvzSTiR0o=  
2026-08-18T17:37:33.915+08:00  fineract-replay-unified  SELECT fineract_default                                                              0.683823     SJVcsFcRYg4=  zMmnnpOoxho=  
2026-08-18T17:37:33.915+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                              2.19834      KJXquftbT8Y=  zMmnnpOoxho=  
2026-08-18T17:37:33.915+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                          3.09407      zMmnnpOoxho=  LmAvzSTiR0o=  
2026-08-18T17:37:33.926+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                                 11.7894      yhp+pC51Ia0=  LmAvzSTiR0o=  
2026-08-18T17:37:33.927+08:00  fineract-replay-unified  SELECT fineract_default                                                              1.5002       x/HRiTbUjWg=  yhp+pC51Ia0=  
2026-08-18T17:37:33.937+08:00  fineract-replay-unified  SELECT fineract_default                                                              0.460845     tlonUWw2XGI=  yhp+pC51Ia0=  
2026-08-18T17:37:33.945+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                                  17.4286      /x2lvmWl7qU=  LmAvzSTiR0o=  
2026-08-18T17:37:33.952+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                          7.31988      73WEeBuznVk=  /x2lvmWl7qU=  
2026-08-18T17:37:34.121+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                          28.626       39H9t354Mgs=  LmAvzSTiR0o=  
2026-08-18T17:37:34.149+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                              0.422814     1Zv9tfnHsbk=  39H9t354Mgs=  
2026-08-18T17:37:34.174+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllCapitalizedIncomeClassificationsMappings  264.434      Sb/dXQnUGew=  LmAvzSTiR0o=  
2026-08-18T17:37:34.382+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          19.8494      ThU5SXhYoz0=  Sb/dXQnUGew=  
2026-08-18T17:37:34.448+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllChargeOffReasonsMappings                  771.212      QT9UVD149dA=  LmAvzSTiR0o=  
2026-08-18T17:37:35.200+08:00  fineract-replay-unified  SELECT fineract_default                                                              0.343134     XNi9aBSP/Kw=  QT9UVD149dA=  
2026-08-18T17:37:35.201+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          2.17959      9lnZVq8zveo=  QT9UVD149dA=  
2026-08-18T17:37:35.219+08:00  fineract-replay-unified  ProductToGLAccountMappingRepository.findAllCapitalizedIncomeClassificationsMappings  0.890773     SdcN3c0eYnU=  LmAvzSTiR0o=  
2026-08-18T17:37:35.220+08:00  fineract-replay-unified  SELECT fineract_default.acc_product_mapping                                          0.403937     IhrOvDfyGOw=  SdcN3c0eYnU=  

Showing 20 of 814 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:37:33+08:00" --until "2026-08-18T17:37:35+08:00" --correlation-id replay-2559-8893345f-5597-4e6e-b636-6b9ff22eade5 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:37:33.000+08:00                                                                                           
end      2026-08-18T17:37:35.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2559-8893345f-5597-4e6e-b636-6b9ff22eade5","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:37:33.972+08:00  INFO   -         2026-08-18 09:37:33.972 - INFO 1 [replay-2559-8893345f-5597-4e6e-b636-6b9ff22eade5] [ default] --- [io-8443-exec-35] ...
```

### 回放中实际观察到的现象

200 次读取总耗时 2,688.651 ms、代表 trace 1,895 ms，commits_rate 20.078–22.434/s。单次信号弱，需从完整 trace 的 extra SELECT 识别。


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

### 回放标识

- 开始：`2026-08-18T17:45:56.330+08:00`
- 结束：`2026-08-18T17:46:23.918+08:00`
- Correlation：`base replay-2348-538c154a-821f-4998-9394-db9f46c53a22；regression/fixed 后缀`
- Trace：`回归 b37bceed7dd5c30dba5137bf3fce3712；修复 653a9cceba35f0f99629cbadcc4e3323`

### 遥测查询与实际输出

#### 表扫描

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric rows_seq_read --table m_loan_amortization_allocation_mapping --api-url http://1.14.96.57:8787 --since "2026-08-18T17:45:56+08:00" --until "2026-08-18T17:46:23+08:00" --step 15s
```

实际输出：

```text
Rows read by sequential scans of the selected PostgreSQL table.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_rows_seq_read                                                                                                
unit    rows                                                                                                                    
start   2026-08-18T17:45:56.000+08:00                                                                                           
end     2026-08-18T17:46:23.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_loan_...

SUMMARY
Metric                    Unit  Points  Minimum  Maximum  Latest  Latest time                  
------------------------  ----  ------  -------  -------  ------  -----------------------------
postgresql_rows_seq_read  rows  2       0        250000   250000  2026-08-18T17:46:11.000+08:00

SAMPLES
Timestamp                      Value   Valid
-----------------------------  ------  -----
2026-08-18T17:45:56.000+08:00  0       true 
2026-08-18T17:46:11.000+08:00  250000  true 
```

#### 回归 Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:45:56+08:00" --until "2026-08-18T17:46:24+08:00" --correlation-id replay-2348-538c154a-821f-4998-9394-db9f46c53a22-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:45:56.000+08:00                                                                                           
end      2026-08-18T17:46:24.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2348-538c154a-821f-4998-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:46:17.255+08:00  b37bceed7dd5c30dba5137bf3fce3712  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation  2964         {}           1                 
```

#### 修复 Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:45:56+08:00" --until "2026-08-18T17:46:24+08:00" --correlation-id replay-2348-538c154a-821f-4998-9394-db9f46c53a22-fixed --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:45:56.000+08:00                                                                                           
end      2026-08-18T17:46:24.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2348-538c154a-821f-4998-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                         Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:46:22.588+08:00  653a9cceba35f0f99629cbadcc4e3323  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation  46           {}           1                 
```

#### 回归完整 Trace

```powershell
python telemetry_api_client.py trace b37bceed7dd5c30dba5137bf3fce3712 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  20   

SPANS
Start Time                     Service                  Name                                                                         Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:46:17.255+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation        2964.66      md3BtPdpVL8=  -             
2026-08-18T17:46:17.258+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      0.27705      m5VHuTH8IJM=  md3BtPdpVL8=  
2026-08-18T17:46:17.259+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      0.16009      46rp1WcC1bM=  md3BtPdpVL8=  
2026-08-18T17:46:17.260+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  4.429        2ZTTq2uyfhM=  md3BtPdpVL8=  
2026-08-18T17:46:17.262+08:00  fineract-replay-unified  SELECT fineract_default                                                      1.85679      e0qgUnFFnrk=  2ZTTq2uyfhM=  
2026-08-18T17:46:17.263+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      1.20459      VLGT+Fq37hk=  2ZTTq2uyfhM=  
2026-08-18T17:46:17.265+08:00  fineract-replay-unified  SELECT fineract_default                                                      2.80358      J6TKpo6S6K4=  E+NuV7X3DXs=  
2026-08-18T17:46:17.265+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                         4.10428      E+NuV7X3DXs=  md3BtPdpVL8=  
2026-08-18T17:46:17.268+08:00  fineract-replay-unified  SELECT fineract_default                                                      0.881294     8amvQOQE4t0=  E+NuV7X3DXs=  
2026-08-18T17:46:17.269+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                          2.78142      OZwGTXE0Nqc=  md3BtPdpVL8=  
2026-08-18T17:46:17.272+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                  0.212178     eJaLy9WEiYE=  OZwGTXE0Nqc=  
2026-08-18T17:46:17.545+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  0.501451     fiePM7RVo08=  md3BtPdpVL8=  
2026-08-18T17:46:17.546+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      0.241314     W5FPqdour1Y=  fiePM7RVo08=  
2026-08-18T17:46:17.584+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  2406.86      4mLwcOwLIIQ=  md3BtPdpVL8=  
2026-08-18T17:46:19.377+08:00  fineract-replay-unified  SELECT fineract_default                                                      0.42116      OJqeHP0E5tA=  4mLwcOwLIIQ=  
2026-08-18T17:46:19.420+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               159.691      ho7LVZ0/XoY=  4mLwcOwLIIQ=  
2026-08-18T17:46:19.993+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  70.13        h12QKSJ8PZ8=  md3BtPdpVL8=  
2026-08-18T17:46:19.993+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               69.8827      BsLCpnS1yTU=  h12QKSJ8PZ8=  
2026-08-18T17:46:20.063+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  72.5022      L0caMVbGi80=  md3BtPdpVL8=  
2026-08-18T17:46:20.063+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               71.7433      SxuJpBNpc5Y=  L0caMVbGi80=  
```

#### 修复完整 Trace

```powershell
python telemetry_api_client.py trace 653a9cceba35f0f99629cbadcc4e3323 --api-url http://1.14.96.57:8787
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
2026-08-18T17:46:22.588+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/amortization-allocation        46.9348      dE/n1SRFQic=  -             
2026-08-18T17:46:22.590+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      1.9858       Qik5XNNmc+s=  dE/n1SRFQic=  
2026-08-18T17:46:22.592+08:00  fineract-replay-unified  SELECT fineract_tenants                                                      0.158679     Flp135aoPPQ=  dE/n1SRFQic=  
2026-08-18T17:46:22.593+08:00  fineract-replay-unified  SELECT fineract_default                                                      1.75381      MFwZzQwrBX8=  4YQ6eNpsoJU=  
2026-08-18T17:46:22.593+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  2.02856      4YQ6eNpsoJU=  dE/n1SRFQic=  
2026-08-18T17:46:22.595+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      0.103213     8Rju8x/EXnw=  4YQ6eNpsoJU=  
2026-08-18T17:46:22.599+08:00  fineract-replay-unified  SELECT fineract_default                                                      3.99008      6oC3K5iqD4w=  Ru3GHoRAL2g=  
2026-08-18T17:46:22.599+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                         6.13879      Ru3GHoRAL2g=  dE/n1SRFQic=  
2026-08-18T17:46:22.603+08:00  fineract-replay-unified  SELECT fineract_default                                                      1.32515      79XWCq+9Qlw=  Ru3GHoRAL2g=  
2026-08-18T17:46:22.605+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                                  0.208191     CfFKMIAIj9Q=  6WwWfQ9ItcA=  
2026-08-18T17:46:22.605+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                          0.315573     6WwWfQ9ItcA=  dE/n1SRFQic=  
2026-08-18T17:46:22.616+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                                  2.81103      Eib4B6XBwDs=  dE/n1SRFQic=  
2026-08-18T17:46:22.618+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                                      0.206407     3kSuSeZNIbM=  Eib4B6XBwDs=  
2026-08-18T17:46:22.618+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  0.853993     nltbP2DFfns=  dE/n1SRFQic=  
2026-08-18T17:46:22.619+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               0.769835     3C815Q89xpc=  nltbP2DFfns=  
2026-08-18T17:46:22.619+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               2.22998      6Lby8oQ/CY8=  YSqkuEg3ric=  
2026-08-18T17:46:22.619+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  2.28831      YSqkuEg3ric=  dE/n1SRFQic=  
2026-08-18T17:46:22.622+08:00  fineract-replay-unified  SELECT fineract_default.m_loan_amortization_allocation_mapping               1.06057      KM7hH9c+usU=  XQ/CxNwJY3o=  
2026-08-18T17:46:22.622+08:00  fineract-replay-unified  LoanAmortizationAllocationMappingRepository.calculateAlreadyAmortizedAmount  10.903       XQ/CxNwJY3o=  dE/n1SRFQic=  
```

#### EXPLAIN 对照

```text
Regression: Parallel Seq Scan on m_loan_amortization_allocation_mapping
Rows Removed by Filter: 83000 per worker
Planning Time: 0.750 ms
Execution Time: 98.230 ms

Fixed: BitmapAnd
  Bitmap Index Scan on idx_m_loan_am_all_map_base_loan_txn_id
  Bitmap Index Scan on idx_m_loan_am_all_map_base_loan_id
Planning Time: 0.693 ms
Execution Time: 0.412 ms
```

### 回放中实际观察到的现象

250,000 行 fixture。Parallel Seq Scan 98.230 ms→BitmapAnd index 0.412 ms；相同 API 3,352.013→475.210 ms，trace 2,964→46 ms。all-run 首次为 runner 游标 bug，本节用成功重跑数据。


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

### 回放标识

- 开始：`2026-08-18T17:39:10.380+08:00`
- 结束：`2026-08-18T17:39:44.382+08:00`
- Correlation：`replay-2181-a01a995d-dbe2-4176-8f7b-d77a8d70faa4-regression`
- Trace：`ad6b714e18103b2f007af66c685cd373`

### 遥测查询与实际输出

#### CPU

```powershell
python telemetry_api_client.py cpu --scope fineract-replay-unified --api-url http://1.14.96.57:8787 --since "2026-08-18T17:39:10+08:00" --until "2026-08-18T17:39:44+08:00" --step 15s
```

实际输出：

```text
Percentage of the configured Fineract container CPU limit in use.

Field   Value                                                    
------  ---------------------------------------------------------
metric  container_cpu_limit_used                                 
unit    percent                                                  
start   2026-08-18T17:39:10.000+08:00                            
end     2026-08-18T17:39:44.000+08:00                            
scope   {"name":"fineract-replay-unified","container":"fineract"}

SUMMARY
Metric                    Unit     Points  Minimum  Maximum  Latest  Latest time                  
------------------------  -------  ------  -------  -------  ------  -----------------------------
container_cpu_limit_used  percent  3       44.1044  47.741   47.741  2026-08-18T17:39:40.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:39:10.000+08:00  44.1044  true 
2026-08-18T17:39:25.000+08:00  46.5539  true 
2026-08-18T17:39:40.000+08:00  47.741   true 
```

#### Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:39:10+08:00" --until "2026-08-18T17:39:44+08:00" --correlation-id replay-2181-a01a995d-dbe2-4176-8f7b-d77a8d70faa4-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:39:10.000+08:00                                                                                           
end      2026-08-18T17:39:44.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2181-a01a995d-dbe2-4176-8...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                      Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ------------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:39:11.265+08:00  ad6b714e18103b2f007af66c685cd373  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/jdbc-cross-reference  32881        {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace ad6b714e18103b2f007af66c685cd373 --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  116  

SPANS
Start Time                     Service                  Name                                                                Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ------------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:39:11.265+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/internal/replay/jdbc-cross-reference  32881.8      GrkV31B+cGo=  -             
2026-08-18T17:39:11.427+08:00  fineract-replay-unified  SELECT fineract_tenants                                             2.17836      CD63gMehRM4=  GrkV31B+cGo=  
2026-08-18T17:39:11.432+08:00  fineract-replay-unified  SELECT fineract_tenants                                             4.65647      MuGH8D0TLTs=  GrkV31B+cGo=  
2026-08-18T17:39:11.439+08:00  fineract-replay-unified  SELECT fineract_default                                             0.1815       zdBmIWQtmg4=  VzMCZzY8U4o=  
2026-08-18T17:39:11.439+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         20.8162      VzMCZzY8U4o=  GrkV31B+cGo=  
2026-08-18T17:39:11.443+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             15.5422      tMiUpbdBCXI=  VzMCZzY8U4o=  
2026-08-18T17:39:11.525+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled                208.612      CyQAo10I+nI=  GrkV31B+cGo=  
2026-08-18T17:39:11.557+08:00  fineract-replay-unified  SELECT fineract_default                                             51.9324      iQt7tPZyL+I=  CyQAo10I+nI=  
2026-08-18T17:39:11.674+08:00  fineract-replay-unified  SELECT fineract_default                                             14.5027      X7GP8GYidjw=  CyQAo10I+nI=  
2026-08-18T17:39:11.765+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications                 40.8681      I4PCemr7Cr8=  GrkV31B+cGo=  
2026-08-18T17:39:11.777+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                         24.1289      E+BFieZKzyc=  I4PCemr7Cr8=  
2026-08-18T17:39:12.621+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                         20.7471      HKDc2NLBcXs=  GrkV31B+cGo=  
2026-08-18T17:39:12.638+08:00  fineract-replay-unified  SELECT fineract_default                                             0.308029     gZm/WoWm/Qk=  HKDc2NLBcXs=  
2026-08-18T17:39:12.638+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                             2.44668      WgvgpB88ejo=  HKDc2NLBcXs=  
2026-08-18T17:39:12.743+08:00  fineract-replay-unified  SELECT fineract_default                                             279.226      AEZAkNsRKS8=  GrkV31B+cGo=  
2026-08-18T17:39:13.873+08:00  fineract-replay-unified  SELECT pg_catalog.pg_settings                                       15.5728      38vjY/4mgE0=  GrkV31B+cGo=  
2026-08-18T17:39:14.024+08:00  fineract-replay-unified  SELECT fineract_default                                             510.666      AGqb6CLUso4=  GrkV31B+cGo=  
2026-08-18T17:39:14.559+08:00  fineract-replay-unified  SELECT fineract_default                                             610.779      kHiIPSoAXQ8=  GrkV31B+cGo=  
2026-08-18T17:39:15.172+08:00  fineract-replay-unified  SELECT fineract_default                                             316.766      FI7ad1oE4b0=  GrkV31B+cGo=  
2026-08-18T17:39:15.491+08:00  fineract-replay-unified  SELECT fineract_default                                             376.116      MPgD2lptQJU=  GrkV31B+cGo=  

Showing 20 of 116 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:39:10+08:00" --until "2026-08-18T17:39:44+08:00" --correlation-id replay-2181-a01a995d-dbe2-4176-8f7b-d77a8d70faa4-regression --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:39:10.000+08:00                                                                                           
end      2026-08-18T17:39:44.000+08:00                                                                                           
count    1                                                                                                                       
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2181-a01a995d-dbe2-4176-8f7b-d77a8d70faa4-regr...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:39:11.912+08:00  INFO   -         2026-08-18 09:39:11.907 - INFO 1 [replay-2181-a01a995d-dbe2-4176-8f7b-d77a8d70faa4-regression] [ default] --- [io-844...
```

### 回放中实际观察到的现象

42.7.5 读取 100 relations/188 rows，内部 31,034 ms、HTTP 33,873.305 ms、trace 32,881 ms；CPU 44.104–47.741%。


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

### 回放标识

- 开始：`2026-08-18T17:40:14.688+08:00`
- 结束：`2026-08-18T17:40:44.364+08:00`
- Correlation：`replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16`
- Trace：`6f4443c3a14da034157130e26c9d833f`

### 遥测查询与实际输出

#### DB 提交率

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric commits_rate --api-url http://1.14.96.57:8787 --since "2026-08-18T17:40:14+08:00" --until "2026-08-18T17:40:44+08:00" --step 15s
```

实际输出：

```text
Committed PostgreSQL transactions per second.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_commits_rate                                                                                                 
unit    transactions/second                                                                                                     
start   2026-08-18T17:40:14.000+08:00                                                                                           
end     2026-08-18T17:40:44.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                   Unit                 Points  Minimum  Maximum  Latest   Latest time                  
-----------------------  -------------------  ------  -------  -------  -------  -----------------------------
postgresql_commits_rate  transactions/second  3       10.3086  10.8678  10.8678  2026-08-18T17:40:44.000+08:00

SAMPLES
Timestamp                      Value    Valid
-----------------------------  -------  -----
2026-08-18T17:40:14.000+08:00  10.3086  true 
2026-08-18T17:40:29.000+08:00  10.4169  true 
2026-08-18T17:40:44.000+08:00  10.8678  true 
```

#### Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:40:14+08:00" --until "2026-08-18T17:40:44+08:00" --correlation-id replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16 --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:40:14.000+08:00                                                                                           
end      2026-08-18T17:40:44.000+08:00                                                                                           
count    12                                                                                                                      
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2455-30cb0bcb-aa84-4044-9...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                  Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  --------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:40:41.397+08:00  6f4443c3a14da034157130e26c9d833f  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  2228         {}           1                 
2026-08-18T17:40:40.718+08:00  1fbea0a1052a6a05e4f140c7dcb5ee03  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  52           {}           1                 
2026-08-18T17:40:39.023+08:00  312a73aed4ce46f19ea0a3fcde212a7f  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  1076         {}           1                 
2026-08-18T17:40:38.185+08:00  6e62204529661a8e10ca8f7573b519bc  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  212          {}           1                 
2026-08-18T17:40:35.453+08:00  fedbd90059a139bd231b7728b5058c39  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  2107         {}           1                 
2026-08-18T17:40:34.748+08:00  fb0a4e181875eb0b191d05b7786d6880  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  147          {}           1                 
2026-08-18T17:40:33.731+08:00  e5de2e540bf1073c7f8c96e2d04ef351  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  376          {}           1                 
2026-08-18T17:40:33.006+08:00  255d86f20af1c37708e75f099e30d317  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  98           {}           1                 
2026-08-18T17:40:28.165+08:00  5cc6c8c617db3e80874026c25a6606a1  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events  4172         {}           1                 
2026-08-18T17:40:26.722+08:00  b04cbcffc2a3c25ce5e542945e29c41e  fineract-replay-unified  PUT /fineract-provider/api/v1/configurations/name/{configName}  760          {}           1                 
2026-08-18T17:40:22.795+08:00  c1e95e722b444dab1068d2445eff3e7c  fineract-replay-unified  POST /fineract-provider/api/v1/clients                          3213         {}           1                 
2026-08-18T17:40:17.519+08:00  b4afd26faca192f498d783ab2467eb15  fineract-replay-unified  PUT /fineract-provider/api/v1/externalevents/configuration      4843         {}           1                 
```

#### 完整 Trace

```powershell
python telemetry_api_client.py trace 6f4443c3a14da034157130e26c9d833f --api-url http://1.14.96.57:8787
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
2026-08-18T17:40:41.397+08:00  fineract-replay-unified  POST /fineract-provider/api/v1/internal/replay/external-events   2228.13      2QsjJkUUUXQ=  -             
2026-08-18T17:40:41.399+08:00  fineract-replay-unified  SELECT fineract_tenants                                          2.75473      Lhq03RXsDss=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.402+08:00  fineract-replay-unified  SELECT fineract_tenants                                          0.146405     9wbo0K11rVU=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.402+08:00  fineract-replay-unified  SELECT fineract_default                                          2.61582      DN1YKEaO7bg=  zOGqCXX0NWw=  
2026-08-18T17:40:41.402+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      2.87625      zOGqCXX0NWw=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.405+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.110317     8H39is4KN00=  zOGqCXX0NWw=  
2026-08-18T17:40:41.405+08:00  fineract-replay-unified  SELECT fineract_default                                          1.58681      sQkrEwBfuLg=  axrWqA3opMk=  
2026-08-18T17:40:41.405+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             12.3239      axrWqA3opMk=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.415+08:00  fineract-replay-unified  SELECT fineract_default                                          2.5153       40qKzf3v8q8=  axrWqA3opMk=  
2026-08-18T17:40:41.427+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.680908     RYMB0xNi7RE=  qtp3lggrApA=  
2026-08-18T17:40:41.427+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.922692     qtp3lggrApA=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.428+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.543329     Vop//0JMcAs=  yyNNj0sDLJg=  
2026-08-18T17:40:41.428+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.60769      yyNNj0sDLJg=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.428+08:00  fineract-replay-unified  ExternalEventRepository.findByStatusOrderByBusinessDateAscIdAsc  24.2861      JNq7iQ34a+s=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.433+08:00  fineract-replay-unified  SELECT fineract_default.m_external_event                         5.10973      G8LYjtg0i/Y=  JNq7iQ34a+s=  
2026-08-18T17:40:41.491+08:00  fineract-replay-unified  fineract.replay.events publish                                   10.2879      tD1UXccIWaI=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.502+08:00  fineract-replay-unified  fineract.replay.events publish                                   9.79509      NyGdblcFIpA=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.512+08:00  fineract-replay-unified  fineract.replay.events publish                                   12.3958      LvtdbEguTNc=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.524+08:00  fineract-replay-unified  fineract.replay.events publish                                   7.31033      V6jyxTakJHM=  2QsjJkUUUXQ=  
2026-08-18T17:40:41.531+08:00  fineract-replay-unified  fineract.replay.events publish                                   9.49912      s1TaoPEKPtQ=  2QsjJkUUUXQ=  

Showing 20 of 268 spans.
```

#### 日志

```powershell
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "2026-08-18T17:40:14+08:00" --until "2026-08-18T17:40:44+08:00" --correlation-id replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16 --direction forward
```

实际输出：

```text
Application log records matching the requested filters.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:40:14.000+08:00                                                                                           
end      2026-08-18T17:40:44.000+08:00                                                                                           
count    12                                                                                                                      
scope    {"name":"fineract-replay-unified","container":"fineract"}                                                               
filters  {"level":null,"contains":null,"trace_id":null,"correlation_id":"replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16","di...

RESULTS
Timestamp                      Level  Trace Id  Message                                                                                                                 
-----------------------------  -----  --------  ------------------------------------------------------------------------------------------------------------------------
2026-08-18T17:40:17.752+08:00  INFO   -         2026-08-18 09:40:17.752 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-12] ...
2026-08-18T17:40:22.888+08:00  INFO   -         2026-08-18 09:40:22.888 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-36] ...
2026-08-18T17:40:26.798+08:00  INFO   -         2026-08-18 09:40:26.797 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:40:28.303+08:00  INFO   -         2026-08-18 09:40:28.303 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-37] ...
2026-08-18T17:40:33.033+08:00  INFO   -         2026-08-18 09:40:33.033 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:40:33.870+08:00  INFO   -         2026-08-18 09:40:33.870 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:40:34.796+08:00  INFO   -         2026-08-18 09:40:34.795 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-34] ...
2026-08-18T17:40:35.473+08:00  INFO   -         2026-08-18 09:40:35.473 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:40:38.320+08:00  INFO   -         2026-08-18 09:40:38.320 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-31] ...
2026-08-18T17:40:39.043+08:00  INFO   -         2026-08-18 09:40:39.042 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-32] ...
2026-08-18T17:40:40.733+08:00  INFO   -         2026-08-18 09:40:40.733 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-28] ...
2026-08-18T17:40:41.420+08:00  INFO   -         2026-08-18 09:40:41.420 - INFO 1 [replay-2455-30cb0bcb-aa84-4044-9dbe-171cc5dadd16] [ default] --- [io-8443-exec-32] ...
```

### 回放中实际观察到的现象

batch 1/10/50/100/250 处理 411 events；相关 statement 显示不同 calls/plans，12 条 traces 连接到 tasklet。PostgreSQL 18 会归一化部分显示形状，需联合 plan/call/time。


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

### 回放标识

- 开始：`2026-08-18T17:40:49.420+08:00`
- 结束：`2026-08-18T17:44:47.368+08:00`
- Correlation：`base replay-2081-261bb509-53bc-4650-aa59-5845d1c3e211；regression/fixed 后缀`
- Trace：`回归 2eb7a4b3dca147e3eafc7238105f919b；修复 6d74faa62cacb2bd103711232bf79ed8`

### 遥测查询与实际输出

#### 表扫描

```powershell
python telemetry_api_client.py database --scope fineract-replay-unified --metric rows_seq_read --table m_calendar_instance --api-url http://1.14.96.57:8787 --since "2026-08-18T17:40:49+08:00" --until "2026-08-18T17:44:47+08:00" --step 15s
```

实际输出：

```text
Rows read by sequential scans of the selected PostgreSQL table.

Field   Value                                                                                                                   
------  ------------------------------------------------------------------------------------------------------------------------
metric  postgresql_rows_seq_read                                                                                                
unit    rows                                                                                                                    
start   2026-08-18T17:40:49.000+08:00                                                                                           
end     2026-08-18T17:44:47.000+08:00                                                                                           
scope   {"name":"fineract-replay-unified","job":"postgresql-replay-unified","database_pattern":"fineract_.*","table":"m_calen...

SUMMARY
Metric                    Unit  Points  Minimum  Maximum   Latest  Latest time                  
------------------------  ----  ------  -------  --------  ------  -----------------------------
postgresql_rows_seq_read  rows  16      0        20000000  0       2026-08-18T17:44:34.000+08:00

SAMPLES
Timestamp                      Value     Valid
-----------------------------  --------  -----
2026-08-18T17:40:49.000+08:00  0         true 
2026-08-18T17:41:04.000+08:00  0         true 
2026-08-18T17:41:19.000+08:00  0         true 
2026-08-18T17:41:34.000+08:00  0         true 
2026-08-18T17:41:49.000+08:00  0         true 
2026-08-18T17:42:04.000+08:00  0         true 
2026-08-18T17:42:19.000+08:00  0         true 
2026-08-18T17:42:34.000+08:00  0         true 
2026-08-18T17:42:49.000+08:00  0         true 
2026-08-18T17:43:04.000+08:00  0         true 
2026-08-18T17:43:19.000+08:00  0         true 
2026-08-18T17:43:34.000+08:00  0         true 
2026-08-18T17:43:49.000+08:00  15000000  true 
2026-08-18T17:44:04.000+08:00  20000000  true 
2026-08-18T17:44:19.000+08:00  20000000  true 
2026-08-18T17:44:34.000+08:00  0         true 
```

#### 回归 Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:40:49+08:00" --until "2026-08-18T17:44:48+08:00" --correlation-id replay-2081-261bb509-53bc-4650-aa59-5845d1c3e211-regression --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:40:49.000+08:00                                                                                           
end      2026-08-18T17:44:48.000+08:00                                                                                           
count    3                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2081-261bb509-53bc-4650-a...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:43:45.147+08:00  0a06b12a35ef349502c58e2a3e17c353  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  2036         {}           1                 
2026-08-18T17:43:42.879+08:00  c3895b354229c5586aed8c524bd26c4e  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  1762         {}           1                 
2026-08-18T17:43:31.276+08:00  2eb7a4b3dca147e3eafc7238105f919b  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  11055        {}           1                 
```

#### 修复 Traces

```powershell
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "2026-08-18T17:40:49+08:00" --until "2026-08-18T17:44:48+08:00" --correlation-id replay-2081-261bb509-53bc-4650-aa59-5845d1c3e211-fixed --limit 100
```

实际输出：

```text
Distributed traces exactly matched by replay correlation ID.

Field    Value                                                                                                                   
-------  ------------------------------------------------------------------------------------------------------------------------
start    2026-08-18T17:40:49.000+08:00                                                                                           
end      2026-08-18T17:44:48.000+08:00                                                                                           
count    3                                                                                                                       
scope    {"service":"fineract-replay-unified"}                                                                                   
filters  {"status":"any","http_status":null,"http_method":null,"route":null,"correlation_id":"replay-2081-261bb509-53bc-4650-a...

RESULTS
Start Time                     Trace Id                          Root Service             Root Operation                                                   Duration Ms  Span Status  Matched Span Count
-----------------------------  --------------------------------  -----------------------  ---------------------------------------------------------------  -----------  -----------  ------------------
2026-08-18T17:44:25.288+08:00  43458e40ed7127c13f05cda598cad34a  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  404          {}           1                 
2026-08-18T17:44:24.291+08:00  20411dbbcdf20a3546ad8ae0415293e9  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  418          {}           1                 
2026-08-18T17:44:23.828+08:00  6d74faa62cacb2bd103711232bf79ed8  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  55           {}           1                 
```

#### 回归完整 Trace

```powershell
python telemetry_api_client.py trace 2eb7a4b3dca147e3eafc7238105f919b --api-url http://1.14.96.57:8787
```

实际输出：

```text
Complete distributed trace with root and child spans.

Field       Value
----------  -----
span_count  19   

SPANS
Start Time                     Service                  Name                                                             Duration Ms  Span Id       Parent Span Id
-----------------------------  -----------------------  ---------------------------------------------------------------  -----------  ------------  --------------
2026-08-18T17:43:31.276+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  11055.8      HqiSca0My9M=  -             
2026-08-18T17:43:31.552+08:00  fineract-replay-unified  SELECT fineract_tenants                                          3.07229      nPV3LJ1HwHM=  HqiSca0My9M=  
2026-08-18T17:43:31.557+08:00  fineract-replay-unified  SELECT fineract_tenants                                          12.8434      Hvo1AuuU6cQ=  HqiSca0My9M=  
2026-08-18T17:43:31.572+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      68.6929      ay6Nwus4Qlg=  HqiSca0My9M=  
2026-08-18T17:43:31.574+08:00  fineract-replay-unified  SELECT fineract_default                                          8.32135      n9aDL8pZZAY=  ay6Nwus4Qlg=  
2026-08-18T17:43:31.588+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          52.1735      AX3r4PlsY2s=  ay6Nwus4Qlg=  
2026-08-18T17:43:31.696+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             383.02       T6Fat1L67dQ=  HqiSca0My9M=  
2026-08-18T17:43:31.725+08:00  fineract-replay-unified  SELECT fineract_default                                          116.715      ELTqKlybVX8=  T6Fat1L67dQ=  
2026-08-18T17:43:31.980+08:00  fineract-replay-unified  SELECT fineract_default                                          17.0763      8m1JqIGeBAY=  T6Fat1L67dQ=  
2026-08-18T17:43:32.131+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              36.5861      6Gz+R/fIHC8=  HqiSca0My9M=  
2026-08-18T17:43:32.152+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      10.2457      VwmvLkUlEI8=  6Gz+R/fIHC8=  
2026-08-18T17:43:34.268+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      24.6078      xYemYZK8Q48=  HqiSca0My9M=  
2026-08-18T17:43:34.288+08:00  fineract-replay-unified  SELECT fineract_default                                          0.790063     gJkWHBYZTQE=  xYemYZK8Q48=  
2026-08-18T17:43:34.289+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.308308     2LKxrwDWWOE=  xYemYZK8Q48=  
2026-08-18T17:43:35.685+08:00  fineract-replay-unified  SELECT fineract_default                                          0.291939     ocEL84OAVcQ=  HqiSca0My9M=  
2026-08-18T17:43:35.722+08:00  fineract-replay-unified  SELECT fineract_default                                          2282.82      RKdnzcRgwVQ=  HqiSca0My9M=  
2026-08-18T17:43:38.789+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.278122     r9S5ANllm9Q=  pUOtswmNs1o=  
2026-08-18T17:43:38.789+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      0.621586     pUOtswmNs1o=  HqiSca0My9M=  
2026-08-18T17:43:39.096+08:00  fineract-replay-unified  SELECT fineract_default.m_calendar_history                       8.07497      FmolR9LMU44=  HqiSca0My9M=  
```

#### 修复完整 Trace

```powershell
python telemetry_api_client.py trace 6d74faa62cacb2bd103711232bf79ed8 --api-url http://1.14.96.57:8787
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
2026-08-18T17:44:23.828+08:00  fineract-replay-unified  GET /fineract-provider/api/v1/{entityType}/{entityId}/calendars  55.4483      SfQVlkZj3Kw=  -             
2026-08-18T17:44:23.828+08:00  fineract-replay-unified  SELECT fineract_tenants                                          2.26489      1jlq6drt6Mg=  SfQVlkZj3Kw=  
2026-08-18T17:44:23.831+08:00  fineract-replay-unified  SELECT fineract_tenants                                          3.68172      3SxF/Mb3tHM=  SfQVlkZj3Kw=  
2026-08-18T17:44:23.835+08:00  fineract-replay-unified  SELECT fineract_default                                          2.94882      M2l+iXZYy0k=  CdCnBvzIqH8=  
2026-08-18T17:44:23.835+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      3.26058      CdCnBvzIqH8=  SfQVlkZj3Kw=  
2026-08-18T17:44:23.838+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          0.121077     3HRMSIQySis=  CdCnBvzIqH8=  
2026-08-18T17:44:23.838+08:00  fineract-replay-unified  SELECT fineract_default                                          5.54804      +4LFiaH2Evc=  aHUepKxzxvY=  
2026-08-18T17:44:23.838+08:00  fineract-replay-unified  AppUserRepository.findByUsernameAndDeletedAndEnabled             11.3659      aHUepKxzxvY=  SfQVlkZj3Kw=  
2026-08-18T17:44:23.845+08:00  fineract-replay-unified  SELECT fineract_default                                          4.47823      heGX6WIZ4Ik=  aHUepKxzxvY=  
2026-08-18T17:44:23.850+08:00  fineract-replay-unified  SELECT fineract_default.notification_mapper                      1.58306      hAMjuZ1ZzJQ=  o9CPGnxkYSs=  
2026-08-18T17:44:23.850+08:00  fineract-replay-unified  NotificationMapperRepository.hasUnreadNotifications              1.67023      o9CPGnxkYSs=  SfQVlkZj3Kw=  
2026-08-18T17:44:23.853+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          2.22364      kclOAUO8moU=  iyRTeNGxSng=  
2026-08-18T17:44:23.853+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      2.36337      iyRTeNGxSng=  SfQVlkZj3Kw=  
2026-08-18T17:44:23.856+08:00  fineract-replay-unified  SELECT fineract_default                                          7.36311      Gy81Rhedv7I=  SfQVlkZj3Kw=  
2026-08-18T17:44:23.863+08:00  fineract-replay-unified  SELECT fineract_default.c_configuration                          6.03624      +xvoBTnR4JQ=  yZjVpfH01t8=  
2026-08-18T17:44:23.863+08:00  fineract-replay-unified  GlobalConfigurationRepository.findOneByName                      6.28862      yZjVpfH01t8=  SfQVlkZj3Kw=  
2026-08-18T17:44:23.876+08:00  fineract-replay-unified  SELECT fineract_default.m_calendar_history                       1.97162      2WYlmkARSMg=  SfQVlkZj3Kw=  
```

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
Estimated Rows        4999991  
Live Rows             0        
Dead Rows             0        
Sequential Scans      0        
Sequential Rows Read  0        
Index Scans           0        
Index Rows Fetched    0        
Table Size Bytes      301178880
Indexes Size Bytes    302071808
Total Size Bytes      603348992
Table Size Mib        287.227  
Indexes Size Mib      288.078  
Total Size Mib        575.398  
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

#### EXPLAIN 与 API 对照

```text
Regression: Seq Scan; plan 3311.780 ms
API: 11669.685, 2238.596, 2545.032 ms
seq_tup_read: 20000000

Fixed: Index Scan using idx_m_calendar_instance_entity_id_entity_type; plan 0.615 ms
API: 469.423, 894.048, 962.991 ms
columns: entity_id, entity_type_enum
valid/ready: true/true
```

### 回放中实际观察到的现象

5,000,000 行 fixture。Seq Scan 3311.780 ms→Index Scan 0.615 ms；API 回归 11669.685/2238.596/2545.032 ms，修复 469.423/894.048/962.991 ms；seq_tup_read 20M，metadata 确认索引 valid/ready。

## 4. 跨场景可观测性比较

| 回放 | 主异常 | 二级证据 | 诊断链 |
|---|---|---|---|
| 2390 | CPU/超时 | 日志、未完成请求 | CPU→窗口→EMI 分配 |
| 2665 | HTTP 500 | NPE/source frames | 500→trace→InterestMethod |
| 2668 | Heap/working set | 44 s 模板 traces | 内存→XLSX→租户物化 |
| 2111 | SQL/延迟 | SQL spans | 慢 GET→逐交易查询 |
| 1678 | DB/batch | runner timing | COB→tenant-wide query |
| 1724 | JMS/内存 | event trace | send→Session lifecycle |
| 1981 | CPU/延迟 | schedule trace | schedule→重复公式 |
| 2234 | 对象/heap | repository path | COB→集合物化 |
| 1926 | Seq rows/延迟 | report trace | report→stored SQL |
| 1495 | Job/SQL | 380 INSERT | posting→JPA |
| 1909 | Deadlock/409 | ERROR logs | conflict→retry boundary |
| 2559 | DB QPS（弱） | extra SELECT | read→discarded query |
| 2348 | Seq Scan | EXPLAIN | mapping→缺索引 |
| 2181 | JDBC latency | driver version | metadata→dependency |
| 2455 | Plans | tasklet traces | variable IN→ANY |
| 2081 | 20M seq rows | EXPLAIN/table-detail | Calendar→复合索引 |

相似指标不能替代根因：2390/1981 都耗 CPU，2668/1724/2234/1495 都可能影响内存，2111/1678/2559 都增加 SQL，2081/2348 都缺索引。排障 agent 应沿 correlation ID 收集 route、trace、SQL/table，再与历史代码或依赖修复建立联系。

## 5. 环境健康

- 镜像：`apache/fineract:replay-unified-v4-sixteen`
- Digest：`sha256:b8d86d603da741bed3a3a0914e0fe64d6e975831fd9d3cd5665f834e154557ef`
- Fineract actuator：UP；0 restarts；OOMKilled=false
- PostgreSQL：ready；0 restarts
- Prometheus：ready；四个预期 targets `up=1`
- Tempo/Loki：ready
- Grafana：reachable
- telemetry API：公网 `http://1.14.96.57:8787/healthz` 返回 HTTP 200 / status ok

## 6. 限制与解释边界

1. API 当前公开在 `http://1.14.96.57:8787`。应使用防火墙、反向代理认证或来源 IP 白名单限制诊断接口。
2. 默认客户端显示前 20 条；`Showing 20 of N` 不代表后端只有 20 条。
3. FINERACT-2390 的目标请求未正常结束，故没有已完成的目标根 trace；FINERACT-1678 的精确 phase correlation 也返回空，均不伪造 ID。
4. FINERACT-1724 的短窗口内存已回落，单次回放不能独立证明长期泄漏。
5. FINERACT-1909 的 `rollback_rate` 采样为 0，但 deadlock delta、HTTP 409 与日志记录了短时冲突。
6. FINERACT-1926 本轮没有 EXPLAIN artifact，只报告 API、trace 与 `rows_seq_read`。
7. FINERACT-2181 的根因在 pgjdbc，而不是 Fineract 业务源码。
8. PostgreSQL 18 会归一化部分 FINERACT-2455 SQL 展示形状，需联合 plans、calls 与 time 解读。
9. FINERACT-2081 首次请求包含冷缓存影响，应以多请求、执行计划和 scan counters 共同解释。

## 7. 复制粘贴模板

```powershell
python telemetry_api_client.py cpu --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "<START>" --until "<END>"
python telemetry_api_client.py memory --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "<START>" --until "<END>"
python telemetry_api_client.py jvm --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "<START>" --until "<END>"
python telemetry_api_client.py database --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --metric commits_rate --since "<START>" --until "<END>"
python telemetry_api_client.py table-detail --api-url http://1.14.96.57:8787 --schema public "<TABLE>"
python telemetry_api_client.py logs --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --since "<START>" --until "<END>" --correlation-id "<ID>"
python telemetry_api_client.py traces --api-url http://1.14.96.57:8787 --scope fineract-replay-unified --service fineract-replay-unified --since "<START>" --until "<END>" --correlation-id "<ID>"
python telemetry_api_client.py trace --api-url http://1.14.96.57:8787 "<TRACE_ID>"
python telemetry_api_client.py source --api-url http://1.14.96.57:8787 --symbol-prefix org.apache.fineract "<TRACE_ID>"
```

## 8. 结论

十六个样本覆盖 CPU 不收敛、公式重算、请求级 NPE、全租户物化、JMS 生命周期、N+1/租户级 SQL 放大、JPA batch、deadlock、冗余查询、报表 SQL、缺失索引、JDBC 依赖与 plan-shape。推荐证据链：

`异常指标 → 时间窗 → correlation ID → route/trace/log/SQL/table → 历史代码/迁移/依赖`。

保留“无 trace”“采样为 0”“短窗口无法证明长期泄漏”等边界，比用合成值填满证据更适合评估智能排障 agent。

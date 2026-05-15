# 行情可靠性和诊断实施计划

日期：2026-05-15

状态：implemented

## 1. 客观评估

下一轮优先做“行情可靠性和诊断”是合理的。当前 MVP 已经完成导入、缓存、K 线和买卖标记闭环，继续扩展图表交互的收益低于先修复行情失败不可解释的问题。

从现有代码看，行情链路已经具备基本 fallback 和失败状态，但仍有几个会直接影响真实使用的问题：

1. `AkShareQuoteAdapter.source` 当前只有粗粒度 `akshare`，无法区分东方财富主源和新浪 fallback。
2. 股票和 ETF fallback 只在主接口抛异常时触发；主接口返回空 DataFrame 时会被归一化为空列表，最后由 `QuoteService` 标记为 `empty quote response`。
3. adapter 内部使用宽泛 `except Exception` 捕获 fallback，可能掩盖参数错误、字段变化或程序 bug。
4. `QuoteService` 把底层异常字符串直接持久化到 `quote_error` 并返回给前端，用户容易看到长 Python / requests 错误。
5. 目前没有 DNS、私有地址解析、行情接口连通性诊断入口。

因此本轮应聚焦 P1 行情技术债：TD-001、TD-002、TD-003、TD-011，并顺带处理 TD-009 文档同步。不要把 ECharts、Alembic、缓存管理入口、收益计算或多数据源调度混进来。

## 2. 方案选择

### 推荐方案：聚焦可靠性闭环

在现有 AkShare 适配层上补齐 provider 级来源、空结果 fallback、错误分类、日志和诊断 API。前端只展示友好错误、实际来源和诊断入口，不重做图表。

优点：范围小，直接解决真实故障；复用现有 `daily_quotes.source` 字段，尽量不引入数据库迁移；测试可控。

代价：仍然依赖免费数据源，不解决 ETF 新浪 fallback 全量拉取成本，也不做复杂 provider 择优。

### 不推荐方案 A：只改错误文案

只在前端或 API 层把异常字符串改成人话。这个方案投入小，但不能判断 DNS 拦截、不能确认 fallback 是否生效，也不能修复空结果不 fallback，属于粉饰症状。

### 不推荐方案 B：一次性做完整多数据源框架

引入 provider registry、限频、健康评分、自动择优和后台任务。这个方向长期可能有价值，但当前是本地单用户工具，复杂度明显超过近期需要。

## 3. 本轮目标

1. 行情失败时，chart API 和前端不展示底层长异常。
2. 用户能区分本机 DNS / 网络问题、行情源不可达、行情源空数据、字段解析异常和不支持证券类型。
3. 股票、ETF 的东方财富主源异常或空结果都能触发新浪 fallback。
4. 后端能记录并返回实际行情来源，例如 `akshare:eastmoney`、`akshare:sina`，兼容历史缓存中的 `akshare`。
5. 提供轻量诊断能力，能检查关键域名 DNS 是否解析到 loopback / private / link-local 地址，并探测东方财富、新浪基础连通性。
6. README 和验收文档同步当前 fallback、诊断和测试状态。

## 4. 非目标

1. 不替换 SVG 图表为 ECharts。
2. 不引入 Alembic 初始迁移；本轮优先复用现有 `daily_quotes.source`，避免表结构变更。
3. 不做持仓、盈亏、复权切换或报告导出。
4. 不做多数据源自动评分、限频队列或后台批量刷新。
5. 不优化 ETF 新浪 fallback 全量历史拉取成本，仅保留为 TD-004 后续处理。
6. 不提交真实交割单、数据库、缓存、依赖目录或未明确归属的 `CLAUDE.md`。

## 5. 后端实施范围

### 5.1 行情结果契约

调整 adapter 和 service 之间的内部契约，让一次 fetch 返回 provider 信息：

```python
QuoteFetchResult(
    source="akshare:eastmoney" | "akshare:sina",
    quotes=[DailyQuotePayload(...)]
)
```

`DailyQuotePayload` 可继续只承载单根 K 线字段；实际写入 `DailyQuote.source` 时使用 `QuoteFetchResult.source`。

兼容策略：

1. 旧缓存 `source="akshare"` 继续可读。
2. 新写入使用 `akshare:eastmoney` 或 `akshare:sina`。
3. 查询 chart 时按 adapter 的 source family 读取 `akshare`、`akshare:eastmoney`、`akshare:sina`。
4. 如果同一日期存在多条来源，返回前按优先级或 `fetched_at` 去重，避免前端同日重复 K 线。

### 5.2 fallback 行为

股票：

1. 先调用东方财富 `stock_zh_a_hist`。
2. 如果抛出可恢复网络 / provider 异常，或归一化后为空列表，记录 warning，然后调用新浪 fallback。
3. 新浪 fallback 成功时返回 `source="akshare:sina"`。
4. 两者都失败时，抛出结构化行情错误。

ETF：

1. 先调用东方财富 `fund_etf_hist_em`。
2. 异常或空结果时调用新浪 `fund_etf_hist_sina`。
3. 本轮不解决新浪 ETF 全量拉取成本，只确保结果按日期过滤并可诊断。

可转债：

1. 继续使用 `bond_zh_hs_cov_daily`。
2. 本轮不增加第二数据源。
3. 空结果或异常进入友好错误分类。

### 5.3 错误分类

新增后端内部错误类型，例如：

| code | 含义 | 用户提示方向 |
| --- | --- | --- |
| `dns_private_address` | 域名解析到 loopback / private / link-local 地址 | 检查 DNS、代理、hosts 或安全软件 |
| `network_unreachable` | 网络不可达、连接失败 | 检查本机网络或代理 |
| `provider_timeout` | 行情接口超时 | 稍后重试或切换网络 |
| `provider_unavailable` | 行情源 HTTP / 连接异常 | 行情源暂不可用 |
| `provider_empty` | 行情源返回空结果 | 可能是代码、日期范围或源数据缺失 |
| `provider_schema_changed` | 返回字段无法解析 | 可能是 AkShare 或上游字段变化 |
| `unsupported_security_type` | 不支持的证券类型 | 检查证券分类 |
| `unknown_quote_error` | 未分类错误 | 查看后端日志 |

`securities.quote_error` 保存友好摘要，避免保存完整堆栈。完整异常通过 Python logging 写入后端日志，日志中只包含证券代码、类型、日期范围、provider 和异常摘要，不记录用户交易明细。

### 5.4 chart API 响应

在保持现有字段兼容的基础上扩展响应：

```json
{
  "quote_status": "cached",
  "quote_error": null,
  "quote_error_code": null,
  "quote_sources": ["akshare:eastmoney"],
  "quotes": []
}
```

建议：

1. `quote_error` 继续保留字符串，作为前端直接展示的友好消息。
2. 新增 `quote_error_code` 供前端展示更稳定的分类。
3. 新增 `quote_sources` 表示本次返回 K 线实际来源；历史 `akshare` 缓存可显示为 `akshare:legacy` 或原样显示 `akshare`。
4. 每根 K 线是否带 `source` 可在实施时评估；如果前端只展示整体来源，先不扩大 `DailyQuoteItem`。

### 5.5 诊断服务和 API

新增轻量诊断服务，建议路径：

```text
backend/app/services/quote_diagnostics.py
backend/app/api/diagnostics.py
```

建议 API：

```text
GET /api/diagnostics/quotes
```

返回内容：

```json
{
  "dns": [
    {
      "host": "push2his.eastmoney.com",
      "addresses": ["..."],
      "classification": "public|private|loopback|link_local|failed"
    }
  ],
  "connectivity": [
    {
      "provider": "akshare:eastmoney",
      "ok": true,
      "status": 200,
      "message": "reachable"
    }
  ]
}
```

实现要点：

1. DNS 使用 `socket.getaddrinfo`，用 `ipaddress` 判断 loopback、private、link-local、unique-local IPv6。
2. 连通性探测使用短超时，避免阻塞本地 UI。
3. 诊断目标集中配置，实施时先确认 AkShare 当前实际使用的东方财富、新浪 host。
4. chart 失败时可以只返回错误分类；完整诊断通过用户点击前端入口触发，避免每次行情失败都额外阻塞。

## 6. 前端实施范围

1. 更新 TypeScript 类型，接收 `quote_error_code` 和 `quote_sources`。
2. 行情失败 banner 展示友好错误，不展示底层异常。
3. 在证券详情区域展示实际行情来源，例如“来源：东方财富”或“来源：新浪 fallback”。
4. 提供“运行诊断”入口，调用 `/api/diagnostics/quotes` 并展示 DNS / 连通性摘要。
5. 保留现有重试按钮和 K 线图，不做图表交互重构。

前端展示应保持克制：只告诉用户发生了什么、下一步检查什么，不展示长堆栈或大段技术文本。

## 7. 测试计划

后端单元测试：

1. 东方财富成功时返回 `akshare:eastmoney`。
2. 东方财富抛网络异常时 fallback 到新浪，返回 `akshare:sina`。
3. 东方财富返回空 DataFrame 时 fallback 到新浪。
4. 东方财富和新浪都失败时返回分类错误，不泄露底层长异常到 API。
5. fallback 不捕获明显编程错误或不支持证券类型错误。
6. `QuoteService` 能读取历史 `akshare` 缓存和新 provider-specific 缓存。
7. 同一日期多来源缓存返回前可去重。
8. DNS 私有地址、loopback、IPv6 unique-local、解析失败分类正确。

API 测试：

1. chart API 返回 `quote_sources` 和 `quote_error_code`。
2. quote 失败时仍返回 markers。
3. `/api/diagnostics/quotes` 返回稳定结构，测试中 mock DNS 和 HTTP probe。

前端验证：

1. `npm.cmd run lint`
2. `npm.cmd run build`
3. 手工或浏览器验证失败 banner、来源展示、诊断入口、重试入口。

全量验证：

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv run pytest
```

```powershell
cd frontend
$env:npm_config_cache = "$((Resolve-Path ..).Path)\.npm-cache"
npm.cmd run lint
npm.cmd run build
```

## 8. 验收标准

1. 后端测试全部通过。
2. 股票主源异常和主源空结果都能触发新浪 fallback。
3. ETF 主源异常和主源空结果都能触发新浪 fallback。
4. 可转债失败时返回友好分类错误，不影响交易标记展示。
5. chart API 不返回长 Python / requests 异常作为用户可见错误。
6. chart API 能返回实际行情来源。
7. DNS 被解析到 `127.*`、`::1`、私有地址、link-local 或 IPv6 unique-local 时，诊断结果能明确指出风险。
8. 前端能展示友好错误、实际来源和诊断结果摘要。
9. README 和相关验收文档与实现状态一致。

## 9. 建议实施切片

### Slice 1：内部行情契约和 provider source

更新 quote adapter 内部返回结构、`QuoteService` 缓存读写和 API schema。先用 fake adapter 测试验证不破坏已有 chart API。

### Slice 2：fallback 和错误分类

补齐空结果 fallback，收窄 fallback 捕获范围，新增结构化错误类型和日志。同步更新 adapter / service 测试。

### Slice 3：诊断 API

实现 DNS 分类和基础连通性探测，API 层返回稳定 JSON。所有外部网络探测在测试中 mock，不依赖真实公网。

### Slice 4：前端展示

更新类型、行情 banner、来源展示和诊断入口。保持现有 SVG K 线图不动。

### Slice 5：文档和验收

更新 README、MVP acceptance 或 post-MVP 文档中的测试数量、fallback 状态和诊断说明。

## 10. 风险和约束

1. 复用 `daily_quotes.source` 可以避免迁移，但需要处理旧 `akshare` 缓存和新 provider-specific 缓存并存时的去重。
2. AkShare 上游接口可能变化，诊断 host 需要以实施时本地 AkShare 版本实际调用为准。
3. 网络诊断只能提示高概率原因，不能保证外部行情源一定可用。
4. 如果实施中发现必须新增数据库字段，应暂停并先补充迁移方案，不应在本轮临时硬改表结构。

## 11. 确认门槛

本计划确认后再启动开发。确认前不改后端、前端业务代码。

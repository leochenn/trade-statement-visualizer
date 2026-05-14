# 交易交割单可视化系统 MVP 技术设计

日期：2026-05-14

关联文档：

- `docs/plans/2026-05-14-mvp-requirements.md`
- `scripts/statement_reader.py`
- `scripts/README.md`

## 1. 设计目标

本技术设计用于指导 MVP 正式开发。目标不是覆盖未来完整投资分析系统，而是把 PRD 中确认的核心链路落到可实现架构：

1. 本地 Web 应用导入固定格式交割单。
2. 后端解析并持久化原始记录、买卖事件、证券列表和行情缓存。
3. 前端展示证券列表、日 K 线、买卖聚合标记和明细弹窗。
4. 行情数据按需获取，失败不阻断整体使用。
5. 通过样例交割单建立稳定的回归测试基准。

MVP 继续坚持 YAGNI：不做登录、多用户、云部署、收益计算、多券商模板、复权切换和桌面安装包。

## 2. 技术栈决策

### 2.1 推荐方案

| 层 | 技术 | 理由 |
| --- | --- | --- |
| 后端 | Python + FastAPI | AkShare 是 Python 生态，现有交割单读取脚本也是 Python；FastAPI 适合提供本地 HTTP API，并自动生成 OpenAPI 文档 |
| 数据库 | SQLite | 单用户本地应用足够；部署简单；支持事务、索引和唯一约束 |
| ORM / 迁移 | SQLAlchemy + Alembic | 明确建模和后续迁移；比直接散落 SQL 更利于维护 |
| 前端 | React + TypeScript + Vite | 本地 Web UI 开发效率高；组件化适合证券列表、图表、弹窗拆分 |
| 图表 | Apache ECharts | 内置 K 线图、缩放、tooltip、markPoint/custom series 能力，适合中文金融可视化 |
| 行情源 | AkShare 适配层 | MVP 默认免费数据源；通过接口隔离，后续可替换东方财富直连或 TuShare |
| 测试 | pytest + React Testing Library / Playwright | 后端优先做解析和入库回归；前端关键交互可后置到垂直切片稳定后补齐 |

### 2.2 被排除方案

| 方案 | 不采用原因 |
| --- | --- |
| 纯前端本地应用 | 浏览器端直接解析文件可行，但 AkShare 无法在浏览器运行；行情跨域和本地持久化会复杂化 |
| Streamlit / Dash | 能快速出图，但交互、布局、弹窗和后续工程化扩展弱于前后端分离 |
| Electron / Tauri 桌面应用 | MVP 阶段增加打包、升级和平台兼容成本，暂不必要 |
| 云端 Web 服务 | 交割单隐私敏感，且当前是单用户场景；云部署会引入账号、安全和备份复杂度 |
| PostgreSQL | 单用户本地应用过重；SQLite 已满足当前并发和数据量 |

## 3. 总体架构

MVP 采用本地前后端分离架构：

```text
Browser
  React + ECharts
    |
    | HTTP JSON API
    v
FastAPI local server
  Import service
  Statement parser
  Security classifier
  Quote service
  SQLite repository
    |
    v
SQLite database file

External network, only when fetching quotes:
FastAPI quote adapter -> AkShare -> public quote providers
```

本地开发时前端由 Vite dev server 提供，后端由 FastAPI/Uvicorn 提供。生产或本地长期使用时，可以先保持两个进程；后续如需要简化启动体验，再让 FastAPI 托管前端静态构建产物。

隐私边界：交割单文件和交易明细只进入本地后端和 SQLite。请求行情源时只传证券代码、日期范围和行情类型，不传用户交易记录。

## 4. 项目结构建议

```text
backend/
  app/
    main.py
    api/
      imports.py
      securities.py
      quotes.py
    core/
      config.py
      errors.py
    db/
      base.py
      session.py
      models.py
      migrations/
    services/
      import_service.py
      statement_parser.py
      security_classifier.py
      quote_service.py
      quote_range.py
    quote_adapters/
      base.py
      akshare_adapter.py
    schemas/
      imports.py
      securities.py
      quotes.py
  tests/
    fixtures/
    test_statement_parser.py
    test_import_service.py
    test_security_classifier.py
frontend/
  src/
    api/
    components/
      SecurityList.tsx
      KLineChart.tsx
      TradeMarkerDialog.tsx
      ImportPanel.tsx
    pages/
      DashboardPage.tsx
    types/
    styles/
scripts/
  statement_reader.py
  README.md
docs/
  plans/
```

`scripts/statement_reader.py` 不应直接成为生产模块的唯一入口。正式开发时应把其中稳定逻辑迁移到 `backend/app/services/statement_parser.py`、`security_classifier.py` 和相关测试中，脚本继续保留为诊断工具。

## 5. 后端设计

### 5.1 核心模块

| 模块 | 职责 |
| --- | --- |
| `StatementParser` | 识别 GB18030/UTF-8 编码、按 TSV 读取伪 `.xls`、清洗 `="..."`、校验必需字段 |
| `TradeRecordNormalizer` | 标准化日期、时间、Decimal 金额、唯一键、源文件行号 |
| `SecurityClassifier` | 根据代码前缀和名称识别股票、ETF、可转债 |
| `ImportService` | 负责导入事务、去重、归档原始记录、生成买卖事件和证券聚合 |
| `QuoteService` | 判断缓存覆盖范围、计算起始日期、调用行情适配器、写入行情数据 |
| `QuoteAdapter` | 定义统一行情接口，MVP 实现 `AkShareQuoteAdapter` |
| `Repository` | 封装数据库读写，避免业务逻辑散落 SQL |

### 5.2 导入流程

```text
POST /api/imports
  -> 保存上传文件到临时目录
  -> StatementParser 读取并清洗记录
  -> 校验字段完整性
  -> 开启数据库事务
  -> 创建 import_batches
  -> 按成交编号或 fallback key 去重
  -> 插入 trade_records 原始记录
  -> 对买入/卖出记录执行 SecurityClassifier
  -> 写入 trade_events
  -> upsert securities 聚合信息
  -> 写入 unrecognized_records
  -> 更新 import_batches 统计
  -> 提交事务
  -> 删除临时文件
  -> 返回导入摘要
```

导入必须是幂等的。重复导入同一文件时，`trade_records` 和 `trade_events` 不应重复增长，导入摘要应能报告 `skipped_rows`。

### 5.3 数据库表

#### import_batches

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| id | integer | primary key |
| file_name | text | not null |
| file_sha256 | text | not null |
| imported_at | datetime | not null |
| total_rows | integer | not null |
| inserted_rows | integer | not null |
| skipped_rows | integer | not null |
| trade_rows | integer | not null |
| recognized_symbols | integer | not null |
| unrecognized_rows | integer | not null |
| status | text | `success` / `failed` |
| error_message | text | nullable |

#### trade_records

保存交割单原始记录。建议字段使用英文列名，保留原始中文字段值。

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| id | integer | primary key |
| import_batch_id | integer | foreign key |
| source_line | integer | not null |
| unique_key | text | unique, not null |
| trade_id | text | nullable |
| trade_date | text | `YYYYMMDD`, not null |
| trade_time | text | `HH:mm:ss`, not null |
| holder_code | text | not null |
| security_code | text | not null |
| security_name | text | not null |
| order_type | text | not null |
| trade_price | numeric | not null |
| trade_quantity | numeric | not null |
| trade_amount | numeric | not null |
| cash_amount | numeric | not null |
| commission | numeric | not null |
| stamp_tax | numeric | not null |
| transfer_fee | numeric | not null |
| other_fee | numeric | not null |
| raw_payload | json/text | not null |
| created_at | datetime | not null |

SQLite 没有严格 Decimal 类型，金额可以用 `TEXT` 保存 Decimal 字符串，或用 `NUMERIC` 配合应用层 Decimal。为避免金融金额二进制浮点误差，后端内部统一使用 `Decimal`。

#### trade_events

只保存真实买卖事件。

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| id | integer | primary key |
| trade_record_id | integer | unique, foreign key |
| security_code | text | indexed |
| security_name | text | not null |
| security_type | text | `stock` / `etf` / `convertible_bond` |
| side | text | `buy` / `sell` |
| trade_date | text | indexed |
| trade_time | text | not null |
| price | numeric/text | not null |
| quantity | numeric/text | not null |
| amount | numeric/text | not null |
| cash_amount | numeric/text | not null |
| fees_total | numeric/text | not null |

#### securities

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| code | text | primary key |
| name | text | not null |
| type | text | not null |
| first_trade_date | text | not null |
| last_trade_date | text | not null |
| buy_count | integer | not null |
| sell_count | integer | not null |
| quote_status | text | `not_loaded` / `cached` / `partial` / `failed` |
| quote_error | text | nullable |
| quote_fetched_until | text | nullable |
| updated_at | datetime | not null |

#### daily_quotes

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| id | integer | primary key |
| security_code | text | indexed |
| trade_date | text | indexed |
| open | numeric/text | not null |
| high | numeric/text | not null |
| low | numeric/text | not null |
| close | numeric/text | not null |
| volume | numeric/text | nullable |
| amount | numeric/text | nullable |
| adjust_mode | text | fixed `none` |
| source | text | not null |
| fetched_at | datetime | not null |

唯一约束：`security_code + trade_date + adjust_mode + source`。

#### unrecognized_records

保存未识别的买卖记录，不影响证券列表。

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| id | integer | primary key |
| trade_record_id | integer | unique, foreign key |
| security_code | text | not null |
| security_name | text | not null |
| order_type | text | not null |
| reason | text | not null |
| created_at | datetime | not null |

## 6. 行情设计

### 6.1 统一接口

```python
class QuoteAdapter:
    def fetch_daily_quotes(
        self,
        code: str,
        security_type: str,
        start_date: str,
        end_date: str,
        adjust: str = "none",
    ) -> list[DailyQuote]:
        ...
```

MVP 中 `adjust` 固定为 `none`，但保留参数，避免后续做复权切换时重构接口。

### 6.2 AkShare 映射

初始实现建议：

| 类型 | AkShare 接口 | 参数要点 |
| --- | --- | --- |
| 股票 | `stock_zh_a_hist` | `symbol=六位代码`，`period=daily`，`adjust=""` |
| ETF | `fund_etf_hist_em` | `symbol=六位代码`，`period=daily`，`adjust=""` |
| 可转债 | `bond_zh_hs_cov_daily` | `symbol=带市场前缀代码`，例如 `sh113542` / `sz128039` |

市场前缀规则：

| 代码前缀 | 市场前缀 |
| --- | --- |
| `110/111/113/118/510/511/512/513/515/516/517/518/519/560/561/562/563/588/589/600/601/603/605/688/689` | `sh` |
| `000/001/002/003/159/300/301/123/127/128` | `sz` |

该规则应封装为独立函数并有单元测试。若 AkShare 对部分 ETF 或转债接口返回空数据，先记录失败状态和错误原因，不在 MVP 中引入第二数据源自动兜底。

### 6.3 缓存补齐策略

1. 用户选中证券时，后端根据 `first_trade_date` 计算目标起始日期。
2. MVP 可先用自然日提前 45 天作为近似，保证覆盖“提前 30 个交易日”；后续再根据交易日历精确回退。
3. 查询 `daily_quotes` 已缓存的最早和最晚日期。
4. 若缓存为空，则请求完整目标区间。
5. 若缓存存在但右侧缺口，则只请求最后缓存日之后的数据。
6. 写入时使用唯一约束 upsert，避免重复。
7. 成功后更新 `securities.quote_status` 和 `quote_fetched_until`。
8. 失败时更新 `quote_status=failed` 和 `quote_error`。

## 7. API 设计

### 7.1 导入

`POST /api/imports`

请求：`multipart/form-data`，字段 `file`。

响应：

```json
{
  "batch_id": 1,
  "file_name": "20260514交割单查询.xls",
  "total_rows": 1184,
  "inserted_rows": 1184,
  "skipped_rows": 0,
  "trade_rows": 947,
  "recognized_symbols": 70,
  "unrecognized_rows": 0
}
```

### 7.2 证券列表

`GET /api/securities?query=&type=&sort=last_trade_date&order=desc`

响应返回证券列表、买卖次数、最近交易日和行情状态。

### 7.3 证券详情

`GET /api/securities/{code}`

返回证券基础信息、交易日期范围和行情状态。

### 7.4 行情和标记

`GET /api/securities/{code}/chart`

行为：

1. 默认触发行情缓存检查和按需补齐。
2. 返回 K 线数组、聚合标记数组和行情状态。
3. 如果行情失败，返回 `quote_status=failed`，同时仍返回可用的交易标记或交易摘要。

响应结构：

```json
{
  "security": {
    "code": "002807",
    "name": "江阴银行",
    "type": "stock"
  },
  "quote_status": "cached",
  "quotes": [
    {
      "date": "2024-06-06",
      "open": "3.91",
      "high": "3.98",
      "low": "3.88",
      "close": "3.95"
    }
  ],
  "markers": [
    {
      "date": "2024-06-06",
      "side": "buy",
      "count": 3,
      "quantity": "10000",
      "amount": "39200.00"
    }
  ]
}
```

### 7.5 标记明细

`GET /api/securities/{code}/trade-groups/{date}/{side}`

返回同一证券、同一日期、同一方向的汇总和逐笔成交。

### 7.6 重试行情

`POST /api/securities/{code}/quotes/retry`

清除该证券最近错误状态，重新执行行情补齐。

## 8. 前端设计

### 8.1 页面结构

MVP 只有一个主页面 `DashboardPage`：

```text
顶部：导入入口、导入结果提示
左侧：证券列表、搜索、类型筛选、排序
右侧：证券标题、行情状态、K 线图、错误重试按钮
弹窗：买卖聚合标记明细
```

### 8.2 组件职责

| 组件 | 职责 |
| --- | --- |
| `ImportPanel` | 文件选择、上传、导入结果展示 |
| `SecurityList` | 搜索、筛选、排序、证券状态展示 |
| `KLineChart` | 将后端 quotes 和 markers 转换为 ECharts option |
| `TradeMarkerDialog` | 展示聚合汇总和逐笔成交 |
| `QuoteStatusBanner` | 展示未加载、加载中、失败、已缓存等状态 |

### 8.3 图表实现要点

ECharts 数据结构建议：

1. xAxis 使用交易日期。
2. candlestick series 使用 `[open, close, low, high]`。
3. 买入和卖出标记使用 scatter/custom series，不直接塞进 candlestick series。
4. 买入标记放在当日最低价下方，卖出标记放在当日最高价上方，减少遮挡。
5. 点击标记时读取 `code + date + side`，调用明细 API。
6. 图表应支持 dataZoom，默认展示全区间。

如果行情缺失，右侧不渲染空白图误导用户，应显示失败原因和重试按钮，同时展示该证券交易明细入口。

## 9. 错误处理

| 场景 | 处理 |
| --- | --- |
| 文件编码无法识别 | 返回导入失败，提示仅支持当前券商导出的固定格式 |
| 必需字段缺失 | 返回缺失字段列表 |
| 重复导入 | 跳过重复记录，导入仍成功 |
| 数字字段无法解析 | 当前行进入失败详情，整个批次回滚；MVP 不做部分成功 |
| 买卖记录证券类型未知 | 写入未识别列表，不进入证券列表 |
| 行情接口失败 | 更新证券行情状态为 failed，不影响其他证券 |
| 行情返回空 | 视为失败，记录 `empty quote response` |
| 前端图表数据为空 | 显示空状态，不渲染误导性坐标轴 |

导入批次建议使用事务。只要解析后的有效记录入库过程中发生结构性错误，应回滚整个批次，避免半导入状态。

## 10. 测试策略

### 10.1 后端单元测试

必须覆盖：

1. `="..."` 清洗。
2. GB18030 TSV 读取。
3. 必需字段校验。
4. `买入/卖出` 过滤。
5. 股票、ETF、可转债分类规则。
6. 成交编号去重。
7. fallback unique key 生成。
8. 可转债沪深倍率检查不影响原始金额保存。

### 10.2 导入回归测试

使用样例交割单建立回归指标：

| 指标 | 期望 |
| --- | ---: |
| 原始记录数 | 1184 |
| 有效字段数 | 15 |
| 买卖记录数 | 947 |
| 非买卖记录数 | 237 |
| 真实买卖证券代码数 | 70 |
| 股票买卖记录数 | 496 |
| ETF 买卖记录数 | 156 |
| 可转债买卖记录数 | 295 |
| 未识别买卖记录数 | 0 |

### 10.3 API 测试

优先覆盖：

1. 导入成功响应。
2. 重复导入幂等性。
3. 证券列表排序和筛选。
4. 行情失败时 chart API 仍返回可理解状态。
5. 标记明细聚合数量和金额正确。

### 10.4 前端测试

MVP 初期不追求完整前端测试覆盖。建议在垂直切片稳定后补：

1. 导入结果展示。
2. 证券搜索和类型筛选。
3. 行情失败状态展示。
4. 点击标记打开明细弹窗。

## 11. 实施切片

建议按垂直切片推进，避免先搭过多框架但无法验证核心链路。

1. 后端项目骨架、SQLite 连接、健康检查 API。
2. 迁移 `statement_reader.py` 核心逻辑到正式 parser，并补测试。
3. 实现导入 API、表结构和重复导入幂等。
4. 实现证券列表 API 和基础前端列表。
5. 实现交易聚合明细 API，不接行情也能查看单只证券交易。
6. 实现 AkShare 行情适配器和缓存补齐。
7. 实现 K 线图、买卖标记和明细弹窗。
8. 补充失败状态、重试入口和回归测试。

第一个可验收里程碑应是：导入样例文件后，前端能看到 70 个真实买卖证券，并能查看 `002807 江阴银行` 的逐笔买卖明细。不要等行情和图表全部完成后才第一次端到端验证。

## 12. 风险和应对

| 风险 | 应对 |
| --- | --- |
| AkShare 接口不稳定或字段变化 | 通过 `QuoteAdapter` 隔离；记录原始错误；后续可加第二数据源 |
| 免费行情源限频 | 按需获取、本地缓存、失败重试，不批量强拉全部证券 |
| 交易日提前 30 日计算不精确 | MVP 用自然日提前 45 天覆盖；后续接交易日历 |
| SQLite Decimal 精度 | 应用层使用 Decimal，数据库保存 Decimal 字符串或 NUMERIC，禁止 float 参与金额计算 |
| 前端 K 线标记遮挡 | 使用聚合标记，买入置于 low 下方，卖出置于 high 上方，点击查看明细 |
| 多次导入数据污染 | `unique_key` 唯一约束和事务回滚 |
| 原始交割单隐私 | 文件不上传云端；本地临时文件导入后删除；数据库保存在本地 |

## 13. 开发环境建议

后端：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install fastapi[standard] sqlalchemy alembic akshare pytest
fastapi dev app\main.py
```

前端：

```powershell
cd frontend
npm create vite@latest . -- --template react-ts
npm install
npm install echarts
npm run dev
```

实际开发时建议先由实现计划确认包管理器和命令。若项目采用 `uv` 或 `pnpm`，应在实施计划中统一，避免混用。

## 14. 参考资料

以下资料用于确认技术选型和接口方向：

1. FastAPI 官方文档：https://fastapi.tiangolo.com/
2. Python `sqlite3` 官方文档：https://docs.python.org/3/library/sqlite3.html
3. SQLite 官方说明：https://www.sqlite.org/about.html
4. React 官方文档：https://react.dev/learn
5. Vite 官方文档：https://vite.dev/guide/
6. Apache ECharts 官方手册：https://echarts.apache.org/handbook/en/get-started/
7. AKShare 官方文档：https://akshare.akfamily.xyz/
8. AKShare 股票历史行情文档：https://akshare.akfamily.xyz/data/stock/stock.html
9. AKShare ETF 历史行情文档：https://akshare.akfamily.xyz/data/fund/fund_public.html
10. AKShare 可转债历史行情文档：https://akshare.akfamily.xyz/data/bond/bond.html

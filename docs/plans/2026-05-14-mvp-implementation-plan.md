# 交易交割单可视化系统 MVP 实施计划

日期：2026-05-14

关联文档：

- `docs/plans/2026-05-14-mvp-requirements.md`
- `docs/plans/2026-05-14-mvp-technical-design.md`
- `scripts/statement_reader.py`
- `scripts/README.md`

## 1. 目标

本计划用于指导正式开发，把 PRD 和技术设计拆成可执行任务。实施原则是先做可验证的端到端切片，再逐步补齐行情、图表和交互，不先搭建过重框架。

MVP 完成标准：

1. 可以导入样例交割单。
2. 可以持久化原始记录、买卖事件、证券列表。
3. 可以在前端看到 70 个真实买卖证券。
4. 可以查看单只证券的聚合交易明细。
5. 可以按需获取不复权日 K。
6. 可以在 K 线图上展示买卖聚合标记，并点击查看逐笔明细。
7. 重复导入、行情失败、空数据等场景有明确处理。

## 2. 当前环境事实

在当前开发机上已验证：

| 工具 | 状态 |
| --- | --- |
| Python | `3.13.5` |
| Node.js | `v22.17.1` |
| uv | `0.8.5` |
| npm | `npm.cmd --version` 可用，版本 `10.9.2` |
| pnpm | 未安装 |

PowerShell 直接执行 `npm` 会被执行策略拦截，应使用 `npm.cmd`。前端命令在 Windows PowerShell 中统一写成 `npm.cmd ...`，避免开发时误判为 Node 环境不可用。

## 3. 包管理和启动策略

### 3.1 后端

优先使用 `uv` 管理 Python 项目和虚拟环境。理由：当前环境已有 uv，依赖安装和命令执行更快，也便于后续锁定依赖。

建议命令：

```powershell
cd backend
uv init
uv add "fastapi[standard]" sqlalchemy alembic akshare pydantic-settings python-multipart
uv add --dev pytest pytest-cov
uv run fastapi dev app\main.py
```

如果 uv 在后续环境不可用，再退回 `python -m venv + pip`。不要两套方案混用。

### 3.2 前端

使用 `npm.cmd`。不引入 pnpm，除非后续明确安装并统一迁移。

建议命令：

```powershell
cd frontend
npm.cmd create vite@latest . -- --template react-ts
npm.cmd install
npm.cmd install echarts
npm.cmd run dev
```

### 3.3 本地数据位置

开发期 SQLite 数据库建议放在：

```text
backend/data/trade_visualizer.dev.sqlite3
```

`backend/data/` 应加入 `.gitignore`，避免提交个人交易数据和行情缓存。

## 4. 阶段一：后端骨架和数据库基础

目标：建立可运行后端，为导入模块提供稳定落点。

任务：

1. 创建 `backend/` 项目。
2. 配置 FastAPI 应用入口 `backend/app/main.py`。
3. 添加健康检查接口 `GET /api/health`。
4. 配置 SQLAlchemy engine/session。
5. 配置 Alembic 迁移目录。
6. 添加基础配置文件，例如数据库路径、CORS、日志级别。
7. 添加 `.gitignore`，排除虚拟环境、SQLite 数据库、缓存和前端构建产物。

验收：

1. `uv run fastapi dev app\main.py` 能启动。
2. `GET /api/health` 返回 `{ "status": "ok" }`。
3. 测试环境可以创建临时 SQLite 数据库。
4. 数据库文件不会被 Git 跟踪。

建议测试：

```powershell
cd backend
uv run pytest
```

## 5. 阶段二：交割单解析模块迁移

目标：把 `scripts/statement_reader.py` 中验证过的逻辑迁移到正式后端模块，并建立单元测试。

任务：

1. 创建 `backend/app/services/statement_parser.py`。
2. 迁移 `clean_cell`、编码 fallback、TSV 读取、尾随空列忽略、必需字段校验。
3. 创建 `backend/app/services/security_classifier.py`。
4. 迁移股票、ETF、可转债识别规则。
5. 创建 `backend/app/services/trade_record_normalizer.py`。
6. 实现日期、时间、Decimal 金额、费用字段规范化。
7. 实现 `成交编号` 优先、组合键兜底的唯一键生成。
8. 将样例交割单作为本地测试 fixture 使用，但不要提交真实交割单到仓库。

验收：

1. 解析样例交割单得到 1184 条记录。
2. 有效字段数为 15。
3. 买卖记录数为 947。
4. 真实买卖证券代码数为 70。
5. 股票、ETF、可转债买卖记录数分别为 496、156、295。
6. 证券代码始终是字符串，前导零不丢失。

测试重点：

1. `="002807"` 清洗为 `002807`。
2. GB18030 文件读取正常。
3. 缺少必需字段时报明确错误。
4. `买入/卖出` 被识别为交易，`配号/红利/派息` 不被识别为交易。
5. 可转债沪深金额倍率检查不影响原始金额保存。

## 6. 阶段三：数据库模型和导入 API

目标：完成交割单导入、幂等去重和核心数据入库。

任务：

1. 创建表模型：`import_batches`、`trade_records`、`trade_events`、`securities`、`daily_quotes`、`unrecognized_records`。
2. 使用 Alembic 生成并执行初始迁移。
3. 实现 `ImportService`。
4. 实现 `POST /api/imports` 文件上传接口。
5. 插入原始记录时按 `unique_key` 去重。
6. 只为 `买入/卖出` 且已识别证券类型的记录生成 `trade_events`。
7. 聚合更新 `securities` 的买入次数、卖出次数、首末交易日期。
8. 未识别买卖记录写入 `unrecognized_records`。

验收：

1. 首次导入样例文件返回 `total_rows=1184`、`trade_rows=947`、`recognized_symbols=70`。
2. 再次导入同一文件时，不产生重复 `trade_records` 和 `trade_events`。
3. 导入失败时事务回滚，不留下半导入数据。
4. `securities` 表包含 70 个真实买卖证券。

API 验收：

```text
POST /api/imports
```

返回导入批次摘要，字段与技术设计保持一致。

## 7. 阶段四：证券列表和交易明细 API

目标：在不依赖行情源的情况下，先完成可用的交易数据浏览闭环。

任务：

1. 实现 `GET /api/securities`。
2. 支持 `query`、`type`、`sort`、`order` 参数。
3. 实现 `GET /api/securities/{code}`。
4. 实现 `GET /api/securities/{code}/trade-groups`，返回该证券按日期和方向聚合的交易组。
5. 实现 `GET /api/securities/{code}/trade-groups/{date}/{side}`，返回汇总和逐笔成交。
6. 所有金额响应使用字符串，避免前端接收浮点误差。

验收：

1. 可以查询到 `002807 江阴银行`。
2. 证券列表支持代码和名称搜索。
3. 单只证券能返回买入/卖出聚合记录。
4. 同一日期同一方向多笔成交能正确汇总。
5. 明细中包含成交时间、价格、数量、金额、发生金额、费用、成交编号。

第一个端到端里程碑：

导入样例文件后，即使还没有前端和行情，也可以通过 API 验证 70 个证券和 `002807` 的交易明细。

## 8. 阶段五：前端基础界面

目标：先做无行情版本的前端，验证导入、证券列表和交易明细。

任务：

1. 创建 `frontend/` Vite React TypeScript 项目。
2. 配置 API base URL。
3. 创建 `DashboardPage`。
4. 创建 `ImportPanel`，支持上传交割单。
5. 创建 `SecurityList`，展示证券代码、名称、类型、买卖次数、最近交易日、行情状态。
6. 创建基础详情区，展示选中证券的交易聚合列表。
7. 创建 `TradeMarkerDialog` 的早期版本，用于展示逐笔成交明细。

验收：

1. 浏览器可以上传样例交割单。
2. 导入后左侧展示 70 个证券。
3. 可以搜索 `江阴银行` 或 `002807`。
4. 点击证券后可以看到交易聚合列表。
5. 点击聚合项可以看到逐笔明细。

注意：

这一阶段不接 K 线图。先验证业务数据链路，再接行情和 ECharts。

## 9. 阶段六：行情适配和缓存

目标：完成 AkShare 行情获取、缓存补齐和失败状态管理。

任务：

1. 创建 `quote_adapters/base.py`。
2. 创建 `quote_adapters/akshare_adapter.py`。
3. 实现市场前缀推导函数并测试。
4. 股票使用 `stock_zh_a_hist`。
5. ETF 使用 `fund_etf_hist_em`。
6. 可转债使用 `bond_zh_hs_cov_daily`。
7. 实现 `QuoteService`，负责缓存范围判断、自然日提前 45 天、缺口补齐、upsert。
8. 实现 `POST /api/securities/{code}/quotes/retry`。
9. 实现或完善 `GET /api/securities/{code}/chart`。

验收：

1. 选择某只证券时能拉取不复权日 K。
2. 重复选择同一证券不重复请求完整行情。
3. 行情写入 `daily_quotes`。
4. 行情失败时 `securities.quote_status=failed`，错误信息可见。
5. 其他证券不受失败证券影响。

风险控制：

1. 不在导入后批量拉取所有 70 个证券。
2. 不在 MVP 自动引入第二行情源兜底。
3. AkShare 返回空数据时视为失败并记录。

## 10. 阶段七：K 线图和买卖标记

目标：完成 MVP 的核心可视化体验。

任务：

1. 安装并封装 ECharts。
2. 创建 `KLineChart`。
3. 将后端 quotes 转换为 candlestick 数据。
4. 将 markers 转换为买入/卖出 scatter 或 custom series。
5. 买入标记放在当日 low 下方，卖出标记放在 high 上方。
6. 点击标记后调用明细 API。
7. `TradeMarkerDialog` 展示当日同方向汇总和逐笔成交。
8. 添加 `QuoteStatusBanner`，展示未加载、加载中、失败、已缓存。
9. 添加重试按钮。

验收：

1. 单只证券页面显示不复权日 K。
2. 买入和卖出标记有明显区分。
3. 同一天同方向多笔交易只显示一个标记。
4. 同一天既买又卖时显示两个方向标记。
5. 点击标记能看到汇总和逐笔明细。
6. 行情失败时不渲染误导性空 K 线图。

## 11. 阶段八：回归、清理和 MVP 验收

目标：稳定 MVP，避免只在样例路径上“看起来能跑”。

任务：

1. 补齐后端回归测试。
2. 补齐关键 API 测试。
3. 增加前端基础交互测试或至少手工验收清单。
4. 清理临时文件、日志和调试代码。
5. 编写项目 README，说明启动、导入、数据存储位置和隐私边界。
6. 检查 `.gitignore`，确保数据库、上传文件、构建产物不会提交。
7. 运行完整验收。

最终验收清单：

1. 导入样例文件成功。
2. 原始记录数为 1184。
3. 买卖记录数为 947。
4. 证券列表数量为 70。
5. 重复导入不产生重复数据。
6. `002807 江阴银行` 能查看交易明细。
7. 至少一只股票、一只 ETF、一只可转债能成功显示 K 线。
8. K 线标记按日期和方向聚合。
9. 点击标记展示逐笔明细。
10. 模拟行情失败时，界面显示失败状态并可重试。

## 12. 推荐开发顺序

不要先做完整 UI，也不要先接行情。推荐顺序：

1. 后端骨架。
2. Parser 和分类测试。
3. 导入入库。
4. 证券列表 API。
5. 前端无行情版本。
6. 行情缓存。
7. K 线图。
8. 错误处理和回归。

理由：交割单解析和导入是全系统地基。如果这部分不稳，后面图表做得再好也会不断返工。

## 13. 暂不做事项

以下事项明确推迟，避免拖慢 MVP：

1. Docker 化。
2. Electron/Tauri 桌面壳。
3. 登录和权限。
4. 云端部署。
5. 多券商模板。
6. 收益率、持仓成本、盈亏计算。
7. 复权切换。
8. 手动行情 CSV 上传。
9. 自动同步或备份。
10. 多数据源自动兜底。

## 14. 开发过程中的提交建议

建议按阶段提交，不要做一个巨大提交：

1. `chore: scaffold backend`
2. `feat: add statement parser`
3. `feat: persist imported trades`
4. `feat: expose securities APIs`
5. `chore: scaffold frontend`
6. `feat: add import and security list UI`
7. `feat: add quote cache service`
8. `feat: render kline chart markers`
9. `test: add MVP regression coverage`
10. `docs: add runbook`

每个提交都应能解释清楚做了什么，并尽量保持测试可运行。

## 15. 第一轮开发启动条件

开始正式开发前，应确认：

1. 是否同意后端使用 `uv`。
2. 是否接受前端使用 `npm.cmd`，不引入 pnpm。
3. 是否允许把样例交割单仅作为本地测试输入，不提交到 Git。
4. 是否先实现“无行情交易浏览切片”，再接 K 线。

如果以上都认可，第一轮开发应从“阶段一：后端骨架和数据库基础”开始。

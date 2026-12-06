# Trade Statement Visualizer

本地单用户的 A 股交割单可视化工具。项目用于导入券商导出的固定格式交割单，识别真实买卖过的股票、ETF 和可转债，按需获取不复权日 K，并在图表上展示买入 / 卖出聚合标记与逐笔成交明细。

当前状态：MVP，本地开发和个人复盘可用。

## 目录

- [功能特性](#功能特性)
- [技术栈](#技术栈)
- [项目结构](#项目结构)
- [前置要求](#前置要求)
- [快速开始](#快速开始)
- [使用流程](#使用流程)
- [常用 API](#常用-api)
- [验证命令](#验证命令)
- [数据维护](#数据维护)
- [隐私与安全](#隐私与安全)
- [开发规范](#开发规范)
- [后续计划](#后续计划)
- [许可证](#许可证)

## 功能特性

- 导入 GB18030 编码的 TSV 伪 `.xls` 交割单，并清洗 `="..."` 单元格格式。
- 仅将 `买入` / `卖出` 记录作为图表标注事件，其他流水保留为原始记录。
- 自动识别股票、ETF、可转债，并持久化导入批次、原始记录、交易事件、证券列表、未识别记录和行情缓存。
- 支持重复导入去重，避免相同交割单重复写入交易事件。
- 前端支持文件上传、证券搜索筛选、交易聚合列表和逐笔明细弹窗。
- 后端按需通过 AkShare 获取不复权日 K，优先使用东方财富，股票和 ETF 支持新浪 fallback。
- 行情数据写入本地 SQLite 缓存，并记录实际来源，例如 `akshare:eastmoney`、`akshare:sina`。
- K 线图支持最近 60 / 最近 120 / 全部区间、成交量柱、红色 `B` / 绿色 `S` 买卖标记、hover 固定信息条、crosshair、图内拖拽平移、回到最新、行情失败提示、重试入口和行情网络诊断。

## 技术栈

| 模块 | 技术 |
| --- | --- |
| 后端 | FastAPI、SQLAlchemy、Alembic、Pydantic Settings |
| 数据库 | SQLite，本地文件存储 |
| 行情 | AkShare，东方财富优先，新浪 fallback |
| 前端 | React、TypeScript、Vite |
| 图表 | 原生 SVG K 线组件 |
| 测试 | pytest、ESLint、TypeScript build、Playwright |
| 包管理 | uv、npm |

## 项目结构

```text
.
├── backend/                 # FastAPI 后端、数据库模型、服务、迁移和 pytest
│   ├── app/
│   ├── alembic/
│   └── tests/
├── frontend/                # React + TypeScript 前端和 Playwright e2e
│   ├── src/
│   └── e2e/
├── docs/plans/              # 需求、设计、实施计划和交接文档
├── scripts/                 # 开发期辅助脚本
├── start-backend.bat        # Windows 后端启动脚本
├── start-frontend.bat       # Windows 前端启动脚本
└── stop-backend.bat         # Windows 后端端口检查 / 停止脚本
```

`backend/data/`、构建产物、缓存、真实交割单和本地数据库已在 `.gitignore` 中排除。

## 前置要求

- Windows PowerShell。
- Python `>= 3.13`。
- [`uv`](https://docs.astral.sh/uv/)。
- Node.js 与 `npm.cmd`。
- 本机 Edge 或 Chrome，用于运行 Playwright e2e。
- 可访问 AkShare 依赖的外部行情源网络；无法访问时仍可导入交割单，但行情图会显示失败原因。

## 快速开始

### 1. 启动后端

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

健康检查：

```powershell
curl.exe http://127.0.0.1:8000/api/health
```

也可以在仓库根目录运行：

```powershell
.\start-backend.bat
```

如果提示 `Port 8000 is already in use`，可运行 `.\stop-backend.bat` 查看占用进程，并在确认后释放端口。

### 2. 启动前端

PowerShell 下优先使用 `npm.cmd`，避免执行策略拦截 `npm.ps1`。

```powershell
cd frontend
$env:npm_config_cache = "$((Resolve-Path ..).Path)\.npm-cache"
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

打开：

```text
http://127.0.0.1:5173
```

也可以在仓库根目录运行：

```powershell
.\start-frontend.bat
```

前端默认通过 Vite proxy 调用本地后端 `/api`。

## 使用流程

1. 启动后端和前端。
2. 在前端上传券商导出的固定格式交割单。
3. 在证券列表中按代码、名称或类型筛选股票、ETF、可转债。
4. 选择证券后查看不复权日 K、成交量和买卖聚合标记。
5. 点击交易聚合项查看逐笔成交明细。
6. 行情失败时使用重试、清空缓存或行情诊断入口排查本机网络和行情源问题。

## 常用 API

默认 API 前缀为 `/api`。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/health` | 健康检查 |
| `POST` | `/api/imports` | 上传并导入交割单 |
| `GET` | `/api/securities` | 查询证券列表，支持 `query`、`type`、`sort`、`order` |
| `GET` | `/api/securities/{code}` | 查询单只证券概要 |
| `GET` | `/api/securities/{code}/chart` | 查询 K 线、行情状态和买卖标记 |
| `POST` | `/api/securities/{code}/quotes/retry` | 重试获取单只证券行情 |
| `DELETE` | `/api/securities/{code}/quotes/cache` | 清空单只证券行情缓存 |
| `GET` | `/api/securities/{code}/trade-groups` | 查询单只证券交易聚合 |
| `GET` | `/api/securities/{code}/trade-groups/{trade_date}/{side}` | 查询聚合项逐笔明细 |
| `GET` | `/api/diagnostics/quotes` | 检查行情相关域名 DNS 和连通性 |

## 验证命令

后端：

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv run pytest
```

前端：

```powershell
cd frontend
$env:npm_config_cache = "$((Resolve-Path ..).Path)\.npm-cache"
npm.cmd run lint
npm.cmd run build
npm.cmd run test:e2e
```

`test:e2e` 默认从 `127.0.0.1:5175` 开始寻找可用端口临时启动 Vite；如设置 `E2E_PORT`，则使用指定端口。测试使用 mock API 覆盖导入、筛选、选择证券、K 线固定信息条、成交量、图内拖拽平移、行情失败诊断、清空缓存和成交明细弹窗等关键路径，不依赖真实后端或外部行情网络。

默认使用本机 Edge；如需改用 Chrome，可设置：

```powershell
$env:PLAYWRIGHT_BROWSER_CHANNEL = "chrome"
npm.cmd run test:e2e
```

## 数据维护

默认本地数据目录：

```text
backend/data/
```

默认数据库路径：

```text
backend/data/trade_visualizer.dev.sqlite3
```

可通过后端环境变量覆盖默认配置：

| 环境变量 | 说明 |
| --- | --- |
| `TSV_DATA_DIR` | 本地数据目录 |
| `TSV_DATABASE_URL` | SQLAlchemy 数据库连接字符串 |
| `TSV_API_PREFIX` | API 前缀，默认 `/api` |

备份前先停止后端，然后复制数据库文件，例如：

```powershell
Copy-Item backend\data\trade_visualizer.dev.sqlite3 backend\data\trade_visualizer.dev.backup-20260515-143000.sqlite3
```

恢复前同样先停止后端，再用备份文件替换当前数据库文件。不要在后端运行时直接覆盖数据库。

新建空数据库时运行 Alembic 迁移：

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv run alembic upgrade head
```

如果已有数据库已经由当前版本应用创建，且表结构确认正常，可在备份后标记迁移基线：

```powershell
cd backend
uv run alembic stamp head
```

清空单只证券行情缓存：

```powershell
curl.exe -X DELETE http://127.0.0.1:8000/api/securities/002807/quotes/cache
```

该操作只删除指定证券的 K 线缓存，不删除交割单、交易记录或证券信息。

行情网络诊断：

```powershell
curl.exe http://127.0.0.1:8000/api/diagnostics/quotes
```

## 隐私与安全

- 交割单和 SQLite 数据库只保存在本机。
- 调用行情源时只传证券代码和日期范围，不上传用户交割单明细。
- `backend/data/`、`*.xls`、`*.xlsx`、`*.csv`、`*.sqlite3`、缓存和构建产物已被 `.gitignore` 排除。
- 不要提交真实券商导出文件、个人交易数据、数据库备份或行情缓存。
- 行情数据来自第三方公开数据源，仅用于个人复盘和可视化，不构成投资建议。

## 开发规范

- 后端代码位于 `backend/app/`，路由放在 `api/`，数据模型放在 `db/`，请求 / 响应结构放在 `schemas/`，业务逻辑放在 `services/`。
- 后端测试位于 `backend/tests/`，测试文件命名为 `test_*.py`。
- 前端代码位于 `frontend/src/`，组件使用 `PascalCase.tsx`，共享类型放在 `frontend/src/types.ts`，API 调用放在 `frontend/src/api/client.ts`。
- 前端使用 TypeScript、React hooks、2 空格缩进、单引号、无分号。
- 提交信息建议遵循 Conventional Commits，例如 `feat: add quote diagnostics`、`fix: keep kline marker clicks working during pan`。

## 后续计划

当前 MVP 已完成导入、识别、持久化、行情获取、K 线展示、买卖标记、逐笔明细、行情重试、网络诊断和基础测试闭环。后续迭代记录见：

- `docs/plans/2026-05-15-post-mvp-roadmap.md`
- `docs/plans/2026-05-15-technical-debt.md`
- `docs/plans/2026-05-16-kline-reading-experience-implementation-plan.md`

## 许可证

本仓库当前未声明开源许可证。如需公开分发或接受外部贡献，请先补充 `LICENSE` 文件并在本节同步说明。

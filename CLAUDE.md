# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

本地单用户 A 股交割单可视化工具。导入券商交割单（GB18030 TSV 伪 .xls），识别股票/ETF/可转债，按需获取不复权日 K 线，展示买卖聚合标记和逐笔明细。前端 React + 后端 FastAPI，数据全部存储在本地 SQLite。

## 常用命令

### 后端（Python / FastAPI / uv）

```bash
cd backend
uv sync                                                          # 安装依赖
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000  # 启动开发服务器
uv run pytest                                                    # 运行全部测试
uv run pytest tests/test_import_service.py                       # 运行单个测试文件
uv run pytest -k "test_parse"                                    # 按关键字过滤测试
```

### 前端（TypeScript / React / Vite / npm）

```bash
cd frontend
npm.cmd install                                                  # 安装依赖
npm.cmd run dev -- --host 127.0.0.1 --port 5173                 # 启动开发服务器
npm.cmd run lint                                                 # ESLint 检查
npm.cmd run build                                                # TypeScript 编译 + Vite 构建
```

前端无测试脚本。开发环境使用 `npm.cmd`（Windows PowerShell 需要避免执行策略拦截 `npm.ps1`）。

## 架构

```
Browser (React + SVG)
  │  HTTP JSON (/api → Vite proxy → localhost:8000)
  ▼
FastAPI
  ├── Import Pipeline:  StatementParser → TradeRecordNormalizer → SecurityClassifier → ImportService
  ├── Quote Pipeline:   QuoteService → AkShareQuoteAdapter → daily_quotes 缓存
  └── Query Pipeline:   SecurityService → 交易聚合查询
  │
  ▼
SQLite (backend/data/trade_visualizer.dev.sqlite3)
```

### 后端分层

| 层 | 路径 | 职责 |
|---|---|---|
| API | `backend/app/api/` | 路由定义，请求/响应处理 |
| Schemas | `backend/app/schemas/` | Pydantic 模型，类型校验 |
| Services | `backend/app/services/` | 核心业务逻辑（解析、分类、导入、行情、聚合查询） |
| Adapters | `backend/app/quote_adapters/` | 外部数据源适配（AkShare） |
| DB | `backend/app/db/` | SQLAlchemy ORM 模型、引擎、会话管理 |
| Core | `backend/app/core/` | 配置（`TSV_` 前缀环境变量，pydantic-settings） |

### 数据库（6 张表）

- `import_batches` — 导入批次元数据（文件名、SHA256、计数）
- `trade_records` — 原始交割单全部字段（15 字段 + raw JSON）
- `trade_events` — 仅买卖事件，已分类证券类型
- `securities` — 证券主数据聚合（代码、名称、类型、买卖计数、行情状态）
- `daily_quotes` — 不复权日 K 缓存（OHLCV）
- `unrecognized_records` — 未匹配到股票/ETF/可转债的记录

### 前端结构

- `App.tsx` — 全局状态管理（证券列表、选中证券、图表数据、交易分组、明细弹窗）
- `api/client.ts` — 类型化 fetch 封装，6 个 API 函数
- `components/` — 5 个组件：ImportPanel、SecurityList、TradeGroups、KLineChart（纯 SVG）、TradeDetailDialog

## 关键设计决策

- **K 线使用原生 SVG**，非 ECharts（npm registry 问题），后续可替换
- **不复权 K 线**，价格与交割单一致
- **金额全程使用 Decimal 字符串**，避免浮点精度问题
- **行情按需获取**，用户点击证券时才调用 AkShare，非导入时批量拉取
- **导入幂等**，通过 SHA256 检测重复文件，通过 unique_key 去重单条记录
- **隐私边界**，交割单和数据库仅存本机，调用行情源只传代码和日期范围

## 环境说明

- 后端配置通过 `TSV_` 前缀环境变量或 `.env` 文件（`backend/app/core/config.py`）
- 前端 API 基础 URL 可通过 `VITE_API_BASE` 环境变量覆盖，默认 `/api`（由 Vite 代理到后端）
- 本地数据库路径：`backend/data/trade_visualizer.dev.sqlite3`（已 gitignore）
- 所有 `.xls` 文件、`data/`、`node_modules/`、`dist/`、`.venv/` 均已 gitignore

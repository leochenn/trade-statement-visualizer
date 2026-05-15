# Trade Statement Visualizer

本项目是本地单用户的 A 股交割单可视化 MVP。目标是导入固定格式券商交割单，识别真实买卖过的股票、ETF、可转债，按需获取不复权日 K，并在图上展示买入 / 卖出聚合标记和逐笔明细。

## 当前能力

- 导入 GB18030 TSV 伪 `.xls` 交割单，清洗 `="..."` 单元格格式。
- 持久化导入批次、原始记录、买卖事件、证券列表、未识别记录和行情缓存。
- 支持重复导入去重。
- 前端支持文件上传、证券搜索筛选、交易聚合列表和逐笔明细弹窗。
- 后端按需调用 AkShare 获取不复权日 K，优先使用东方财富，股票和 ETF 支持新浪 fallback，并写入本地 SQLite 缓存。
- 后端记录并返回实际行情来源，例如 `akshare:eastmoney`、`akshare:sina`。
- 前端显示 K 线、买入 / 卖出聚合标记、行情失败提示、重试入口和行情诊断结果。

## 隐私边界

交割单和 SQLite 数据库只保存在本机。调用行情源时只传证券代码和日期范围，不传用户交割单明细。

默认本地数据目录：

```text
backend/data/
```

该目录、样例交割单、需求原文、缓存和构建产物均已在 `.gitignore` 中排除。

## 启动后端

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

健康检查：

```powershell
curl.exe http://127.0.0.1:8000/api/health
```

行情网络诊断：

```powershell
curl.exe http://127.0.0.1:8000/api/diagnostics/quotes
```

## 启动前端

PowerShell 下使用 `npm.cmd`，避免执行策略拦截 `npm.ps1`。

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

前端通过 Vite proxy 调用后端 `/api`。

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
```

## 当前实现说明

K 线图当前使用原生 SVG 实现。原因是开发时 npm registry 多次连接失败，无法稳定安装 ECharts。SVG 版本已满足 MVP 的日 K、聚合标记、点击明细和失败兜底；后续如果需要 tooltip、dataZoom 和更强的大数据量交互，可替换为 ECharts 封装。

行情失败时，后端会返回友好的错误分类，并可通过诊断接口检查东方财富 / 新浪相关域名的 DNS 解析和基础连通性。诊断只访问行情域名，不上传交割单或交易明细。

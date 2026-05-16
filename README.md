# Trade Statement Visualizer

本项目是本地单用户的 A 股交割单可视化 MVP。目标是导入固定格式券商交割单，识别真实买卖过的股票、ETF、可转债，按需获取不复权日 K，并在图上展示买入 / 卖出聚合标记和逐笔明细。

## 当前能力

- 导入 GB18030 TSV 伪 `.xls` 交割单，清洗 `="..."` 单元格格式。
- 持久化导入批次、原始记录、买卖事件、证券列表、未识别记录和行情缓存。
- 支持重复导入去重。
- 前端支持文件上传、证券搜索筛选、交易聚合列表和逐笔明细弹窗。
- 后端按需调用 AkShare 获取不复权日 K，优先使用东方财富，股票和 ETF 支持新浪 fallback，并写入本地 SQLite 缓存。
- 后端记录并返回实际行情来源，例如 `akshare:eastmoney`、`akshare:sina`。
- 前端显示默认最近 120 根 K 线、全量概览线、成交量柱、红色 `B` / 绿色 `S` 买卖标记、K 线固定信息条、图内拖拽平移窗口、行情失败提示、重试入口和行情诊断结果。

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

如果 `start-backend.bat` 提示 `Port 8000 is already in use`，可运行根目录的 `stop-backend.bat` 查看占用进程，并在确认后释放端口。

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
npm.cmd run test:e2e
```

`test:e2e` 默认从 `127.0.0.1:5175` 开始寻找可用端口临时启动 Vite；如设置 `E2E_PORT`，则使用指定端口。测试使用 mock API 覆盖导入、筛选、选择证券、K 线固定信息条、成交量、图内拖拽平移、行情失败诊断、清空缓存和成交明细弹窗等关键路径，不依赖真实后端或外部行情网络。默认使用本机 Edge；如需改用 Chrome，可设置：

```powershell
$env:PLAYWRIGHT_BROWSER_CHANNEL = "chrome"
npm.cmd run test:e2e
```

## 数据维护

默认数据库路径：

```text
backend/data/trade_visualizer.dev.sqlite3
```

备份前先停止后端，然后复制数据库文件，例如：

```powershell
Copy-Item backend\data\trade_visualizer.dev.sqlite3 backend\data\trade_visualizer.dev.backup-20260515-143000.sqlite3
```

恢复前同样先停止后端，再用备份文件替换当前数据库文件。不要在后端运行时直接覆盖数据库。

新建空数据库时可运行 Alembic 迁移：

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

单只证券行情缓存可以在前端清空，也可以调用：

```powershell
curl.exe -X DELETE http://127.0.0.1:8000/api/securities/002807/quotes/cache
```

该操作只删除指定证券的 K 线缓存，不删除交割单、交易记录或证券信息。

## 当前实现说明

K 线图当前使用原生 SVG 实现。SVG 版本已支持日 K、成交量柱、红色 `B` / 绿色 `S` 聚合标记、点击明细、hover 固定信息条、crosshair、默认最近 120、最近 60 / 最近 120 图内拖拽平移、回到最新、全部概览线和失败兜底；后续如果需要 ECharts dataZoom、复杂坐标联动或更强的大数据量交互，可再评估替换为 ECharts 封装。

行情失败时，后端会返回友好的错误分类，并可通过诊断接口检查东方财富 / 新浪相关域名的 DNS 解析和基础连通性。诊断只访问行情域名，不上传交割单或交易明细。

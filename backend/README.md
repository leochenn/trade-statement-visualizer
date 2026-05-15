# Backend

本目录是交易交割单可视化系统的本地后端。

## 开发命令

```powershell
cd backend
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

运行测试：

```powershell
cd backend
uv run pytest
```

行情网络诊断：

```powershell
curl.exe http://127.0.0.1:8000/api/diagnostics/quotes
```

默认开发数据库路径：

```text
backend/data/trade_visualizer.dev.sqlite3
```

`backend/data/` 已在仓库根目录 `.gitignore` 中排除，避免提交本地交易数据和行情缓存。

# MVP 验收清单

日期：2026-05-14

## 自动验证

后端测试：

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv run pytest
```

前端检查：

```powershell
cd frontend
$env:npm_config_cache = "$((Resolve-Path ..).Path)\.npm-cache"
npm.cmd run lint
npm.cmd run build
```

当前已通过：

- 后端 `34 passed`
- 前端 `eslint .`
- 前端 `tsc -b && vite build .`

## 手工验收

1. 启动后端 `uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`。
2. 启动前端 `npm.cmd run dev -- --host 127.0.0.1 --port 5173`。
3. 打开 `http://127.0.0.1:5173`。
4. 上传本地样例 `20260514交割单查询.xls`。
5. 导入摘要应显示原始 `1184` 条、买卖 `947` 条、证券 `70` 个。
6. 重复上传同一文件时，应显示新增 `0` 条、跳过 `1184` 条。
7. 左侧证券列表应能搜索 `002807` 或 `江阴银行`。
8. 点击 `002807 江阴银行` 后，右侧应显示行情状态、K 线区域或行情失败提示，以及按日期聚合的买卖记录。
9. 如果 AkShare 网络可用，K 线区域应显示不复权日 K 和买入 / 卖出标记。
10. 如果 AkShare 网络失败，界面应显示失败原因和重试按钮，同时保留交易聚合列表。
11. 点击某个买入 / 卖出聚合项或 K 线标记，应打开逐笔明细弹窗。

## 已知限制

1. 免费行情源不稳定时，K 线可能获取失败；这是预期场景，MVP 通过失败状态和重试入口处理。
2. 当前图表使用原生 SVG，不包含 ECharts 的 dataZoom 和复杂 tooltip。
3. 暂未提供 Docker、桌面壳、登录、多券商模板、盈亏计算和复权切换。

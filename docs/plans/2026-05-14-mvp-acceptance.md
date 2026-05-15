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
npm.cmd run test:e2e
```

当前已通过：

- 后端 `50 passed`
- 前端 `eslint .`
- 前端 `tsc -b && vite build .`
- 前端 Playwright E2E `4 passed`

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
10. 如果 AkShare 网络失败，界面应显示友好失败原因、重试按钮和运行诊断入口，同时保留交易聚合列表。
11. 行情成功时，右侧应显示实际来源，例如东方财富或新浪 fallback。
12. 运行行情诊断时，应显示东方财富 / 新浪相关域名的 DNS 和基础连通性摘要。
13. 单只证券详情区应能清空该证券行情缓存，且不会删除交易记录。
14. 点击某个买入 / 卖出聚合项或 K 线标记，应打开逐笔明细弹窗。
15. 前端 E2E 应覆盖导入后刷新证券列表、筛选证券、打开 K 线区域、行情失败诊断、清空缓存后重新获取、逐笔明细弹窗。

## 已知限制

1. 免费行情源不稳定时，K 线可能获取失败；这是预期场景，MVP 通过失败状态、重试入口和行情诊断处理。
2. 当前图表使用原生 SVG，不包含 ECharts 的 dataZoom 和复杂 tooltip。
3. 暂未提供 Docker、桌面壳、登录、多券商模板、盈亏计算和复权切换。
4. 数据库备份和恢复当前通过文档化命令处理，暂未提供前端管理 UI。

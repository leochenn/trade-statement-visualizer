# 会话交接说明

日期：2026-05-15

## 1. 当前阶段

MVP 核心闭环已经完成并提交。项目现在不应继续沿用 `2026-05-14-mvp-implementation-plan.md` 作为开发任务清单，而应按独立迭代推进。

当前已实现能力：

1. 导入固定格式券商交割单，解析 GB18030 TSV 伪 `.xls` 文件。
2. 持久化导入批次、原始记录、买卖事件、证券列表、未识别记录和行情缓存。
3. 前端支持文件上传、证券搜索筛选、K 线查看、买卖聚合标记和逐笔明细弹窗。
4. 行情服务优先使用 AkShare 东方财富接口，并对股票和 ETF 提供新浪 fallback。
5. 前端使用原生 SVG K 线图，暂未接入 ECharts。
6. 根目录已提供一键启动脚本：`start-backend.bat` 和 `start-frontend.bat`。

## 2. 最近关键提交

最新开发进度已提交到 Git。交接前的关键提交如下：

1. `a82dc71 docs: add post MVP planning docs`
2. `454d282 chore: add local startup scripts`
3. `ac92359 feat: add sina quote fallback`
4. `91767e9 docs: add MVP runbook`
5. `59758db feat: render kline chart markers`

本交接文档应以独立提交 `docs: add session handoff` 进入仓库。

## 3. 工作区状态

交接时预期工作区只剩以下非开发变更：

1. `CLAUDE.md` 为未跟踪文件，之前未决定是否纳入项目，不要默认提交。
2. `20260514交割单查询.xls`、`需求.txt`、`backend/data/`、缓存目录、构建产物和依赖目录均应保持 ignored，不要提交。
3. `git status` 可能提示 `unable to access 'C:\Users\Administrator/.config/git/ignore': Permission denied`，该警告不影响本仓库提交。

## 4. 推荐下一步

下一轮建议优先做“行情可靠性和诊断”迭代。原因是近期真实使用已经暴露 DNS/代理拦截、东方财富接口不可达、fallback 不可观测、错误信息不友好等问题；先把稳定性和可诊断性补齐，比继续扩展图表交互更实际。

建议新建独立实施计划：

```text
docs/plans/2026-05-15-quote-reliability-implementation-plan.md
```

该计划建议覆盖：

1. DNS 是否解析到 `127.*`、`::1`、`fd00::/8` 或其他私有地址的诊断。
2. 东方财富和新浪接口连通性检查。
3. chart API 返回友好的错误分类，不直接暴露长 Python/requests 异常。
4. 记录并返回实际行情来源，例如 `akshare:eastmoney` 或 `akshare:sina`。
5. 主行情接口返回空 DataFrame 时也触发 fallback。
6. fallback 异常捕获范围收窄，并补充日志。
7. README 和验收清单同步最新 fallback 与测试状态。

## 5. 需要优先参考的文档

新会话开始后建议按顺序阅读：

1. `README.md`
2. `docs/plans/2026-05-15-session-handoff.md`
3. `docs/plans/2026-05-15-post-mvp-roadmap.md`
4. `docs/plans/2026-05-15-technical-debt.md`
5. `docs/plans/2026-05-14-mvp-technical-design.md`

如 PowerShell 读取中文文档出现乱码，可先设置输出编码：

```powershell
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
```

## 6. 常用命令

后端测试：

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv run pytest
```

前端验证：

```powershell
cd frontend
$env:npm_config_cache = "$((Resolve-Path ..).Path)\.npm-cache"
npm.cmd run lint
npm.cmd run build
```

本地启动：

```powershell
.\start-backend.bat
.\start-frontend.bat
```

## 7. 新会话工作原则

1. 先客观评估当前文档和代码状态，不要为了迎合用户直接写代码。
2. 新功能或行为修改前，应先生成或更新 implementation plan，并等待用户确认启动开发。
3. 不要提交真实交割单、需求原文、数据库、缓存、依赖目录和构建产物。
4. 如果需要提交，只提交本轮任务直接相关文件。
5. 前端自动化浏览器点击验收此前未完成，后续如工具可用应补做。

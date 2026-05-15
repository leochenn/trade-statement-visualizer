# Frontend E2E 验收实施计划

日期：2026-05-15
状态：Implemented

## 1. 背景

MVP 核心闭环已经完成，后续两轮 Post-MVP 工作已处理行情可靠性、诊断、数据库迁移和行情缓存维护。当前后端已有较完整的 pytest 覆盖，前端仍主要依赖 `npm run lint`、`npm run build` 和手工验收。

随着前端能力增加，回归风险开始集中在用户主路径：导入交割单、筛选证券、选择证券、查看 K 线和成交聚合、处理行情失败、运行诊断、清空缓存后重新获取。继续增加图表交互前，应先补一层轻量自动化验收。

## 2. 目标

本轮目标是建立前端关键路径自动化验收能力，覆盖最重要的用户流程，并让后续 UI 或 API 调整能更早暴露破坏性回归。

具体目标：

1. 引入最小可维护的 E2E 测试框架。
2. 覆盖导入、证券列表、筛选、选择证券、图表区域、诊断和缓存维护入口。
3. 测试默认使用可控 mock API，避免依赖真实行情网络。
4. 保留少量本地真实服务 smoke 测试的运行说明，但不把真实 AkShare 网络稳定性作为前端测试前提。
5. 更新 README 和验收清单，让后续运行方式明确。

## 3. 非目标

本轮不处理以下内容：

1. 不重做图表组件，也不替换为 ECharts。
2. 不新增收益率、持仓、成本或复盘报告功能。
3. 不扩大导入格式支持。
4. 不做完整视觉回归测试。
5. 不把真实行情接口连通性纳入 CI 式必过条件。
6. 不处理 `CLAUDE.md` 是否纳入版本管理的问题。

## 4. 方案评估

### 方案 A：Playwright E2E（推荐）

使用 Playwright 驱动真实浏览器访问 Vite 前端，通过路由拦截 mock 后端 API。优点是覆盖接近真实用户行为，能验证组件协作、异步状态、按钮状态和错误提示；缺点是需要新增 dev dependency，并维护少量测试 fixture。

这是推荐方案。当前风险主要在“前端集成行为”，不是单个函数逻辑；Playwright 对这一层最合适。

### 方案 B：React Testing Library 单元/集成测试

用组件测试覆盖 `App`、`SecurityList`、`TradeGroups` 等组件。优点是运行快、依赖轻；缺点是对真实浏览器行为、文件上传、fetch 拦截、弹窗和复杂异步路径的覆盖不如 E2E 直接。

该方案适合后续补组件级边界测试，但不建议作为本轮主方案。

### 方案 C：手写 HTTP/DOM smoke 脚本

通过脚本启动服务并请求页面、API，再做少量文本检查。优点是改动小；缺点是无法可靠覆盖点击、上传、筛选、弹窗和按钮状态。

该方案不足以解决当前前端回归风险，不建议作为主方案。

## 5. 推荐范围

采用 Playwright，新增一组轻量 E2E 测试，优先覆盖以下路径：

1. 初始页面可以正常渲染，导入区域、筛选区和空状态可见。
2. 导入交割单成功后，显示导入摘要并刷新证券列表。
3. 证券列表支持关键词和类型筛选。
4. 点击证券后加载 chart 数据，并展示 K 线区域、交易聚合和行情来源/状态。
5. 行情失败时展示友好错误、重试入口和诊断入口。
6. 点击运行诊断后展示 DNS 和行情源连通性结果摘要。
7. 清空缓存入口有确认流程，成功后提示用户可重新获取，且不会误删交易记录。
8. 点击成交聚合可以打开明细弹窗并关闭。

## 6. 测试数据和 mock 策略

测试不使用真实交易文件，也不提交用户真实交割单。建议新增脱敏 fixture：

1. mock securities：至少包含股票、ETF、可转债各一只。
2. mock chart：包含少量 daily quotes、买入/卖出标记、quote sources、quote status。
3. mock trade groups：包含同日同向聚合和逐笔成交明细。
4. mock diagnostics：包含 DNS 正常、行情源成功、行情源失败三类结果。
5. mock error：覆盖 chart 拉取失败、诊断失败、缓存清理失败。

文件上传路径可以使用一个极小的 synthetic fixture，前端只验证上传交互和响应处理，后端解析正确性继续由 pytest 覆盖。

## 7. 文件和脚本变更

预计新增或修改：

1. `frontend/package.json`：新增 `test:e2e` 脚本。
2. `frontend/playwright.config.ts`：配置 baseURL、trace/screenshot 和浏览器 channel 策略。
3. `frontend/e2e/*.spec.ts`：关键路径测试。
4. `frontend/e2e/fixtures/*`：mock payload 和 synthetic upload 文件。
5. `frontend/scripts/run-e2e.mjs`：在 Windows 下稳定启动和清理 Vite 测试服务。
6. `README.md`：补充前端 E2E 运行方式。
7. `docs/plans/2026-05-14-mvp-acceptance.md`：同步验收方式。
8. `docs/plans/2026-05-15-technical-debt.md`：将 TD-007 更新为 done。

## 8. 实施步骤

1. 安装并配置 Playwright。
2. 添加 `test:e2e` 脚本和基础配置。
3. 编写 API mock helper，统一处理 `/api/*` 请求。
4. 编写首批关键路径测试。
5. 调整前端可测试性，只允许添加必要的稳定 selector 或 aria label，不改变产品行为。
6. 运行 `npm run lint`、`npm run build`、`npm run test:e2e`。
7. 更新 README、验收清单和技术债状态。

## 9. 验收标准

本轮完成后应满足：

1. `npm run lint` 通过。
2. `npm run build` 通过。
3. `npm run test:e2e` 在本地稳定通过。
4. 测试不依赖真实行情接口和外部网络。
5. 测试失败时能定位到具体用户路径。
6. 不改变现有用户可见功能和数据模型。
7. `CLAUDE.md` 仍不被本轮处理，除非后续明确决定。

## 10. 风险和确认点

主要风险：

1. 新增 Playwright 需要安装浏览器运行时，首次安装可能需要网络。
2. 前端当前缺少稳定测试 selector，可能需要少量 `aria-label` 或 `data-testid`。
3. 如果测试过度 mock，会漏掉真实后端契约变化；因此 mock payload 应与当前 TypeScript 类型和后端响应保持一致。

需要确认：

1. 是否允许新增 Playwright 作为前端 dev dependency。
2. 是否接受测试中增加少量稳定 selector，但不改变界面行为。

## 11. 建议决策

建议启动本轮迭代，采用 Playwright E2E 作为主方案。范围只覆盖关键路径自动化验收，不混入图表交互增强或新业务功能。

## 12. 实施结果

已完成：

1. 新增 Playwright E2E 依赖和 `npm run test:e2e`。
2. 新增稳定的 E2E 启动器，测试时临时启动 Vite 到 `127.0.0.1:5175`，结束后清理服务进程。
3. 新增 mock API fixture 和 synthetic upload fixture，不依赖真实后端、真实交割单或真实行情网络。
4. 覆盖导入后刷新证券列表、筛选证券、打开 chart 区域、成交明细弹窗、行情失败诊断、清空缓存后重新获取。
5. 补充少量 `data-testid` 和 `aria-label`，不改变用户可见行为。

验证结果：

1. `npm.cmd run lint` passed。
2. `npm.cmd run build` passed。
3. `npm.cmd run test:e2e` passed，`4 passed`。

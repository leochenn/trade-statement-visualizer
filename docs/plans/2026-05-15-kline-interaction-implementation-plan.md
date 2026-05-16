# K 线图表交互增强实施计划

日期：2026-05-15
状态：Implemented

## 1. 背景

当前应用已经完成 MVP 核心闭环，并完成三轮 Post-MVP 加固：行情可靠性和诊断、数据维护和迁移、前端 E2E 验收。下一轮可以从稳定性转向复盘体验。

当前 K 线图由 `frontend/src/components/KLineChart.tsx` 使用原生 SVG 绘制，已支持不复权日 K、买卖聚合标记、键盘触发和点击打开逐笔成交明细。但它仍缺少三个日常复盘需要的能力：hover 查看单根 K 线详情、长周期数据区间查看、买卖标记信息的快速预览。

## 2. 目标

本轮目标是提升现有 SVG K 线图的可读性和操作效率，不改变后端 API、数据库结构或行情获取逻辑。

具体目标：

1. 增加 K 线 hover tooltip，展示日期、开高低收、成交量和成交额。
2. 增加买卖标记 hover tooltip，展示日期、方向、笔数、数量、成交额、发生额和费用。
3. 增加轻量区间查看能力，让长周期 K 线可以只看最近 N 根或拖动窗口。
4. 优化买卖标记点击区域，降低小标记难点中的问题。
5. 保留现有点击逐笔明细行为。
6. 补充 E2E 覆盖，防止图表交互回归。

## 3. 非目标

本轮不处理以下内容：

1. 不替换为 ECharts 或其他图表库。
2. 不新增后端接口。
3. 不改变行情缓存、行情来源、错误诊断或 retry 行为。
4. 不新增复权切换。
5. 不计算持仓、成本、收益率或盈亏。
6. 不做完整视觉回归测试。
7. 不处理 `CLAUDE.md` 是否纳入版本管理的问题。

## 4. 方案评估

### 方案 A：增强现有 SVG（推荐）

在当前 `KLineChart` 内部增加 tooltip、区间窗口状态和更大的 marker 命中区域。优点是改动面小、无需新依赖、能复用现有 E2E 和 SVG 绘图逻辑；缺点是交互能力不如成熟图表库完整。

这是推荐方案。当前需求是“提升可读性”，不是“大规模图表平台化”。先把现有 SVG 增强到可用水平，比直接替换图表库更稳。

### 方案 B：替换为 ECharts

优点是 tooltip、dataZoom、坐标轴和大量数据交互更成熟；缺点是要引入依赖、重写图表封装、重新处理买卖标记点击、样式一致性和 E2E 选择器。

该方案适合后续当 SVG 增强不足时再评估，不建议本轮直接做。

### 方案 C：只做 tooltip，不做区间查看

优点是更小；缺点是无法解决长周期 K 线拥挤问题。当前路线图明确提到 tooltip、缩放、拖动和区间选择，因此只做 tooltip 不够完整。

不推荐作为本轮完整范围。

## 5. 推荐范围

采用方案 A，具体范围如下：

1. Tooltip：
   - pointer hover K 线时显示日期、开高低收、成交量、成交额。
   - pointer hover 买卖标记时显示交易聚合信息。
   - tooltip 使用固定尺寸和边界约束，避免超出图表容器。
   - 移动端不强求 hover，保留点击明细主路径。

2. 区间查看：
   - 增加模式：全部、最近 60、最近 120，默认进入最近 120。
   - 当当前模式不是全部且数据量超过窗口大小时，支持图内拖拽平移窗口。
   - 固定显示当前窗口位置，并在历史窗口中提供“回到最新”入口。
   - 全部模式作为概览视图，只显示收盘价概览线和小号买卖标记，避免长周期蜡烛挤满图表。
   - 标题区同步显示当前可见日期范围。

3. 标记交互：
   - 保留原三角形视觉标记。
   - 增加透明 hit target，使小标记更容易 hover 和点击。
   - 标记 tooltip 与点击明细共存，不改变现有 `onOpenDetail` 行为。

4. 可访问性和测试：
   - 为图表控件添加稳定 `aria-label` 或 `data-testid`。
   - 键盘触发 marker 仍可用。
   - E2E 覆盖区间切换、图内拖拽平移、K 线 tooltip、marker tooltip 和明细弹窗。

## 6. 组件设计

主要修改 `frontend/src/components/KLineChart.tsx`。

建议新增内部状态：

1. `rangeMode`：`all | recent60 | recent120`，默认 `recent120`。
2. `windowStart`：当前窗口起点 index。
3. `hoveredQuote`：当前 hover 的 K 线和屏幕坐标。
4. `hoveredMarker`：当前 hover 的交易标记和屏幕坐标。

建议新增派生数据：

1. `sortedQuotes`：沿用当前排序逻辑。
2. `visibleQuotes`：根据 range mode 和 windowStart 截取。
3. `visibleMarkers`：只绘制可见窗口内的 markers；全部模式下用小号 `B` / `S` 表示。
4. `markersByDate`：用于 K 线 tooltip 汇总当日买卖聚合。
5. `plotMetrics`：统一封装 min/max、step、candleWidth、x/y 映射。

CSS 主要新增：

1. `.kline-toolbar`
2. `.kline-range-control`
3. `.kline-tooltip`
4. `.marker-hit-target`

`TradeGroups.tsx` 默认不需要结构性修改，除非 E2E 需要更稳定的外层选择器。

## 7. 数据流

本轮不改后端响应。`KLineChart` 继续接收：

1. `quotes: DailyQuoteItem[]`
2. `markers: TradeGroupSummary[]`
3. `onOpenDetail(group)`

所有 tooltip 和区间逻辑在前端内存中完成。成交量、成交额、OHLC、买卖聚合都来自已有 payload。若部分字段为空，例如 `volume` 或 `amount` 为 `null`，tooltip 显示 `-`，不抛错。

## 8. 边界和错误处理

需要覆盖以下边界：

1. `quotes.length === 0`：沿用当前返回 `null`。
2. `quotes.length <= 60`：默认不显示窗口平移控件，模式切换不应造成空窗口。
3. `recent120` 但数据少于 120：显示全部可用数据。
4. marker 日期不在当前可见窗口：不绘制该 marker。
5. 同一天既买又卖：tooltip 汇总两组 marker。
6. 非法数值或空数值：`toNumber` 继续兜底，tooltip 文案显示 `-`。
7. pointer 离开图表：清空 tooltip。

## 9. 测试计划

前端验证：

1. `npm.cmd run lint`
2. `npm.cmd run build`
3. `npm.cmd run test:e2e`

E2E 新增或扩展：

1. 打开证券后 K 线图仍可见。
2. hover K 线显示 tooltip，包含日期和 OHLC。
3. hover 买卖标记显示交易聚合 tooltip。
4. 点击买卖标记仍打开逐笔明细弹窗。
5. 初始打开证券时默认展示最近 120 根 K 线。
6. 切换最近 60 / 最近 120 / 全部后标题日期范围变化。
7. 全部模式显示概览线，不再绘制密集蜡烛。
8. 图内拖拽平移后可见日期范围变化，并可回到最新窗口。

后端验证：

1. 本轮理论上不改后端。
2. 如没有后端文件改动，可不强制跑全量 pytest；最终收口仍建议跑一次 `uv run pytest` 保持基线。

## 10. 验收标准

本轮完成后应满足：

1. 长周期数据默认进入最近 120 根的可读窗口，不再挤在一张全量图里看。
2. 用户 hover K 线能看到具体 OHLC 和成交信息。
3. 用户 hover 买卖标记能看到聚合交易摘要。
4. 点击标记打开逐笔明细的行为不回归。
5. 行情失败、空 K 线、清空缓存和诊断入口不受影响。
6. `npm.cmd run lint` 通过。
7. `npm.cmd run build` 通过。
8. `npm.cmd run test:e2e` 通过。

## 11. 风险

1. SVG pointer 坐标换算可能受响应式缩放影响，需要用 `getBoundingClientRect` 将 client 坐标映射回 viewBox 坐标。
2. Tooltip 容器如果放在 SVG 内部，文本布局会变复杂；建议使用 HTML overlay，基于图表容器定位。
3. 拖拽平移和 range mode 的组合容易产生越界 index，需要集中 clamp。
4. 标记 hover 和点击要共存，避免透明 hit target 抢掉键盘可访问性。

## 12. 建议决策

建议启动本轮迭代，按“增强现有 SVG”推进。范围只覆盖 tooltip、区间查看、标记命中区域和 E2E 回归，不引入 ECharts，不改后端和数据模型。

## 13. 实施结果

已完成：

1. K 线 hover tooltip，展示日期、开高低收、成交量、成交额和当日交易聚合。
2. 买卖标记 hover tooltip，展示方向、笔数、数量、成交额、发生额和费用。
3. 区间查看控件：全部、最近 120、最近 60。
4. 默认进入最近 120 根 K 线，最近 60 / 最近 120 模式支持图内拖拽平移可见窗口。
5. 全部模式改为收盘价概览线和小号 `B` / `S` 标记，避免密集蜡烛造成视觉噪音。
6. 透明 candle / marker hit target，提升 hover 和点击命中率，同时避免透明命中层被 CSS 着色。
7. E2E mock 数据扩展到 150 根 K 线，并覆盖 tooltip、区间切换、全部概览、窗口移动和既有明细弹窗路径。

2026-05-16 体验修正：

1. 图内 hover tooltip 已改为图表上方固定信息条，避免遮挡相邻 K 线。
2. hover K 线或买卖标记时，图内显示 crosshair 和当前 K 线高亮。
3. K 线下方已增加成交量柱，与当前可见窗口同步。
4. 最近 60 / 最近 120 模式已移除顶部滑条，改为图内拖拽平移、窗口位置文本和“回到最新”入口。
5. 拖拽时已禁用 K 线卡片和 SVG 文本选择，避免价格档位出现选中背景。
6. 买卖标记已从三角形改为红色 `B` 和绿色 `S`，保留透明点击命中区。
7. E2E 已改为覆盖固定信息条、成交量区域、crosshair、图内拖拽平移、B/S 标记和无遮挡型 tooltip。

验证结果：

1. `npm.cmd run lint` passed。
2. `npm.cmd run build` passed。
3. `npm.cmd run test:e2e` passed，`4 passed`。

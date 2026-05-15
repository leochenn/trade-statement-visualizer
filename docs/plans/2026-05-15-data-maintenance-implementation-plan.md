# 数据维护和迁移能力实施计划

日期：2026-05-15

状态：implemented

## 1. 客观评估

下一轮做“数据维护和迁移能力”是合理的。行情可靠性和诊断已经完成，继续扩展图表交互前，应先降低本地 SQLite 长期使用风险。

当前代码状态：

1. 后端已依赖 `alembic>=1.17.2`，但仓库中没有 Alembic 配置和迁移版本。
2. 应用启动通过 `Base.metadata.create_all()` 创建表，只适合首次建库，不适合后续字段变更和约束变更。
3. 默认数据库位于 `backend/data/trade_visualizer.dev.sqlite3`，该目录已被 `.gitignore` 排除。
4. 行情缓存保存在 `daily_quotes`，证券行情状态保存在 `securities.quote_status`、`quote_error`、`quote_fetched_until`。
5. 当前只有“重试行情”能力，没有清空单只证券缓存或重建缓存入口。

这轮应重点处理 TD-005 和 TD-012，并补充数据库备份 / 恢复说明。不要把盈亏计算、复权切换、ECharts 或多券商模板混进来。

## 2. 方案选择

### 推荐方案：Alembic 基线迁移 + 轻量维护 API

引入标准 Alembic 配置，生成一个与当前 SQLAlchemy models 对齐的 baseline migration。启动时仍允许 `create_all()` 保持首次使用简单，但开发和后续结构变更必须通过 Alembic 迁移管理。同步增加单只证券清空行情缓存 API 和文档化备份恢复流程。

优点：符合技术设计原始方向，依赖已经存在，后续表结构变化有标准路径。

代价：需要处理既有本地数据库没有 `alembic_version` 的情况，文档必须明确如何给已有库打 baseline 标记。

### 可选方案 A：自建 schema_version 表

不接 Alembic，只新增一张 `schema_versions` 或 `app_metadata` 表，由应用代码维护版本号和手写升级 SQL。

优点：机制轻，适合非常小的 SQLite 应用。

缺点：后续每次迁移都要自己写框架能力；当前已经有 Alembic 依赖，重复造轮子不划算。

### 不推荐方案 B：只写备份说明，不做迁移机制

只告诉用户复制 SQLite 文件，短期有用，但不能解决后续表结构升级风险。这个方案不足以关闭 TD-005。

## 3. 本轮目标

1. 仓库中存在可运行的 Alembic 配置和 baseline migration。
2. 新数据库可以通过 Alembic 创建当前全部表结构。
3. 既有 `create_all()` 启动路径不被破坏，用户首次启动仍简单。
4. README 明确说明数据库位置、备份、恢复和迁移命令。
5. 增加单只证券清空行情缓存能力，用户不需要手动改库或删库。
6. 前端提供谨慎的清空缓存入口，并能触发重新获取行情。

## 4. 非目标

1. 不做完整数据库管理后台。
2. 不做自动备份调度。
3. 不做全库恢复 UI。
4. 不改变导入数据、交易记录和证券聚合模型。
5. 不引入收益、持仓、复权切换或报告导出。
6. 不处理 TD-004 ETF 新浪 fallback 全量拉取成本。
7. 不处理 `CLAUDE.md` 是否纳入仓库。

## 5. 后端实施范围

### 5.1 Alembic 配置

新增建议路径：

```text
backend/alembic.ini
backend/alembic/env.py
backend/alembic/script.py.mako
backend/alembic/versions/<revision>_baseline_schema.py
```

要求：

1. `env.py` 从 `app.core.config.get_settings()` 读取 `sqlalchemy_database_url`。
2. `target_metadata` 指向 `app.db.base.Base.metadata`，并确保 import `app.db.models`。
3. baseline migration 创建当前全部表、索引和唯一约束。
4. 测试数据库仍可继续使用 `Base.metadata.create_all()`，避免把所有单元测试改成慢迁移。
5. README 给出新库迁移命令：

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv run alembic upgrade head
```

### 5.2 既有本地数据库策略

既有本地库已经有当前表结构，但没有 `alembic_version`。本轮不应自动对用户数据库执行 `alembic stamp`，避免隐藏风险。

文档中提供明确流程：

1. 停止后端。
2. 复制 `backend/data/trade_visualizer.dev.sqlite3` 为备份文件。
3. 运行一次 schema 检查或启动应用确认表存在。
4. 对确认是当前结构的既有库执行：

```powershell
cd backend
uv run alembic stamp head
```

后续结构变更再执行 `uv run alembic upgrade head`。

### 5.3 缓存清理 API

新增 API：

```text
DELETE /api/securities/{code}/quotes/cache
```

行为：

1. 如果证券不存在，返回 `404`。
2. 删除该证券在 `daily_quotes` 中的全部行情缓存。
3. 将 `securities.quote_status` 置为 `not_loaded`。
4. 清空 `quote_error` 和 `quote_fetched_until`。
5. 返回清理摘要：

```json
{
  "security": { "...": "..." },
  "deleted_quotes": 123,
  "quote_status": "not_loaded"
}
```

本轮不做全库清空缓存 API，避免误操作影响面过大。

### 5.4 服务层

建议在 `QuoteService` 中增加：

```python
clear_quote_cache(code: str) -> QuoteCacheClearResult | None
```

该方法应只处理行情缓存和证券行情状态，不删除交易记录、证券记录、导入批次或未识别记录。

## 6. 前端实施范围

1. 在单只证券详情的行情失败 / 部分缓存区域附近增加“清空缓存”入口。
2. 操作前使用浏览器确认对话或轻量确认状态，文案明确“只清空该证券行情缓存，不删除交易记录”。
3. 清空成功后更新当前证券状态，并清空图表数据。
4. 清空后用户可点击现有“重试行情”重新获取。

前端不做全局数据库备份恢复 UI。备份和恢复先通过 README / runbook 文档处理。

## 7. 测试计划

后端测试：

1. Alembic baseline 能对空 SQLite 数据库执行 `upgrade head`。
2. Alembic 创建后的表集合覆盖当前 models 关键表。
3. `DELETE /api/securities/{code}/quotes/cache` 能删除指定证券行情缓存。
4. 清空缓存后证券状态回到 `not_loaded`，错误和 fetched_until 被清空。
5. 清空不存在证券返回 `404`。
6. 清空 A 证券缓存不影响 B 证券缓存和交易记录。

前端验证：

1. `npm.cmd run lint`
2. `npm.cmd run build`
3. 手工验证清空缓存确认文案、成功状态和后续重试行情。

全量验证：

```powershell
cd backend
$env:UV_CACHE_DIR = "$((Resolve-Path .).Path)\.uv-cache"
uv run pytest
```

```powershell
cd frontend
$env:npm_config_cache = "$((Resolve-Path ..).Path)\.npm-cache"
npm.cmd run lint
npm.cmd run build
```

## 8. 文档更新

更新：

1. `README.md`
2. `backend/README.md`
3. `docs/plans/2026-05-14-mvp-acceptance.md`
4. `docs/plans/2026-05-15-technical-debt.md`

文档必须说明：

1. 数据库默认路径。
2. 备份文件建议命名方式。
3. 恢复前必须停止后端。
4. 新库用 `alembic upgrade head`。
5. 既有库确认结构一致后用 `alembic stamp head`。
6. 单只证券清空行情缓存不会删除交易记录。

## 9. 验收标准

1. 后端测试全部通过。
2. 前端 lint 和 build 通过。
3. 空 SQLite 数据库可以通过 Alembic 创建当前表结构。
4. 现有应用启动路径不被破坏。
5. 单只证券行情缓存可通过 API 清空。
6. 前端可以触发单只证券清空缓存并继续重试行情。
7. README 明确覆盖备份、恢复、迁移和既有库 baseline 标记。
8. TD-005、TD-012 状态更新为 `done` 或 `planned -> done`。

## 10. 建议实施切片

### Slice 1：Alembic baseline

添加 Alembic 配置和 baseline migration，补充空库迁移测试。保持 `create_all()` 不动。

### Slice 2：缓存清理服务和 API

实现 `QuoteService.clear_quote_cache`、响应 schema 和 API 测试。

### Slice 3：前端清空缓存入口

接入 API，增加确认和状态刷新。范围仅限单只证券详情区域。

### Slice 4：文档和技术债同步

更新 README、验收清单和技术债状态，补充命令与注意事项。

## 11. 风险和约束

1. baseline migration 必须与当前 models 对齐，否则后续迁移会从错误基线出发。
2. 对既有数据库执行 `stamp head` 前必须备份；本轮不自动执行。
3. 清空缓存 API 必须严格按证券代码限定范围，不能误删其他证券或交易记录。
4. 前端确认文案必须避免用户误以为会删除交易记录。
5. 如果实施时发现现有数据库结构已经和 models 不一致，应暂停并先讨论迁移策略。

## 12. 确认门槛

本计划确认后再启动开发。确认前不改后端、前端业务代码。

import type {
  ClosedPositionSummary,
  QuoteDiagnosticsResponse,
  SecurityChartResponse,
  SecurityItem,
  TradeGroupSummary,
} from '../types'
import { KLineChart } from './KLineChart'

type TradeGroupsProps = {
  security: SecurityItem | null
  chart: SecurityChartResponse | null
  groups: TradeGroupSummary[]
  loading: boolean
  error: string | null
  diagnostics: QuoteDiagnosticsResponse | null
  diagnosticsLoading: boolean
  diagnosticsError: string | null
  maintenanceMessage: string | null
  quoteCacheClearing: boolean
  onOpenDetail: (group: TradeGroupSummary) => void
  onRetryQuotes: () => void
  onRunDiagnostics: () => void
  onClearQuoteCache: () => void
}

export function TradeGroups({
  security,
  chart,
  groups,
  loading,
  error,
  diagnostics,
  diagnosticsLoading,
  diagnosticsError,
  maintenanceMessage,
  quoteCacheClearing,
  onOpenDetail,
  onRetryQuotes,
  onRunDiagnostics,
  onClearQuoteCache,
}: TradeGroupsProps) {
  if (!security) {
    return (
      <section className="empty-state" data-testid="empty-trade-state">
        <p className="eyebrow">等待选择</p>
        <h2>先导入交割单，再选择证券</h2>
        <p>这里会显示按日期和方向聚合后的买卖记录。</p>
      </section>
    )
  }

  return (
    <section className="trade-panel" data-testid="trade-panel">
      <div className="trade-header">
        <div>
          <p className="eyebrow">{security.type}</p>
          <h2>
            {security.code} {security.name}
          </h2>
          <p>
            首次 {security.first_trade_date} / 最近 {security.last_trade_date}
          </p>
        </div>
        <div className="summary-grid">
          <span>买入 {security.buy_count}</span>
          <span>卖出 {security.sell_count}</span>
          <span>行情 {quoteStatusText(security.quote_status)}</span>
          {chart?.quote_sources.length ? (
            <span>来源 {quoteSourceText(chart.quote_sources)}</span>
          ) : null}
        </div>
      </div>

      {loading ? <div className="empty-state slim">正在加载行情和交易分组...</div> : null}
      {error ? <div className="error-banner">{error}</div> : null}
      {chart ? (
        <div className="quote-banner maintenance" data-testid="quote-maintenance-banner">
          <span>
            <strong>行情缓存</strong>
            <small>只清空当前证券 K 线缓存，不删除交易记录。</small>
          </span>
          <div className="quote-actions">
            <button
              type="button"
              data-testid="quote-refresh-button"
              onClick={onRetryQuotes}
              disabled={quoteCacheClearing}
            >
              重新获取
            </button>
            <button
              type="button"
              data-testid="quote-clear-cache-button"
              onClick={onClearQuoteCache}
              disabled={quoteCacheClearing}
            >
              {quoteCacheClearing ? '清理中...' : '清空缓存'}
            </button>
          </div>
        </div>
      ) : null}
      {maintenanceMessage ? (
        <div className="quote-banner maintenance success" data-testid="quote-maintenance-message">
          <span>{maintenanceMessage}</span>
        </div>
      ) : null}
      {chart?.quote_status === 'failed' ? (
        <div className="quote-banner failed" data-testid="quote-failure-banner">
          <span>
            <strong>{chart.quote_error ?? '行情获取失败'}</strong>
            {quoteErrorHint(chart.quote_error_code) ? (
              <small>{quoteErrorHint(chart.quote_error_code)}</small>
            ) : null}
          </span>
          <div className="quote-actions">
            <button type="button" data-testid="quote-retry-button" onClick={onRetryQuotes}>
              重试行情
            </button>
            <button
              type="button"
              data-testid="quote-diagnostics-button"
              onClick={onRunDiagnostics}
              disabled={diagnosticsLoading}
            >
              {diagnosticsLoading ? '诊断中...' : '运行诊断'}
            </button>
          </div>
        </div>
      ) : null}
      {chart?.quote_status === 'partial' ? (
        <div className="quote-banner partial" data-testid="quote-partial-banner">
          <span>
            <strong>{chart.quote_error ?? '行情只加载了部分缓存'}</strong>
            {quoteErrorHint(chart.quote_error_code) ? (
              <small>{quoteErrorHint(chart.quote_error_code)}</small>
            ) : null}
          </span>
          <div className="quote-actions">
            <button type="button" data-testid="quote-retry-button" onClick={onRetryQuotes}>
              重试补齐
            </button>
            <button
              type="button"
              data-testid="quote-diagnostics-button"
              onClick={onRunDiagnostics}
              disabled={diagnosticsLoading}
            >
              {diagnosticsLoading ? '诊断中...' : '运行诊断'}
            </button>
          </div>
        </div>
      ) : null}
      {diagnosticsError ? <div className="error-banner">{diagnosticsError}</div> : null}
      {diagnostics ? (
        <div className="diagnostics-panel" data-testid="quote-diagnostics-panel">
          <div>
            <p className="eyebrow">DNS</p>
            <div className="diagnostics-list">
              {diagnostics.dns.map((item) => (
                <div className={item.ok ? 'diagnostic-row ok' : 'diagnostic-row failed'} key={item.host}>
                  <strong>{item.host}</strong>
                  <span>{dnsClassificationText(item.classification)}</span>
                  <small>{item.addresses.length ? item.addresses.join(', ') : item.message}</small>
                </div>
              ))}
            </div>
          </div>
          <div>
            <p className="eyebrow">接口</p>
            <div className="diagnostics-list">
              {diagnostics.connectivity.map((item) => (
                <div className={item.ok ? 'diagnostic-row ok' : 'diagnostic-row failed'} key={item.url}>
                  <strong>{providerText(item.provider)}</strong>
                  <span>{item.ok ? '可达' : '不可达'}</span>
                  <small>{item.status ? `HTTP ${item.status}` : item.message}</small>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}

      {chart?.closed_position ? (
        <ClosedPositionCard summary={chart.closed_position} />
      ) : null}

      {chart && chart.quotes.length > 0 ? (
        <KLineChart quotes={chart.quotes} markers={chart.markers} />
      ) : null}
      {chart && chart.quotes.length === 0 && !loading ? (
        <div className="empty-state slim">
          <p className="eyebrow">暂无 K 线</p>
          <p>仍可在下方查看按日期聚合的交易记录。</p>
        </div>
      ) : null}

      <div className="group-list">
        {groups.map((group) => (
          <button
            className={`group-card ${group.side}`}
            type="button"
            key={`${group.date}-${group.side}`}
            data-testid={`trade-group-${group.date}-${group.side}`}
            onClick={() => onOpenDetail(group)}
          >
            <span>
              <strong>{group.date}</strong>
              <small>
                {group.side === 'buy' ? '买入' : '卖出'} {group.count} 笔
              </small>
            </span>
            <span>
              <em>{group.quantity}</em>
              <small>数量</small>
            </span>
            <span>
              <em>{group.amount}</em>
              <small>成交额</small>
            </span>
            <span>
              <em>{group.average_price ?? '-'}</em>
              <small>均价</small>
            </span>
            <span>
              <em>{group.cash_amount}</em>
              <small>发生额</small>
            </span>
          </button>
        ))}
      </div>
    </section>
  )
}

function ClosedPositionCard({ summary }: { summary: ClosedPositionSummary }) {
  const profitable = Number(summary.net_profit) >= 0
  return (
    <section
      className={`closed-position-card ${profitable ? 'profit' : 'loss'}`}
      data-testid="closed-position-summary"
    >
      <div className="closed-position-heading">
        <div>
          <p className="eyebrow">区间闭环盈亏</p>
          <h3>买卖数量已完全匹配</h3>
        </div>
        <small>
          买入 {summary.buy_quantity} / 卖出 {summary.sell_quantity}
        </small>
      </div>
      <div className="closed-position-metrics">
        <span>
          <strong>{formatSignedMoney(summary.net_profit)}</strong>
          <small>净盈亏</small>
        </span>
        <span>
          <strong>{summary.profit_rate === null ? '-' : `${summary.profit_rate}%`}</strong>
          <small>收益率</small>
        </span>
        <span>
          <strong>{formatSignedMoney(summary.gross_profit)}</strong>
          <small>毛盈亏</small>
        </span>
        <span>
          <strong>¥{summary.fees_total}</strong>
          <small>交割单实际费用</small>
        </span>
      </div>
      {summary.commission_rule ? (
        <div className="commission-note">
          <span>{summary.commission_rule}</span>
          {summary.estimated_commission ? (
            <strong>按逐笔成交估算佣金 ¥{summary.estimated_commission}</strong>
          ) : null}
          <small>净盈亏按交割单实际费用计算，估算佣金仅用于核对。</small>
        </div>
      ) : (
        <div className="commission-note">
          <small>该品种未配置估算费率，费用以交割单实际记录为准。</small>
        </div>
      )}
    </section>
  )
}

function formatSignedMoney(value: string) {
  const amount = Number(value)
  if (!Number.isFinite(amount)) {
    return value
  }
  return `${amount >= 0 ? '+' : '-'}¥${Math.abs(amount).toFixed(2)}`
}

function quoteStatusText(status: string) {
  const labels: Record<string, string> = {
    not_loaded: '未加载',
    cached: '已缓存',
    partial: '部分缓存',
    failed: '失败',
  }
  return labels[status] ?? status
}

function quoteSourceText(sources: string[]) {
  const labels: Record<string, string> = {
    akshare: 'AkShare 旧缓存',
    'akshare:eastmoney': '东方财富',
    'akshare:sina': '新浪 fallback',
    fake: '测试源',
  }
  return sources.map((source) => labels[source] ?? source).join(' / ')
}

function quoteErrorHint(code: string | null) {
  if (!code) {
    return null
  }
  const hints: Record<string, string> = {
    dns_private_address: 'DNS 可能被 hosts、代理或安全软件改写。',
    network_unreachable: '先检查本机网络、代理和 DNS 设置。',
    provider_timeout: '行情源响应超时，可以稍后重试。',
    provider_unavailable: '行情源暂不可用，可以稍后重试。',
    provider_empty: '可能是代码、日期范围或源数据暂缺。',
    provider_schema_changed: '可能是 AkShare 或上游接口字段变化。',
    unsupported_security_type: '当前证券分类不支持行情获取。',
    unknown_quote_error: '查看后端日志可以获得更完整的异常信息。',
  }
  return hints[code] ?? null
}

function dnsClassificationText(classification: string) {
  const labels: Record<string, string> = {
    public: '公网',
    private: '私有地址',
    loopback: '本机地址',
    link_local: '链路本地',
    failed: '解析失败',
  }
  return labels[classification] ?? classification
}

function providerText(provider: string) {
  const labels: Record<string, string> = {
    'akshare:eastmoney': '东方财富',
    'akshare:sina': '新浪',
  }
  return labels[provider] ?? provider
}

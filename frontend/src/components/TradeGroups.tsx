import type { SecurityChartResponse, SecurityItem, TradeGroupSummary } from '../types'
import { KLineChart } from './KLineChart'

type TradeGroupsProps = {
  security: SecurityItem | null
  chart: SecurityChartResponse | null
  groups: TradeGroupSummary[]
  loading: boolean
  error: string | null
  onOpenDetail: (group: TradeGroupSummary) => void
  onRetryQuotes: () => void
}

export function TradeGroups({
  security,
  chart,
  groups,
  loading,
  error,
  onOpenDetail,
  onRetryQuotes,
}: TradeGroupsProps) {
  if (!security) {
    return (
      <section className="empty-state">
        <p className="eyebrow">等待选择</p>
        <h2>先导入交割单，再选择证券</h2>
        <p>这里会显示按日期和方向聚合后的买卖记录。</p>
      </section>
    )
  }

  return (
    <section className="trade-panel">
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
        </div>
      </div>

      {loading ? <div className="empty-state slim">正在加载行情和交易分组...</div> : null}
      {error ? <div className="error-banner">{error}</div> : null}
      {chart?.quote_status === 'failed' ? (
        <div className="quote-banner failed">
          <span>{chart.quote_error ?? '行情获取失败'}</span>
          <button type="button" onClick={onRetryQuotes}>
            重试行情
          </button>
        </div>
      ) : null}
      {chart?.quote_status === 'partial' ? (
        <div className="quote-banner partial">
          <span>{chart.quote_error ?? '行情只加载了部分缓存'}</span>
          <button type="button" onClick={onRetryQuotes}>
            重试补齐
          </button>
        </div>
      ) : null}

      {chart && chart.quotes.length > 0 ? (
        <KLineChart quotes={chart.quotes} markers={chart.markers} onOpenDetail={onOpenDetail} />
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
              <em>{group.cash_amount}</em>
              <small>发生额</small>
            </span>
          </button>
        ))}
      </div>
    </section>
  )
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

import type { SecurityItem, TradeGroupSummary } from '../types'

type TradeGroupsProps = {
  security: SecurityItem | null
  groups: TradeGroupSummary[]
  loading: boolean
  error: string | null
  onOpenDetail: (group: TradeGroupSummary) => void
}

export function TradeGroups({
  security,
  groups,
  loading,
  error,
  onOpenDetail,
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
          <span>行情 {security.quote_status}</span>
        </div>
      </div>

      {loading ? <div className="empty-state slim">正在加载交易分组...</div> : null}
      {error ? <div className="error-banner">{error}</div> : null}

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

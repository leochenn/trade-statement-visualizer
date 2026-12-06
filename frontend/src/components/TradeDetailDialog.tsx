import type { TradeGroupDetail } from '../types'

type TradeDetailDialogProps = {
  detail: TradeGroupDetail | null
  onClose: () => void
}

export function TradeDetailDialog({ detail, onClose }: TradeDetailDialogProps) {
  if (!detail) {
    return null
  }

  return (
    <div className="dialog-backdrop" role="presentation" onClick={onClose}>
      <section
        className="trade-dialog"
        role="dialog"
        aria-modal="true"
        data-testid="trade-detail-dialog"
        onClick={(event) => event.stopPropagation()}
      >
        <button
          className="close-button"
          type="button"
          data-testid="trade-detail-close-button"
          onClick={onClose}
        >
          关闭
        </button>
        <p className="eyebrow">
          {detail.security.code} {detail.security.name}
        </p>
        <h2>
          {detail.summary.date} {detail.summary.side === 'buy' ? '买入' : '卖出'}明细
        </h2>
        <div className="summary-grid compact">
          <span>笔数 {detail.summary.count}</span>
          <span>数量 {detail.summary.quantity}</span>
          <span>成交 {detail.summary.amount}</span>
          <span>均价 {detail.summary.average_price ?? '-'}</span>
          <span>发生 {detail.summary.cash_amount}</span>
          <span>费用 {detail.summary.fees_total}</span>
        </div>

        <div className="detail-table">
          <div className="table-head">
            <span>时间</span>
            <span>价格</span>
            <span>数量</span>
            <span>成交额</span>
            <span>发生额</span>
            <span>费用</span>
          </div>
          {detail.trades.map((trade) => (
            <div className="table-row" key={`${trade.trade_time}-${trade.trade_id ?? trade.amount}`}>
              <span>{trade.trade_time}</span>
              <span>{trade.price}</span>
              <span>{trade.quantity}</span>
              <span>{trade.amount}</span>
              <span>{trade.cash_amount}</span>
              <span>{trade.commission}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}

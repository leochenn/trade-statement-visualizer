import type { SecurityFilters, SecurityItem, SecurityType } from '../types'

type SecurityListProps = {
  filters: SecurityFilters
  loading: boolean
  securities: SecurityItem[]
  selectedCode: string | null
  onFiltersChange: (filters: SecurityFilters) => void
  onSelect: (security: SecurityItem) => void
}

const typeLabels: Record<SecurityType, string> = {
  stock: '股票',
  etf: 'ETF',
  convertible_bond: '可转债',
}

export function SecurityList({
  filters,
  loading,
  securities,
  selectedCode,
  onFiltersChange,
  onSelect,
}: SecurityListProps) {
  return (
    <aside className="security-panel" data-testid="security-list">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">证券列表</p>
          <h2>{loading ? '加载中' : `${securities.length} 个证券`}</h2>
        </div>
      </div>

      <div className="filters">
        <label className="date-filter">
          <span>分析起始日期（可选）</span>
          <input
            type="date"
            value={filters.startDate}
            onChange={(event) =>
              onFiltersChange({ ...filters, startDate: event.target.value })
            }
            aria-label="分析起始日期"
            data-testid="analysis-start-date-input"
          />
          <small>设置后仅汇总该日及之后的交易</small>
        </label>
        <input
          value={filters.query}
          onChange={(event) => onFiltersChange({ ...filters, query: event.target.value })}
          aria-label="搜索证券"
          data-testid="security-query-input"
          placeholder="搜索代码或名称"
        />
        <select
          value={filters.type}
          aria-label="证券类型"
          data-testid="security-type-select"
          onChange={(event) =>
            onFiltersChange({ ...filters, type: event.target.value as SecurityFilters['type'] })
          }
        >
          <option value="">全部类型</option>
          <option value="stock">股票</option>
          <option value="etf">ETF</option>
          <option value="convertible_bond">可转债</option>
        </select>
        <select
          value={filters.sort}
          aria-label="证券排序"
          data-testid="security-sort-select"
          onChange={(event) =>
            onFiltersChange({ ...filters, sort: event.target.value as SecurityFilters['sort'] })
          }
        >
          <option value="last_trade_date">最近交易</option>
          <option value="trade_count">交易次数</option>
          <option value="code">证券代码</option>
          <option value="name">证券名称</option>
          <option value="type">证券类型</option>
        </select>
      </div>

      <div className="security-list">
        {securities.map((security) => (
          <button
            className={`security-row ${selectedCode === security.code ? 'active' : ''}`}
            key={security.code}
            type="button"
            data-testid={`security-row-${security.code}`}
            onClick={() => onSelect(security)}
          >
            <span>
              <strong>{security.code}</strong>
              <small>{security.name}</small>
            </span>
            <span className="security-meta">
              <em>{typeLabels[security.type]}</em>
              <small>
                买 {security.buy_count} / 卖 {security.sell_count}
              </small>
            </span>
          </button>
        ))}
      </div>
    </aside>
  )
}

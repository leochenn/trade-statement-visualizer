export type SecurityType = 'stock' | 'etf' | 'convertible_bond'
export type TradeSide = 'buy' | 'sell'

export type ImportResponse = {
  batch_id: number
  file_name: string
  total_rows: number
  inserted_rows: number
  skipped_rows: number
  trade_rows: number
  recognized_symbols: number
  unrecognized_rows: number
}

export type SecurityItem = {
  code: string
  name: string
  type: SecurityType
  first_trade_date: string
  last_trade_date: string
  buy_count: number
  sell_count: number
  quote_status: string
  quote_error: string | null
  quote_fetched_until: string | null
}

export type TradeGroupSummary = {
  date: string
  side: TradeSide
  count: number
  quantity: string
  amount: string
  average_price: string | null
  cash_amount: string
  fees_total: string
}

export type TradeDetail = {
  trade_time: string
  price: string
  quantity: string
  amount: string
  cash_amount: string
  commission: string
  stamp_tax: string
  transfer_fee: string
  other_fee: string
  trade_id: string | null
}

export type TradeGroupDetail = {
  security: SecurityItem
  summary: TradeGroupSummary
  trades: TradeDetail[]
}

export type DailyQuoteItem = {
  date: string
  open: string
  high: string
  low: string
  close: string
  volume: string | null
  amount: string | null
}

export type SecurityChartResponse = {
  security: SecurityItem
  quote_status: string
  quote_error: string | null
  quote_error_code: string | null
  quote_sources: string[]
  quotes: DailyQuoteItem[]
  markers: TradeGroupSummary[]
  closed_position: ClosedPositionSummary | null
}

export type ClosedPositionSummary = {
  buy_quantity: string
  sell_quantity: string
  buy_amount: string
  sell_amount: string
  gross_profit: string
  fees_total: string
  net_profit: string
  profit_rate: string | null
  estimated_commission: string | null
  commission_rule: string | null
}

export type QuoteCacheClearResponse = {
  security: SecurityItem
  deleted_quotes: number
  quote_status: string
}

export type DnsDiagnosticItem = {
  host: string
  addresses: string[]
  classification: string
  ok: boolean
  message: string
  error_code: string | null
}

export type ConnectivityDiagnosticItem = {
  provider: string
  url: string
  ok: boolean
  status: number | null
  message: string
  error_code: string | null
}

export type QuoteDiagnosticsResponse = {
  dns: DnsDiagnosticItem[]
  connectivity: ConnectivityDiagnosticItem[]
}

export type SecurityFilters = {
  query: string
  type: '' | SecurityType
  sort: 'last_trade_date' | 'trade_count' | 'code' | 'name' | 'type'
  order: 'asc' | 'desc'
  startDate: string
}

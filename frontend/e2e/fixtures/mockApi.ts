import type { Page, Route } from '@playwright/test'
import type {
  ClosedPositionSummary,
  ConnectivityDiagnosticItem,
  DailyQuoteItem,
  DnsDiagnosticItem,
  ImportResponse,
  QuoteCacheClearResponse,
  QuoteDiagnosticsResponse,
  SecurityChartResponse,
  SecurityItem,
  TradeDetail,
  TradeGroupDetail,
  TradeGroupSummary,
} from '../../src/types'

type QuoteMode = 'cached' | 'failed' | 'cleared'

type MockApiOptions = {
  initialSecurities?: boolean
  initialQuoteMode?: QuoteMode
}

const baseSecurities: SecurityItem[] = [
  {
    code: '600000',
    name: 'Alpha Bank',
    type: 'stock',
    first_trade_date: '20260101',
    last_trade_date: '20260530',
    buy_count: 2,
    sell_count: 1,
    quote_status: 'cached',
    quote_error: null,
    quote_fetched_until: '20260530',
  },
  {
    code: '510300',
    name: 'Index ETF',
    type: 'etf',
    first_trade_date: '20260511',
    last_trade_date: '20260513',
    buy_count: 1,
    sell_count: 0,
    quote_status: 'cached',
    quote_error: null,
    quote_fetched_until: '20260513',
  },
  {
    code: '113000',
    name: 'Alpha CB',
    type: 'convertible_bond',
    first_trade_date: '20260512',
    last_trade_date: '20260512',
    buy_count: 1,
    sell_count: 1,
    quote_status: 'cached',
    quote_error: null,
    quote_fetched_until: '20260512',
  },
]

const quotes: DailyQuoteItem[] = createQuotes(150)

const tradeGroups: TradeGroupSummary[] = [
  {
    date: '20260510',
    side: 'buy',
    count: 2,
    quantity: '200',
    amount: '2000.00',
    average_price: '10.00',
    cash_amount: '-2001.20',
    fees_total: '1.20',
  },
  {
    date: '20260514',
    side: 'sell',
    count: 1,
    quantity: '200',
    amount: '2240.00',
    average_price: '11.20',
    cash_amount: '2237.80',
    fees_total: '2.20',
  },
]

const trades: TradeDetail[] = [
  {
    trade_time: '09:35:00',
    price: '10.00',
    quantity: '100',
    amount: '1000.00',
    cash_amount: '-1000.60',
    commission: '0.60',
    stamp_tax: '0.00',
    transfer_fee: '0.00',
    other_fee: '0.00',
    trade_id: 'T-1',
  },
  {
    trade_time: '10:05:00',
    price: '10.00',
    quantity: '100',
    amount: '1000.00',
    cash_amount: '-1000.60',
    commission: '0.60',
    stamp_tax: '0.00',
    transfer_fee: '0.00',
    other_fee: '0.00',
    trade_id: 'T-2',
  },
]

export async function mockApi(page: Page, options: MockApiOptions = {}) {
  const state = {
    imported: options.initialSecurities ?? true,
    quoteMode: options.initialQuoteMode ?? 'cached',
  }

  await page.route('**/*', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    if (!url.pathname.startsWith('/api/')) {
      await route.continue()
      return
    }

    const method = request.method()
    const apiPath = url.pathname.replace(/^\/api/, '') || '/'

    if (method === 'POST' && apiPath === '/imports') {
      state.imported = true
      await fulfillJson(route, importResponse)
      return
    }

    if (method === 'GET' && apiPath === '/securities') {
      await fulfillJson(route, filterSecurities(url, state.imported, state.quoteMode))
      return
    }

    const chartMatch = apiPath.match(/^\/securities\/([^/]+)\/chart$/)
    if (method === 'GET' && chartMatch) {
      await fulfillJson(
        route,
        chartResponse(
          decodeURIComponent(chartMatch[1]),
          state.quoteMode,
          url.searchParams.get('start_date'),
        ),
      )
      return
    }

    const retryMatch = apiPath.match(/^\/securities\/([^/]+)\/quotes\/retry$/)
    if (method === 'POST' && retryMatch) {
      state.quoteMode = 'cached'
      await fulfillJson(
        route,
        chartResponse(
          decodeURIComponent(retryMatch[1]),
          state.quoteMode,
          url.searchParams.get('start_date'),
        ),
      )
      return
    }

    const clearMatch = apiPath.match(/^\/securities\/([^/]+)\/quotes\/cache$/)
    if (method === 'DELETE' && clearMatch) {
      state.quoteMode = 'cleared'
      await fulfillJson(route, clearCacheResponse(decodeURIComponent(clearMatch[1])))
      return
    }

    if (method === 'GET' && apiPath === '/diagnostics/quotes') {
      await fulfillJson(route, diagnosticsResponse)
      return
    }

    const detailMatch = apiPath.match(/^\/securities\/([^/]+)\/trade-groups\/([^/]+)\/([^/]+)$/)
    if (method === 'GET' && detailMatch) {
      await fulfillJson(
        route,
        tradeDetailResponse(
          decodeURIComponent(detailMatch[1]),
          decodeURIComponent(detailMatch[2]),
          decodeURIComponent(detailMatch[3]),
        ),
      )
      return
    }

    await fulfillJson(route, { detail: `Unhandled mock API route: ${method} ${apiPath}` }, 500)
  })
}

function filterSecurities(url: URL, imported: boolean, quoteMode: QuoteMode) {
  if (!imported) {
    return []
  }

  const query = url.searchParams.get('query')?.trim().toLowerCase()
  const type = url.searchParams.get('type')
  const startDate = url.searchParams.get('start_date')
  let rows = baseSecurities.map((security) => withQuoteMode(security, quoteMode))

  if (startDate) {
    rows = rows
      .filter((security) => security.last_trade_date >= startDate)
      .map((security) => filteredSecurity(security, startDate))
  }

  if (query) {
    rows = rows.filter(
      (security) =>
        security.code.toLowerCase().includes(query) || security.name.toLowerCase().includes(query),
    )
  }

  if (type) {
    rows = rows.filter((security) => security.type === type)
  }

  return rows
}

function chartResponse(
  code: string,
  quoteMode: QuoteMode,
  startDate: string | null = null,
): SecurityChartResponse {
  const baseSecurity = findSecurity(code)
  const security = withQuoteMode(
    startDate ? filteredSecurity(baseSecurity, startDate) : baseSecurity,
    quoteMode,
  )
  const filteredQuotes = startDate
    ? quotes.filter((quote) => quote.date >= startDate)
    : quotes
  const filteredGroups = startDate
    ? tradeGroups.filter((group) => group.date >= startDate)
    : tradeGroups
  if (quoteMode === 'failed') {
    return {
      security,
      quote_status: 'failed',
      quote_error: 'Quote provider unavailable',
      quote_error_code: 'provider_unavailable',
      quote_sources: [],
      quotes: [],
      markers: [],
      closed_position: closedPositionResponse(code, startDate),
    }
  }

  if (quoteMode === 'cleared') {
    return {
      security,
      quote_status: 'not_loaded',
      quote_error: null,
      quote_error_code: null,
      quote_sources: [],
      quotes: [],
      markers: filteredGroups,
      closed_position: closedPositionResponse(code, startDate),
    }
  }

  return {
    security,
    quote_status: 'cached',
    quote_error: null,
    quote_error_code: null,
    quote_sources: ['akshare:eastmoney'],
    quotes: filteredQuotes,
    markers: filteredGroups,
    closed_position: closedPositionResponse(code, startDate),
  }
}

function clearCacheResponse(code: string): QuoteCacheClearResponse {
  return {
    security: withQuoteMode(findSecurity(code), 'cleared'),
    deleted_quotes: quotes.length,
    quote_status: 'not_loaded',
  }
}

function tradeDetailResponse(code: string, date: string, side: string): TradeGroupDetail {
  const summary =
    tradeGroups.find((group) => group.date === date && group.side === side) ?? tradeGroups[0]
  return {
    security: findSecurity(code),
    summary,
    trades,
  }
}

function withQuoteMode(security: SecurityItem, quoteMode: QuoteMode): SecurityItem {
  if (quoteMode === 'failed') {
    return {
      ...security,
      quote_status: 'failed',
      quote_error: 'Quote provider unavailable',
      quote_fetched_until: null,
    }
  }

  if (quoteMode === 'cleared') {
    return {
      ...security,
      quote_status: 'not_loaded',
      quote_error: null,
      quote_fetched_until: null,
    }
  }

  return {
    ...security,
    quote_status: 'cached',
    quote_error: null,
    quote_fetched_until: security.last_trade_date,
  }
}

function findSecurity(code: string): SecurityItem {
  return baseSecurities.find((security) => security.code === code) ?? baseSecurities[0]
}

function closedPositionResponse(
  code: string,
  startDate: string | null,
): ClosedPositionSummary | null {
  if (code !== '600000' || (startDate && startDate > '20260510')) {
    return null
  }
  return {
    buy_quantity: '200',
    sell_quantity: '200',
    buy_amount: '2000.00',
    sell_amount: '2240.00',
    gross_profit: '240.00',
    fees_total: '3.40',
    net_profit: '236.60',
    profit_rate: '11.83',
    estimated_commission: '0.40',
    commission_rule: '股票：万1.154，单笔最低0.20',
  }
}

function filteredSecurity(security: SecurityItem, startDate: string): SecurityItem {
  if (security.code !== '600000') {
    return {
      ...security,
      first_trade_date:
        security.first_trade_date < startDate ? startDate : security.first_trade_date,
    }
  }

  const groups = tradeGroups.filter((group) => group.date >= startDate)
  const dates = groups.map((group) => group.date).sort()
  return {
    ...security,
    first_trade_date: dates[0] ?? security.first_trade_date,
    last_trade_date: dates.at(-1) ?? security.last_trade_date,
    buy_count: groups
      .filter((group) => group.side === 'buy')
      .reduce((total, group) => total + group.count, 0),
    sell_count: groups
      .filter((group) => group.side === 'sell')
      .reduce((total, group) => total + group.count, 0),
  }
}

async function fulfillJson(route: Route, body: unknown, status = 200) {
  await route.fulfill({
    status,
    contentType: 'application/json',
    body: JSON.stringify(body),
  })
}

const importResponse: ImportResponse = {
  batch_id: 1,
  file_name: 'sample-statement.tsv',
  total_rows: 4,
  inserted_rows: 4,
  skipped_rows: 0,
  trade_rows: 3,
  recognized_symbols: 3,
  unrecognized_rows: 0,
}

const dnsItems: DnsDiagnosticItem[] = [
  {
    host: 'push2his.eastmoney.com',
    addresses: ['180.163.41.153'],
    classification: 'public',
    ok: true,
    message: 'ok',
    error_code: null,
  },
  {
    host: 'finance.sina.com.cn',
    addresses: ['203.107.44.133'],
    classification: 'public',
    ok: true,
    message: 'ok',
    error_code: null,
  },
]

const connectivityItems: ConnectivityDiagnosticItem[] = [
  {
    provider: 'akshare:eastmoney',
    url: 'https://push2his.eastmoney.com/api/qt/stock/kline/get',
    ok: false,
    status: 503,
    message: 'temporary unavailable',
    error_code: 'provider_unavailable',
  },
  {
    provider: 'akshare:sina',
    url: 'https://finance.sina.com.cn/realstock/company/sh600000/nc.shtml',
    ok: true,
    status: 200,
    message: 'ok',
    error_code: null,
  },
]

const diagnosticsResponse: QuoteDiagnosticsResponse = {
  dns: dnsItems,
  connectivity: connectivityItems,
}

function createQuotes(count: number): DailyQuoteItem[] {
  const start = new Date(Date.UTC(2026, 0, 1))
  return Array.from({ length: count }, (_, index) => {
    const date = new Date(start)
    date.setUTCDate(start.getUTCDate() + index)
    const base = 10 + index * 0.035 + Math.sin(index / 6) * 0.42
    const open = base
    const close = base + Math.sin(index / 4) * 0.24
    const high = Math.max(open, close) + 0.28
    const low = Math.min(open, close) - 0.24
    const volume = 1000 + index * 13
    return {
      date: formatFixtureDate(date),
      open: open.toFixed(2),
      high: high.toFixed(2),
      low: low.toFixed(2),
      close: close.toFixed(2),
      volume: String(volume),
      amount: (volume * close).toFixed(2),
    }
  })
}

function formatFixtureDate(date: Date) {
  const year = date.getUTCFullYear()
  const month = String(date.getUTCMonth() + 1).padStart(2, '0')
  const day = String(date.getUTCDate()).padStart(2, '0')
  return `${year}${month}${day}`
}

import type {
  ImportResponse,
  QuoteCacheClearResponse,
  QuoteDiagnosticsResponse,
  SecurityFilters,
  SecurityChartResponse,
  SecurityItem,
  TradeGroupDetail,
  TradeGroupSummary,
} from '../types'

const API_BASE = import.meta.env.VITE_API_BASE ?? '/api'

export async function importStatement(file: File): Promise<ImportResponse> {
  const formData = new FormData()
  formData.append('file', file)

  return request<ImportResponse>('/imports', {
    method: 'POST',
    body: formData,
  })
}

export async function listSecurities(filters: SecurityFilters): Promise<SecurityItem[]> {
  const params = new URLSearchParams()
  if (filters.query.trim()) {
    params.set('query', filters.query.trim())
  }
  if (filters.type) {
    params.set('type', filters.type)
  }
  appendStartDate(params, filters.startDate)
  params.set('sort', filters.sort)
  params.set('order', filters.order)

  const query = params.toString()
  return request<SecurityItem[]>(`/securities${query ? `?${query}` : ''}`)
}

export async function listTradeGroups(
  code: string,
  startDate = '',
): Promise<TradeGroupSummary[]> {
  const params = new URLSearchParams()
  appendStartDate(params, startDate)
  return request<TradeGroupSummary[]>(
    `/securities/${code}/trade-groups${toQueryString(params)}`,
  )
}

export async function getSecurityChart(
  code: string,
  startDate = '',
): Promise<SecurityChartResponse> {
  const params = new URLSearchParams()
  appendStartDate(params, startDate)
  return request<SecurityChartResponse>(
    `/securities/${encodeURIComponent(code)}/chart${toQueryString(params)}`,
  )
}

export async function retrySecurityQuotes(
  code: string,
  startDate = '',
): Promise<SecurityChartResponse> {
  const params = new URLSearchParams()
  appendStartDate(params, startDate)
  return request<SecurityChartResponse>(
    `/securities/${encodeURIComponent(code)}/quotes/retry${toQueryString(params)}`,
    {
      method: 'POST',
    },
  )
}

export async function clearSecurityQuoteCache(code: string): Promise<QuoteCacheClearResponse> {
  return request<QuoteCacheClearResponse>(
    `/securities/${encodeURIComponent(code)}/quotes/cache`,
    {
      method: 'DELETE',
    },
  )
}

export async function getQuoteDiagnostics(): Promise<QuoteDiagnosticsResponse> {
  return request<QuoteDiagnosticsResponse>('/diagnostics/quotes')
}

export async function getTradeGroupDetail(
  code: string,
  date: string,
  side: string,
  startDate = '',
): Promise<TradeGroupDetail> {
  const params = new URLSearchParams()
  appendStartDate(params, startDate)
  return request<TradeGroupDetail>(
    `/securities/${encodeURIComponent(code)}/trade-groups/${date}/${side}${toQueryString(params)}`,
  )
}

function appendStartDate(params: URLSearchParams, startDate: string) {
  if (startDate) {
    params.set('start_date', startDate.replaceAll('-', ''))
  }
}

function toQueryString(params: URLSearchParams) {
  const query = params.toString()
  return query ? `?${query}` : ''
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init)
  if (!response.ok) {
    let message = `请求失败：${response.status}`
    try {
      const payload = (await response.json()) as { detail?: string }
      if (payload.detail) {
        message = payload.detail
      }
    } catch {
      // Keep the status-based message when the backend returns non-JSON errors.
    }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

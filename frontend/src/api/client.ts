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
  params.set('sort', filters.sort)
  params.set('order', filters.order)

  const query = params.toString()
  return request<SecurityItem[]>(`/securities${query ? `?${query}` : ''}`)
}

export async function listTradeGroups(code: string): Promise<TradeGroupSummary[]> {
  return request<TradeGroupSummary[]>(`/securities/${code}/trade-groups`)
}

export async function getSecurityChart(code: string): Promise<SecurityChartResponse> {
  return request<SecurityChartResponse>(`/securities/${encodeURIComponent(code)}/chart`)
}

export async function retrySecurityQuotes(code: string): Promise<SecurityChartResponse> {
  return request<SecurityChartResponse>(`/securities/${encodeURIComponent(code)}/quotes/retry`, {
    method: 'POST',
  })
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
): Promise<TradeGroupDetail> {
  return request<TradeGroupDetail>(
    `/securities/${encodeURIComponent(code)}/trade-groups/${date}/${side}`,
  )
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

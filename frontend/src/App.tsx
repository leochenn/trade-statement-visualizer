import { useEffect, useState } from 'react'
import {
  clearSecurityQuoteCache,
  getQuoteDiagnostics,
  getSecurityChart,
  getTradeGroupDetail,
  listSecurities,
  retrySecurityQuotes,
} from './api/client'
import { ImportPanel } from './components/ImportPanel'
import { SecurityList } from './components/SecurityList'
import { TradeDetailDialog } from './components/TradeDetailDialog'
import { TradeGroups } from './components/TradeGroups'
import type {
  ImportResponse,
  QuoteDiagnosticsResponse,
  SecurityFilters,
  SecurityChartResponse,
  SecurityItem,
  TradeGroupDetail,
  TradeGroupSummary,
} from './types'
import './App.css'

const initialFilters: SecurityFilters = {
  query: '',
  type: '',
  sort: 'last_trade_date',
  order: 'desc',
  startDate: '',
}

function App() {
  const [filters, setFilters] = useState<SecurityFilters>(initialFilters)
  const [securities, setSecurities] = useState<SecurityItem[]>([])
  const [selectedSecurity, setSelectedSecurity] = useState<SecurityItem | null>(null)
  const [groups, setGroups] = useState<TradeGroupSummary[]>([])
  const [chart, setChart] = useState<SecurityChartResponse | null>(null)
  const [quoteDiagnostics, setQuoteDiagnostics] = useState<QuoteDiagnosticsResponse | null>(null)
  const [detail, setDetail] = useState<TradeGroupDetail | null>(null)
  const [importResults, setImportResults] = useState<ImportResponse[]>([])
  const [reloadToken, setReloadToken] = useState(0)
  const [importing, setImporting] = useState(false)
  const [listLoading, setListLoading] = useState(false)
  const [groupsLoading, setGroupsLoading] = useState(false)
  const [quoteDiagnosticsLoading, setQuoteDiagnosticsLoading] = useState(false)
  const [quoteCacheClearing, setQuoteCacheClearing] = useState(false)
  const [importError, setImportError] = useState<string | null>(null)
  const [listError, setListError] = useState<string | null>(null)
  const [groupsError, setGroupsError] = useState<string | null>(null)
  const [quoteDiagnosticsError, setQuoteDiagnosticsError] = useState<string | null>(null)
  const [quoteMaintenanceMessage, setQuoteMaintenanceMessage] = useState<string | null>(null)
  const selectedCode = selectedSecurity?.code ?? null

  useEffect(() => {
    let active = true

    async function load() {
      setListLoading(true)
      setListError(null)
      try {
        const response = await listSecurities(filters)
        if (!active) {
          return
        }
        setSecurities(response)
        if (selectedCode) {
          const refreshedSelection = response.find((security) => security.code === selectedCode)
          if (refreshedSelection) {
            setSelectedSecurity(refreshedSelection)
          } else {
            setSelectedSecurity(null)
            setGroups([])
            setChart(null)
          }
        }
      } catch (caught) {
        if (active) {
          setListError(caught instanceof Error ? caught.message : '证券列表加载失败')
        }
      } finally {
        if (active) {
          setListLoading(false)
        }
      }
    }

    void load()
    return () => {
      active = false
    }
  }, [filters, reloadToken, selectedCode])

  useEffect(() => {
    if (!selectedCode) {
      return
    }

    const code = selectedCode
    let active = true
    async function loadChart() {
      setGroups([])
      setChart(null)
      setDetail(null)
      setQuoteDiagnostics(null)
      setQuoteDiagnosticsError(null)
      setQuoteMaintenanceMessage(null)
      setGroupsLoading(true)
      setGroupsError(null)
      try {
        const response = await getSecurityChart(code, filters.startDate)
        if (!active) {
          return
        }
        setSelectedSecurity(response.security)
        setGroups(response.markers)
        setChart(response)
      } catch (caught) {
        if (active) {
          setGroupsError(
            caught instanceof Error ? caught.message : '行情和交易分组加载失败',
          )
        }
      } finally {
        if (active) {
          setGroupsLoading(false)
        }
      }
    }

    void loadChart()
    return () => {
      active = false
    }
  }, [filters.startDate, selectedCode])

  function handleImported(results: ImportResponse[]) {
    setImportResults(results)
    setSelectedSecurity(null)
    setGroups([])
    setChart(null)
    setDetail(null)
    setReloadToken((value) => value + 1)
  }

  function handleSelectSecurity(security: SecurityItem) {
    setSelectedSecurity(security)
  }

  async function handleRetryQuotes() {
    if (!selectedSecurity) {
      return
    }

    setGroupsLoading(true)
    setQuoteDiagnostics(null)
    setQuoteDiagnosticsError(null)
    setQuoteMaintenanceMessage(null)
    setGroupsError(null)
    try {
      const response = await retrySecurityQuotes(selectedSecurity.code, filters.startDate)
      setSelectedSecurity(response.security)
      setGroups(response.markers)
      setChart(response)
      setReloadToken((value) => value + 1)
    } catch (caught) {
      setGroupsError(caught instanceof Error ? caught.message : '行情重试失败')
    } finally {
      setGroupsLoading(false)
    }
  }

  async function handleOpenDetail(group: TradeGroupSummary) {
    if (!selectedSecurity) {
      return
    }
    try {
      setDetail(
        await getTradeGroupDetail(
          selectedSecurity.code,
          group.date,
          group.side,
          filters.startDate,
        ),
      )
    } catch (caught) {
      setGroupsError(caught instanceof Error ? caught.message : '交易明细加载失败')
    }
  }

  async function handleRunQuoteDiagnostics() {
    setQuoteDiagnosticsLoading(true)
    setQuoteDiagnosticsError(null)
    try {
      setQuoteDiagnostics(await getQuoteDiagnostics())
    } catch (caught) {
      setQuoteDiagnosticsError(caught instanceof Error ? caught.message : '行情诊断失败')
    } finally {
      setQuoteDiagnosticsLoading(false)
    }
  }

  async function handleClearQuoteCache() {
    if (!selectedSecurity) {
      return
    }
    const confirmed = window.confirm(
      `清空 ${selectedSecurity.code} ${selectedSecurity.name} 的行情缓存？这不会删除交易记录。`,
    )
    if (!confirmed) {
      return
    }

    setQuoteCacheClearing(true)
    setGroupsError(null)
    setQuoteDiagnostics(null)
    setQuoteDiagnosticsError(null)
    setQuoteMaintenanceMessage(null)
    try {
      const response = await clearSecurityQuoteCache(selectedSecurity.code)
      setSelectedSecurity(response.security)
      setChart((current) =>
        current
          ? {
              ...current,
              security: response.security,
              quote_status: response.quote_status,
              quote_error: null,
              quote_error_code: null,
              quote_sources: [],
              quotes: [],
            }
          : current,
      )
      setQuoteMaintenanceMessage(
        `已清空 ${response.deleted_quotes} 条行情缓存，可重新获取行情。`,
      )
      setReloadToken((value) => value + 1)
    } catch (caught) {
      setGroupsError(caught instanceof Error ? caught.message : '行情缓存清理失败')
    } finally {
      setQuoteCacheClearing(false)
    }
  }

  return (
    <main className="app-shell">
      <ImportPanel
        importing={importing}
        results={importResults}
        error={importError}
        onImportingChange={setImporting}
        onImported={handleImported}
        onError={setImportError}
      />

      {listError ? <div className="error-banner">{listError}</div> : null}

      <section className="workspace">
        <SecurityList
          filters={filters}
          loading={listLoading}
          securities={securities}
          selectedCode={selectedSecurity?.code ?? null}
          onFiltersChange={setFilters}
          onSelect={handleSelectSecurity}
        />
        <TradeGroups
          security={selectedSecurity}
          chart={chart}
          groups={groups}
          loading={groupsLoading}
          error={groupsError}
          diagnostics={quoteDiagnostics}
          diagnosticsLoading={quoteDiagnosticsLoading}
          diagnosticsError={quoteDiagnosticsError}
          maintenanceMessage={quoteMaintenanceMessage}
          quoteCacheClearing={quoteCacheClearing}
          onOpenDetail={handleOpenDetail}
          onRetryQuotes={handleRetryQuotes}
          onRunDiagnostics={handleRunQuoteDiagnostics}
          onClearQuoteCache={handleClearQuoteCache}
        />
      </section>

      <TradeDetailDialog detail={detail} onClose={() => setDetail(null)} />
    </main>
  )
}

export default App

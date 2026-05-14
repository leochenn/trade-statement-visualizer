import { useEffect, useState } from 'react'
import { getTradeGroupDetail, listSecurities, listTradeGroups } from './api/client'
import { ImportPanel } from './components/ImportPanel'
import { SecurityList } from './components/SecurityList'
import { TradeDetailDialog } from './components/TradeDetailDialog'
import { TradeGroups } from './components/TradeGroups'
import type {
  ImportResponse,
  SecurityFilters,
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
}

function App() {
  const [filters, setFilters] = useState<SecurityFilters>(initialFilters)
  const [securities, setSecurities] = useState<SecurityItem[]>([])
  const [selectedSecurity, setSelectedSecurity] = useState<SecurityItem | null>(null)
  const [groups, setGroups] = useState<TradeGroupSummary[]>([])
  const [detail, setDetail] = useState<TradeGroupDetail | null>(null)
  const [importResult, setImportResult] = useState<ImportResponse | null>(null)
  const [reloadToken, setReloadToken] = useState(0)
  const [importing, setImporting] = useState(false)
  const [listLoading, setListLoading] = useState(false)
  const [groupsLoading, setGroupsLoading] = useState(false)
  const [importError, setImportError] = useState<string | null>(null)
  const [listError, setListError] = useState<string | null>(null)
  const [groupsError, setGroupsError] = useState<string | null>(null)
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
        if (selectedCode && !response.some((security) => security.code === selectedCode)) {
          setSelectedSecurity(null)
          setGroups([])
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

  function handleImported(result: ImportResponse) {
    setImportResult(result)
    setReloadToken((value) => value + 1)
  }

  async function handleSelectSecurity(security: SecurityItem) {
    setSelectedSecurity(security)
    setGroups([])
    setGroupsLoading(true)
    setGroupsError(null)
    try {
      setGroups(await listTradeGroups(security.code))
    } catch (caught) {
      setGroupsError(caught instanceof Error ? caught.message : '交易分组加载失败')
    } finally {
      setGroupsLoading(false)
    }
  }

  async function handleOpenDetail(group: TradeGroupSummary) {
    if (!selectedSecurity) {
      return
    }
    try {
      setDetail(await getTradeGroupDetail(selectedSecurity.code, group.date, group.side))
    } catch (caught) {
      setGroupsError(caught instanceof Error ? caught.message : '交易明细加载失败')
    }
  }

  return (
    <main className="app-shell">
      <ImportPanel
        importing={importing}
        result={importResult}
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
          groups={groups}
          loading={groupsLoading}
          error={groupsError}
          onOpenDetail={handleOpenDetail}
        />
      </section>

      <TradeDetailDialog detail={detail} onClose={() => setDetail(null)} />
    </main>
  )
}

export default App

import type { ChangeEvent } from 'react'
import { importStatement } from '../api/client'
import type { ImportResponse } from '../types'

type ImportPanelProps = {
  importing: boolean
  result: ImportResponse | null
  error: string | null
  onImportingChange: (value: boolean) => void
  onImported: (result: ImportResponse) => void
  onError: (message: string | null) => void
}

export function ImportPanel({
  importing,
  result,
  error,
  onImportingChange,
  onImported,
  onError,
}: ImportPanelProps) {
  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) {
      return
    }

    onImportingChange(true)
    onError(null)
    try {
      const response = await importStatement(file)
      onImported(response)
    } catch (caught) {
      onError(caught instanceof Error ? caught.message : '导入失败')
    } finally {
      onImportingChange(false)
    }
  }

  return (
    <section className="import-panel" aria-label="导入交割单" data-testid="import-panel">
      <div>
        <p className="eyebrow">本地解析</p>
        <h1>交易交割单可视化</h1>
        <p className="lede">
          上传固定格式交割单，先把真实买卖证券和逐笔明细整理出来。当前阶段暂不接 K 线行情。
        </p>
      </div>

      <label className="upload-card">
        <input
          type="file"
          accept=".xls,.xlsx,.csv,.txt"
          data-testid="statement-file-input"
          onChange={handleFileChange}
        />
        <span>{importing ? '正在导入...' : '选择交割单文件'}</span>
        <small>文件只发送到本地后端，不上传云端。</small>
      </label>

      {result ? (
        <div className="import-result" role="status" data-testid="import-result">
          <strong>{result.file_name}</strong>
          <span>原始 {result.total_rows} 条</span>
          <span>新增 {result.inserted_rows} 条</span>
          <span>跳过 {result.skipped_rows} 条</span>
          <span>买卖 {result.trade_rows} 条</span>
          <span>证券 {result.recognized_symbols} 个</span>
        </div>
      ) : null}

      {error ? <div className="error-banner">{error}</div> : null}
    </section>
  )
}

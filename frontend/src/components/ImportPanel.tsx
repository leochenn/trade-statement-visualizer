import type { ChangeEvent } from 'react'
import { importStatement } from '../api/client'
import type { ImportResponse } from '../types'

type ImportPanelProps = {
  importing: boolean
  results: ImportResponse[]
  error: string | null
  onImportingChange: (value: boolean) => void
  onImported: (results: ImportResponse[]) => void
  onError: (message: string | null) => void
}

export function ImportPanel({
  importing,
  results,
  error,
  onImportingChange,
  onImported,
  onError,
}: ImportPanelProps) {
  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? [])
    event.target.value = ''
    if (files.length === 0) {
      return
    }

    onImportingChange(true)
    onError(null)
    const imported: ImportResponse[] = []
    const failed: string[] = []
    try {
      for (const file of files) {
        try {
          imported.push(await importStatement(file))
        } catch (caught) {
          const message = caught instanceof Error ? caught.message : '导入失败'
          failed.push(`${file.name}：${message}`)
        }
      }
      if (imported.length > 0) {
        onImported(imported)
      }
      if (failed.length > 0) {
        onError(failed.join('；'))
      }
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
          multiple
          data-testid="statement-file-input"
          onChange={handleFileChange}
        />
        <span>{importing ? '正在导入多个账户...' : '选择一个或多个交割单'}</span>
        <small>可一次选择多个账户文件；数据只发送到本地后端。</small>
      </label>

      {results.length > 0 ? (
        <div className="import-result" role="status" data-testid="import-result">
          <strong>
            {results.length === 1 ? results[0].file_name : `已处理 ${results.length} 个文件`}
          </strong>
          <span>原始 {sumResults(results, 'total_rows')} 条</span>
          <span>新增 {sumResults(results, 'inserted_rows')} 条</span>
          <span>跳过 {sumResults(results, 'skipped_rows')} 条</span>
          <span>买卖 {sumResults(results, 'trade_rows')} 条</span>
        </div>
      ) : null}

      {error ? <div className="error-banner">{error}</div> : null}
    </section>
  )
}

function sumResults(
  results: ImportResponse[],
  field: 'total_rows' | 'inserted_rows' | 'skipped_rows' | 'trade_rows',
) {
  return results.reduce((total, result) => total + result[field], 0)
}

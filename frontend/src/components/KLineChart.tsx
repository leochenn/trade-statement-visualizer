import { useMemo, useRef, useState } from 'react'
import type { PointerEvent as ReactPointerEvent } from 'react'
import type { DailyQuoteItem, TradeGroupSummary } from '../types'

type KLineChartProps = {
  quotes: DailyQuoteItem[]
  markers: TradeGroupSummary[]
  onOpenDetail: (group: TradeGroupSummary) => void
}

type RangeMode = 'all' | 'recent60' | 'recent120'

type ActiveInfo =
  | {
      kind: 'quote'
      index: number
      quote: DailyQuoteItem
      markers: TradeGroupSummary[]
    }
  | {
      kind: 'marker'
      index: number
      marker: TradeGroupSummary
      quote: DailyQuoteItem
    }
  | null

type DragState = {
  pointerId: number
  startX: number
  startWindowStart: number
  hasDragged: boolean
}

const width = 920
const height = 500
const margin = { top: 28, right: 70, bottom: 42, left: 60 }
const pricePlotHeight = 316
const plotGap = 28
const volumePlotHeight = height - margin.top - pricePlotHeight - plotGap - margin.bottom
const priceBottom = margin.top + pricePlotHeight
const volumeTop = priceBottom + plotGap
const volumeBottom = volumeTop + volumePlotHeight
const rangeOptions: { mode: RangeMode; label: string }[] = [
  { mode: 'all', label: '全部' },
  { mode: 'recent120', label: '最近 120' },
  { mode: 'recent60', label: '最近 60' },
]

export function KLineChart({ quotes, markers, onOpenDetail }: KLineChartProps) {
  const dragStateRef = useRef<DragState | null>(null)
  const suppressMarkerClickRef = useRef(false)
  const [rangeMode, setRangeMode] = useState<RangeMode>('recent120')
  const [windowStart, setWindowStart] = useState(Number.MAX_SAFE_INTEGER)
  const [activeInfo, setActiveInfo] = useState<ActiveInfo>(null)
  const [isPanning, setIsPanning] = useState(false)
  const sortedQuotes = useMemo(
    () => [...quotes].sort((left, right) => left.date.localeCompare(right.date)),
    [quotes],
  )
  const markersByDate = useMemo(() => {
    const byDate = new Map<string, TradeGroupSummary[]>()
    for (const marker of markers) {
      const items = byDate.get(marker.date) ?? []
      items.push(marker)
      byDate.set(marker.date, items)
    }
    return byDate
  }, [markers])
  const visibleCount = getVisibleCount(rangeMode, sortedQuotes.length)
  const maxWindowStart = Math.max(sortedQuotes.length - visibleCount, 0)
  const currentWindowStart = rangeMode === 'all' ? 0 : clamp(windowStart, 0, maxWindowStart)
  const visibleQuotes = sortedQuotes.slice(currentWindowStart, currentWindowStart + visibleCount)
  const isOverview = rangeMode === 'all'
  const canPan = rangeMode !== 'all' && maxWindowStart > 0

  if (sortedQuotes.length === 0) {
    return null
  }

  const visibleStartDate = visibleQuotes[0]?.date
  const visibleEndDate = visibleQuotes.at(-1)?.date
  const priceValues = visibleQuotes.flatMap((quote) => [
    toNumber(quote.high),
    toNumber(quote.low),
    toNumber(quote.open),
    toNumber(quote.close),
  ])
  const minValue = Math.min(...priceValues)
  const maxValue = Math.max(...priceValues)
  const padding = Math.max((maxValue - minValue) * 0.08, 0.01)
  const minPrice = minValue - padding
  const maxPrice = maxValue + padding
  const plotWidth = width - margin.left - margin.right
  const step = plotWidth / Math.max(visibleQuotes.length, 1)
  const candleWidth = Math.max(4, Math.min(14, step * 0.54))
  const volumeBarWidth = Math.max(1, Math.min(10, step * 0.62))
  const quoteIndexByDate = new Map(visibleQuotes.map((quote, index) => [quote.date, index]))
  const ticks = Array.from({ length: 5 }, (_, index) => minPrice + ((maxPrice - minPrice) * index) / 4)
  const maxVolume = Math.max(...visibleQuotes.map((quote) => toNumber(quote.volume)), 0)
  const volumeScaleMax = maxVolume > 0 ? maxVolume : 1

  function xForIndex(index: number) {
    return margin.left + step * index + step / 2
  }

  function yForPrice(price: number) {
    return margin.top + ((maxPrice - price) / (maxPrice - minPrice)) * pricePlotHeight
  }

  function yForVolume(volume: number) {
    return volumeBottom - (volume / volumeScaleMax) * volumePlotHeight
  }

  const plottedMarkers = markers.flatMap((marker) => {
    const index = quoteIndexByDate.get(marker.date)
    if (index === undefined) {
      return []
    }
    const quote = visibleQuotes[index]
    const price = marker.side === 'buy' ? toNumber(quote.low) : toNumber(quote.high)
    const yOffset = marker.side === 'buy' ? 18 : -18
    return [{ marker, quote, index, x: xForIndex(index), y: yForPrice(price) + yOffset }]
  })
  const closePath = visibleQuotes
    .map(
      (quote, index) =>
        `${index === 0 ? 'M' : 'L'} ${xForIndex(index)} ${yForPrice(toNumber(quote.close))}`,
    )
    .join(' ')

  function handleRangeModeChange(nextMode: RangeMode) {
    setActiveInfo(null)
    setRangeMode(nextMode)
    setWindowStart(getMaxWindowStart(nextMode, sortedQuotes.length))
  }

  function handleReturnToLatest() {
    setActiveInfo(null)
    setWindowStart(maxWindowStart)
  }

  function handlePanStart(event: ReactPointerEvent<SVGSVGElement>) {
    if (!canPan || event.button !== 0) {
      return
    }
    event.preventDefault()
    dragStateRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startWindowStart: currentWindowStart,
      hasDragged: false,
    }
    event.currentTarget.setPointerCapture(event.pointerId)
  }

  function handlePanMove(event: ReactPointerEvent<SVGSVGElement>) {
    const dragState = dragStateRef.current
    if (!dragState || dragState.pointerId !== event.pointerId) {
      return
    }

    const deltaX = event.clientX - dragState.startX
    if (!dragState.hasDragged && Math.abs(deltaX) < 6) {
      return
    }

    const nextWindowStart = clamp(
      dragState.startWindowStart - Math.round(deltaX / Math.max(step, 1)),
      0,
      maxWindowStart,
    )
    if (!dragState.hasDragged) {
      dragState.hasDragged = true
      setIsPanning(true)
      setActiveInfo(null)
    }
    setWindowStart(nextWindowStart)
    event.preventDefault()
  }

  function handlePanEnd(event: ReactPointerEvent<SVGSVGElement>) {
    const dragState = dragStateRef.current
    if (!dragState || dragState.pointerId !== event.pointerId) {
      return
    }

    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId)
    }
    if (dragState.hasDragged) {
      suppressMarkerClickRef.current = true
      window.setTimeout(() => {
        suppressMarkerClickRef.current = false
      }, 150)
    }
    dragStateRef.current = null
    setIsPanning(false)
  }

  function showQuoteInfo(quote: DailyQuoteItem, index: number) {
    if (dragStateRef.current?.hasDragged) {
      return
    }
    setActiveInfo({
      kind: 'quote',
      index,
      quote,
      markers: markersByDate.get(quote.date) ?? [],
    })
  }

  function showMarkerInfo(marker: TradeGroupSummary, quote: DailyQuoteItem, index: number) {
    if (dragStateRef.current?.hasDragged) {
      return
    }
    setActiveInfo({
      kind: 'marker',
      index,
      marker,
      quote,
    })
  }

  const defaultInfo =
    visibleQuotes.length > 0
      ? {
          kind: 'quote' as const,
          index: visibleQuotes.length - 1,
          quote: visibleQuotes[visibleQuotes.length - 1],
          markers: markersByDate.get(visibleQuotes[visibleQuotes.length - 1].date) ?? [],
        }
      : null
  const displayInfo = activeInfo ?? defaultInfo
  const activeIndex = activeInfo?.index
  const activeX = activeIndex === undefined ? null : xForIndex(activeIndex)

  return (
    <div className="kline-card" data-testid="kline-chart">
      <div className="kline-toolbar">
        <div className="kline-title">
          <strong>不复权日 K</strong>
          <span data-testid="kline-visible-range">
            {formatDate(visibleStartDate)} 至 {formatDate(visibleEndDate)}
          </span>
        </div>
        <div className="kline-range-buttons" aria-label="K 线区间">
          {rangeOptions.map((option) => (
            <button
              className={rangeMode === option.mode ? 'active' : ''}
              data-testid={`kline-range-${option.mode}`}
              key={option.mode}
              type="button"
              onClick={() => handleRangeModeChange(option.mode)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {canPan ? (
        <div className="kline-window-tools">
          <small data-testid="kline-window-status">
            窗口 {currentWindowStart + 1}-{currentWindowStart + visibleQuotes.length} /{' '}
            {sortedQuotes.length}
          </small>
          {currentWindowStart < maxWindowStart ? (
            <button
              data-testid="kline-latest-button"
              type="button"
              onClick={handleReturnToLatest}
            >
              回到最新
            </button>
          ) : null}
        </div>
      ) : null}

      {displayInfo ? (
        <div className="kline-info-panel" data-testid="kline-info-panel">
          {displayInfo.kind === 'quote' ? (
            <QuoteInfoContent markers={displayInfo.markers} quote={displayInfo.quote} />
          ) : (
            <MarkerInfoContent marker={displayInfo.marker} quote={displayInfo.quote} />
          )}
        </div>
      ) : null}

      <div
        className={`kline-chart-body${canPan ? ' can-pan' : ''}${isPanning ? ' panning' : ''}`}
        onPointerLeave={() => setActiveInfo(null)}
      >
        <svg
          className="kline-svg"
          data-testid="kline-pan-surface"
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label="K 线图"
          onPointerDown={handlePanStart}
          onPointerMove={handlePanMove}
          onPointerUp={handlePanEnd}
          onPointerCancel={handlePanEnd}
        >
          <line
            className="axis-line"
            x1={margin.left}
            y1={priceBottom}
            x2={width - margin.right}
            y2={priceBottom}
          />
          <line
            className="axis-line"
            x1={margin.left}
            y1={margin.top}
            x2={margin.left}
            y2={volumeBottom}
          />
          <line
            className="axis-line"
            x1={margin.left}
            y1={volumeBottom}
            x2={width - margin.right}
            y2={volumeBottom}
          />

          {ticks.map((tick) => {
            const y = yForPrice(tick)
            return (
              <g key={tick}>
                <line
                  className="grid-line"
                  x1={margin.left}
                  y1={y}
                  x2={width - margin.right}
                  y2={y}
                />
                <text className="axis-label" x={width - margin.right + 10} y={y + 4}>
                  {formatPrice(tick)}
                </text>
              </g>
            )
          })}

          {isOverview ? (
            <>
              <path className="overview-close-line" d={closePath} data-testid="kline-overview-line" />
              {visibleQuotes.map((quote, index) => {
                const x = xForIndex(index)
                const hitWidth = Math.max(Math.min(step, 18), 4)
                return (
                  <rect
                    className="overview-hit-target"
                    data-testid={`kline-overview-hit-${quote.date}`}
                    key={quote.date}
                    x={x - hitWidth / 2}
                    y={margin.top}
                    width={hitWidth}
                    height={volumeBottom - margin.top}
                    onPointerMove={() => showQuoteInfo(quote, index)}
                  />
                )
              })}
            </>
          ) : (
            visibleQuotes.map((quote, index) => {
              const open = toNumber(quote.open)
              const close = toNumber(quote.close)
              const high = toNumber(quote.high)
              const low = toNumber(quote.low)
              const x = xForIndex(index)
              const bodyY = Math.min(yForPrice(open), yForPrice(close))
              const bodyHeight = Math.max(2, Math.abs(yForPrice(open) - yForPrice(close)))
              const direction = close >= open ? 'up' : 'down'
              const hitWidth = Math.max(candleWidth, Math.min(step, 18), 8)
              return (
                <g
                  className={`candle ${direction}${activeIndex === index ? ' active' : ''}`}
                  key={quote.date}
                  onPointerMove={() => showQuoteInfo(quote, index)}
                >
                  <rect
                    className="candle-hit-target"
                    data-testid={`kline-candle-${quote.date}`}
                    x={x - hitWidth / 2}
                    y={margin.top}
                    width={hitWidth}
                    height={volumeBottom - margin.top}
                  />
                  <line x1={x} y1={yForPrice(high)} x2={x} y2={yForPrice(low)} />
                  <rect
                    x={x - candleWidth / 2}
                    y={bodyY}
                    width={candleWidth}
                    height={bodyHeight}
                    rx="1.5"
                  />
                </g>
              )
            })
          )}

          <g className="volume-layer" data-testid="kline-volume-panel">
            <text className="axis-label volume-title" x={margin.left} y={volumeTop - 8}>
              成交量
            </text>
            <text className="axis-label volume-label" x={width - margin.right + 10} y={volumeTop + 4}>
              {formatCompactNumber(maxVolume)}
            </text>
            {visibleQuotes.map((quote, index) => {
              const open = toNumber(quote.open)
              const close = toNumber(quote.close)
              const volume = toNumber(quote.volume)
              const y = yForVolume(volume)
              const direction = close >= open ? 'up' : 'down'
              return (
                <rect
                  className={`volume-bar ${direction}${activeIndex === index ? ' active' : ''}`}
                  data-testid={`kline-volume-${quote.date}`}
                  key={quote.date}
                  x={xForIndex(index) - volumeBarWidth / 2}
                  y={y}
                  width={volumeBarWidth}
                  height={Math.max(1, volumeBottom - y)}
                />
              )
            })}
          </g>

          {activeX !== null ? (
            <rect
              className="kline-crosshair"
              data-testid="kline-crosshair"
              x={activeX - 0.5}
              y={margin.top}
              width="1"
              height={volumeBottom - margin.top}
            />
          ) : null}

          {plottedMarkers.map(({ marker, quote, index, x, y }) => (
            <g
              aria-label={`${formatDate(marker.date)} ${marker.side === 'buy' ? '买入' : '卖出'} ${
                marker.count
              } 笔`}
              className={`trade-marker ${marker.side}${isOverview ? ' overview' : ''}`}
              data-testid={`kline-marker-${marker.date}-${marker.side}`}
              key={`${marker.date}-${marker.side}`}
              role="button"
              tabIndex={0}
              onClick={() => {
                if (suppressMarkerClickRef.current) {
                  suppressMarkerClickRef.current = false
                  return
                }
                onOpenDetail(marker)
              }}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  onOpenDetail(marker)
                }
              }}
              onPointerDown={(event) => event.stopPropagation()}
              onPointerMove={() => showMarkerInfo(marker, quote, index)}
            >
              <circle className="marker-hit-target" cx={x} cy={y} r={isOverview ? '12' : '20'} />
              <title>
                {formatDate(marker.date)} {marker.side === 'buy' ? '买入' : '卖出'} {marker.count}{' '}
                笔
              </title>
              <text
                className="marker-label"
                data-testid={`kline-marker-label-${marker.date}-${marker.side}`}
                x={x}
                y={y}
              >
                {marker.side === 'buy' ? 'B' : 'S'}
              </text>
            </g>
          ))}

          {visibleQuotes.length > 1 ? (
            <>
              <text className="axis-label date-label" x={margin.left} y={height - 12}>
                {formatDate(visibleQuotes[0].date)}
              </text>
              <text className="axis-label date-label" x={width - margin.right} y={height - 12}>
                {formatDate(visibleQuotes.at(-1)?.date)}
              </text>
            </>
          ) : null}
        </svg>
      </div>
    </div>
  )
}

function QuoteInfoContent({
  quote,
  markers,
}: {
  quote: DailyQuoteItem
  markers: TradeGroupSummary[]
}) {
  return (
    <>
      <strong>{formatDate(quote.date)}</strong>
      <div className="info-grid">
        <span>开 {formatNullable(quote.open)}</span>
        <span>高 {formatNullable(quote.high)}</span>
        <span>低 {formatNullable(quote.low)}</span>
        <span>收 {formatNullable(quote.close)}</span>
        <span>量 {formatNullable(quote.volume)}</span>
        <span>额 {formatNullable(quote.amount)}</span>
      </div>
      {markers.length ? (
        <div className="info-markers">
          {markers.map((marker) => (
            <small key={`${marker.date}-${marker.side}`}>
              {marker.side === 'buy' ? '买入' : '卖出'} {marker.count} 笔 / {marker.quantity}
            </small>
          ))}
        </div>
      ) : null}
    </>
  )
}

function MarkerInfoContent({ marker, quote }: { marker: TradeGroupSummary; quote: DailyQuoteItem }) {
  return (
    <>
      <strong>
        {formatDate(marker.date)} {marker.side === 'buy' ? '买入' : '卖出'}
      </strong>
      <div className="info-grid">
        <span>笔数 {marker.count}</span>
        <span>数量 {marker.quantity}</span>
        <span>成交额 {marker.amount}</span>
        <span>发生额 {marker.cash_amount}</span>
        <span>费用 {marker.fees_total}</span>
        <span>收 {formatNullable(quote.close)}</span>
      </div>
    </>
  )
}

function getVisibleCount(mode: RangeMode, quoteCount: number) {
  if (mode === 'recent60') {
    return Math.min(60, quoteCount)
  }
  if (mode === 'recent120') {
    return Math.min(120, quoteCount)
  }
  return quoteCount
}

function getMaxWindowStart(mode: RangeMode, quoteCount: number) {
  return Math.max(quoteCount - getVisibleCount(mode, quoteCount), 0)
}

function clamp(value: number, min: number, max: number) {
  if (!Number.isFinite(value)) {
    return min
  }
  return Math.min(Math.max(value, min), max)
}

function formatNullable(value: string | null | undefined) {
  if (value === null || value === undefined || value === '') {
    return '-'
  }
  return value
}

function toNumber(value: string | null | undefined) {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : 0
}

function formatPrice(value: number) {
  return value.toFixed(value >= 100 ? 1 : 2)
}

function formatCompactNumber(value: number) {
  if (!Number.isFinite(value) || value <= 0) {
    return '-'
  }
  if (value >= 100000000) {
    return `${(value / 100000000).toFixed(1)}亿`
  }
  if (value >= 10000) {
    return `${(value / 10000).toFixed(1)}万`
  }
  return Math.round(value).toLocaleString('zh-CN')
}

function formatDate(value: string | undefined) {
  if (!value || value.length !== 8) {
    return value ?? ''
  }
  return `${value.slice(0, 4)}-${value.slice(4, 6)}-${value.slice(6)}`
}

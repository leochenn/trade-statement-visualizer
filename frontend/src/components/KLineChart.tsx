import { useMemo, useRef, useState } from 'react'
import type { PointerEvent as ReactPointerEvent } from 'react'
import type { DailyQuoteItem, TradeGroupSummary } from '../types'

type KLineChartProps = {
  quotes: DailyQuoteItem[]
  markers: TradeGroupSummary[]
  onOpenDetail: (group: TradeGroupSummary) => void
}

type RangeMode = 'all' | 'recent60' | 'recent120'

type TooltipState =
  | {
      kind: 'quote'
      x: number
      y: number
      containerWidth: number
      containerHeight: number
      quote: DailyQuoteItem
      markers: TradeGroupSummary[]
    }
  | {
      kind: 'marker'
      x: number
      y: number
      containerWidth: number
      containerHeight: number
      marker: TradeGroupSummary
    }
  | null

const width = 920
const height = 420
const margin = { top: 28, right: 70, bottom: 42, left: 60 }
const rangeOptions: { mode: RangeMode; label: string }[] = [
  { mode: 'all', label: '全部' },
  { mode: 'recent120', label: '最近 120' },
  { mode: 'recent60', label: '最近 60' },
]

export function KLineChart({ quotes, markers, onOpenDetail }: KLineChartProps) {
  const chartBodyRef = useRef<HTMLDivElement | null>(null)
  const [rangeMode, setRangeMode] = useState<RangeMode>('recent120')
  const [windowStart, setWindowStart] = useState(Number.MAX_SAFE_INTEGER)
  const [tooltip, setTooltip] = useState<TooltipState>(null)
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
  const plotHeight = height - margin.top - margin.bottom
  const step = plotWidth / Math.max(visibleQuotes.length, 1)
  const candleWidth = Math.max(4, Math.min(14, step * 0.54))
  const quoteIndexByDate = new Map(visibleQuotes.map((quote, index) => [quote.date, index]))
  const ticks = Array.from({ length: 5 }, (_, index) => minPrice + ((maxPrice - minPrice) * index) / 4)

  function xForIndex(index: number) {
    return margin.left + step * index + step / 2
  }

  function yForPrice(price: number) {
    return margin.top + ((maxPrice - price) / (maxPrice - minPrice)) * plotHeight
  }

  const plottedMarkers = markers.flatMap((marker) => {
    const index = quoteIndexByDate.get(marker.date)
    if (index === undefined) {
      return []
    }
    const quote = visibleQuotes[index]
    const price = marker.side === 'buy' ? toNumber(quote.low) : toNumber(quote.high)
    const yOffset = marker.side === 'buy' ? 18 : -18
    return [{ marker, x: xForIndex(index), y: yForPrice(price) + yOffset }]
  })
  const closePath = visibleQuotes
    .map(
      (quote, index) =>
        `${index === 0 ? 'M' : 'L'} ${xForIndex(index)} ${yForPrice(toNumber(quote.close))}`,
    )
    .join(' ')

  function handleRangeModeChange(nextMode: RangeMode) {
    setTooltip(null)
    setRangeMode(nextMode)
    setWindowStart(getMaxWindowStart(nextMode, sortedQuotes.length))
  }

  function handleWindowStartChange(value: string) {
    setTooltip(null)
    setWindowStart(clamp(Number(value), 0, maxWindowStart))
  }

  function showQuoteTooltip(event: ReactPointerEvent<Element>, quote: DailyQuoteItem) {
    const position = relativePointerPosition(event)
    setTooltip({
      kind: 'quote',
      ...position,
      quote,
      markers: markersByDate.get(quote.date) ?? [],
    })
  }

  function showMarkerTooltip(event: ReactPointerEvent<Element>, marker: TradeGroupSummary) {
    const position = relativePointerPosition(event)
    setTooltip({
      kind: 'marker',
      ...position,
      marker,
    })
  }

  function relativePointerPosition(event: ReactPointerEvent<Element>) {
    const bounds = chartBodyRef.current?.getBoundingClientRect()
    if (!bounds) {
      return {
        x: event.clientX,
        y: event.clientY,
        containerWidth: width,
        containerHeight: height,
      }
    }
    return {
      x: event.clientX - bounds.left,
      y: event.clientY - bounds.top,
      containerWidth: bounds.width,
      containerHeight: bounds.height,
    }
  }

  const tooltipStyle = tooltip ? getTooltipStyle(tooltip) : undefined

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

      {rangeMode !== 'all' && maxWindowStart > 0 ? (
        <div className="kline-range-control">
          <input
            aria-label="K 线窗口起点"
            data-testid="kline-window-slider"
            max={maxWindowStart}
            min={0}
            onChange={(event) => handleWindowStartChange(event.target.value)}
            type="range"
            value={currentWindowStart}
          />
          <small>
            窗口 {currentWindowStart + 1}-{currentWindowStart + visibleQuotes.length} /{' '}
            {sortedQuotes.length}
          </small>
        </div>
      ) : null}

      <div
        className="kline-chart-body"
        ref={chartBodyRef}
        onPointerLeave={() => setTooltip(null)}
      >
        <svg className="kline-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="K 线图">
          <line
            className="axis-line"
            x1={margin.left}
            y1={height - margin.bottom}
            x2={width - margin.right}
            y2={height - margin.bottom}
          />
          <line
            className="axis-line"
            x1={margin.left}
            y1={margin.top}
            x2={margin.left}
            y2={height - margin.bottom}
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
                    height={plotHeight}
                    onPointerMove={(event) => showQuoteTooltip(event, quote)}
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
                  className={`candle ${direction}`}
                  key={quote.date}
                  onPointerMove={(event) => showQuoteTooltip(event, quote)}
                >
                  <rect
                    className="candle-hit-target"
                    data-testid={`kline-candle-${quote.date}`}
                    x={x - hitWidth / 2}
                    y={margin.top}
                    width={hitWidth}
                    height={plotHeight}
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

          {plottedMarkers.map(({ marker, x, y }) => (
            <g
              aria-label={`${formatDate(marker.date)} ${marker.side === 'buy' ? '买入' : '卖出'} ${
                marker.count
              } 笔`}
              className={`trade-marker ${marker.side}`}
              data-testid={`kline-marker-${marker.date}-${marker.side}`}
              key={`${marker.date}-${marker.side}`}
              role="button"
              tabIndex={0}
              onClick={() => onOpenDetail(marker)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  onOpenDetail(marker)
                }
              }}
              onPointerMove={(event) => showMarkerTooltip(event, marker)}
            >
              {isOverview ? (
                <circle className={`overview-event-dot ${marker.side}`} cx={x} cy={y} r="3.5" />
              ) : null}
              <circle className="marker-hit-target" cx={x} cy={y} r={isOverview ? '12' : '20'} />
              <title>
                {formatDate(marker.date)} {marker.side === 'buy' ? '买入' : '卖出'} {marker.count}{' '}
                笔
              </title>
              {!isOverview && marker.side === 'buy' ? (
                <polygon points={`${x},${y - 10} ${x - 9},${y + 8} ${x + 9},${y + 8}`} />
              ) : null}
              {!isOverview && marker.side === 'sell' ? (
                <polygon points={`${x},${y + 10} ${x - 9},${y - 8} ${x + 9},${y - 8}`} />
              ) : null}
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

        {tooltip ? (
          <div className="kline-tooltip" data-testid="kline-tooltip" style={tooltipStyle}>
            {tooltip.kind === 'quote' ? (
              <QuoteTooltipContent markers={tooltip.markers} quote={tooltip.quote} />
            ) : (
              <MarkerTooltipContent marker={tooltip.marker} />
            )}
          </div>
        ) : null}
      </div>
    </div>
  )
}

function QuoteTooltipContent({
  quote,
  markers,
}: {
  quote: DailyQuoteItem
  markers: TradeGroupSummary[]
}) {
  return (
    <>
      <strong>{formatDate(quote.date)}</strong>
      <div className="tooltip-grid">
        <span>开 {formatNullable(quote.open)}</span>
        <span>高 {formatNullable(quote.high)}</span>
        <span>低 {formatNullable(quote.low)}</span>
        <span>收 {formatNullable(quote.close)}</span>
        <span>量 {formatNullable(quote.volume)}</span>
        <span>额 {formatNullable(quote.amount)}</span>
      </div>
      {markers.length ? (
        <div className="tooltip-markers">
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

function MarkerTooltipContent({ marker }: { marker: TradeGroupSummary }) {
  return (
    <>
      <strong>
        {formatDate(marker.date)} {marker.side === 'buy' ? '买入' : '卖出'}
      </strong>
      <div className="tooltip-grid">
        <span>笔数 {marker.count}</span>
        <span>数量 {marker.quantity}</span>
        <span>成交额 {marker.amount}</span>
        <span>发生额 {marker.cash_amount}</span>
        <span>费用 {marker.fees_total}</span>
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

function getTooltipStyle(tooltip: Exclude<TooltipState, null>) {
  const tooltipWidth = tooltip.kind === 'quote' ? 270 : 250
  const tooltipHeight = tooltip.kind === 'quote' ? 148 : 126
  const left = Math.min(tooltip.x + 14, Math.max(8, tooltip.containerWidth - tooltipWidth - 8))
  const top = clamp(
    tooltip.y - tooltipHeight / 2,
    8,
    Math.max(8, tooltip.containerHeight - tooltipHeight - 8),
  )
  return {
    left,
    top,
    width: tooltipWidth,
  }
}

function clamp(value: number, min: number, max: number) {
  if (!Number.isFinite(value)) {
    return min
  }
  return Math.min(Math.max(value, min), max)
}

function formatNullable(value: string | null) {
  if (value === null || value === '') {
    return '-'
  }
  return value
}

function toNumber(value: string) {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : 0
}

function formatPrice(value: number) {
  return value.toFixed(value >= 100 ? 1 : 2)
}

function formatDate(value: string | undefined) {
  if (!value || value.length !== 8) {
    return value ?? ''
  }
  return `${value.slice(0, 4)}-${value.slice(4, 6)}-${value.slice(6)}`
}

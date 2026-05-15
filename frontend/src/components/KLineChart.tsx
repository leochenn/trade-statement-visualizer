import type { DailyQuoteItem, TradeGroupSummary } from '../types'

type KLineChartProps = {
  quotes: DailyQuoteItem[]
  markers: TradeGroupSummary[]
  onOpenDetail: (group: TradeGroupSummary) => void
}

const width = 920
const height = 420
const margin = { top: 28, right: 70, bottom: 42, left: 60 }

export function KLineChart({ quotes, markers, onOpenDetail }: KLineChartProps) {
  const sortedQuotes = [...quotes].sort((left, right) => left.date.localeCompare(right.date))
  if (sortedQuotes.length === 0) {
    return null
  }

  const priceValues = sortedQuotes.flatMap((quote) => [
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
  const step = plotWidth / Math.max(sortedQuotes.length, 1)
  const candleWidth = Math.max(4, Math.min(14, step * 0.54))
  const quoteIndexByDate = new Map(sortedQuotes.map((quote, index) => [quote.date, index]))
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
    const quote = sortedQuotes[index]
    const price = marker.side === 'buy' ? toNumber(quote.low) : toNumber(quote.high)
    const yOffset = marker.side === 'buy' ? 18 : -18
    return [{ marker, x: xForIndex(index), y: yForPrice(price) + yOffset }]
  })

  return (
    <div className="kline-card" data-testid="kline-chart">
      <div className="kline-title">
        <strong>不复权日 K</strong>
        <span>
          {formatDate(sortedQuotes[0]?.date)} 至 {formatDate(sortedQuotes.at(-1)?.date)}
        </span>
      </div>
      <svg className="kline-svg" viewBox={`0 0 ${width} ${height}`} role="img">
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

        {sortedQuotes.map((quote, index) => {
          const open = toNumber(quote.open)
          const close = toNumber(quote.close)
          const high = toNumber(quote.high)
          const low = toNumber(quote.low)
          const x = xForIndex(index)
          const bodyY = Math.min(yForPrice(open), yForPrice(close))
          const bodyHeight = Math.max(2, Math.abs(yForPrice(open) - yForPrice(close)))
          const direction = close >= open ? 'up' : 'down'
          return (
            <g className={`candle ${direction}`} key={quote.date}>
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
        })}

        {plottedMarkers.map(({ marker, x, y }) => (
          <g
            className={`trade-marker ${marker.side}`}
            key={`${marker.date}-${marker.side}`}
            role="button"
            tabIndex={0}
            onClick={() => onOpenDetail(marker)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' || event.key === ' ') {
                onOpenDetail(marker)
              }
            }}
          >
            <title>
              {formatDate(marker.date)} {marker.side === 'buy' ? '买入' : '卖出'} {marker.count} 笔
            </title>
            {marker.side === 'buy' ? (
              <polygon points={`${x},${y - 10} ${x - 9},${y + 8} ${x + 9},${y + 8}`} />
            ) : (
              <polygon points={`${x},${y + 10} ${x - 9},${y - 8} ${x + 9},${y - 8}`} />
            )}
            <text x={x + 12} y={y + 4}>
              {marker.count}
            </text>
          </g>
        ))}

        {sortedQuotes.length > 1 ? (
          <>
            <text className="axis-label date-label" x={margin.left} y={height - 12}>
              {formatDate(sortedQuotes[0].date)}
            </text>
            <text className="axis-label date-label" x={width - margin.right} y={height - 12}>
              {formatDate(sortedQuotes.at(-1)?.date)}
            </text>
          </>
        ) : null}
      </svg>
    </div>
  )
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

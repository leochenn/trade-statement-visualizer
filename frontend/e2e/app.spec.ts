import { expect, test } from '@playwright/test'
import { mockApi } from './fixtures/mockApi'

const transparentSvgFills = ['none', 'rgba(0, 0, 0, 0)', 'transparent']

test('imports a statement and refreshes the security list', async ({ page }) => {
  await mockApi(page, { initialSecurities: false })

  await page.goto('/')

  await expect(page.getByTestId('import-panel')).toBeVisible()
  await expect(page.getByTestId('empty-trade-state')).toBeVisible()
  await expect(page.getByTestId('security-row-600000')).toHaveCount(0)

  await page.getByTestId('statement-file-input').setInputFiles([
    'e2e/fixtures/sample-statement.tsv',
    'e2e/fixtures/sample-statement-account-2.tsv',
  ])

  await expect(page.getByTestId('import-result')).toContainText('已处理 2 个文件')
  await expect(page.getByTestId('security-row-600000')).toBeVisible()
})

test('filters securities, opens a chart, and shows trade details', async ({ page }) => {
  await mockApi(page)

  await page.goto('/')

  await expect(page.getByTestId('security-row-600000')).toBeVisible()
  await page.getByTestId('security-query-input').fill('ETF')
  await expect(page.getByTestId('security-row-600000')).toBeHidden()
  await expect(page.getByTestId('security-row-510300')).toBeVisible()

  await page.getByTestId('security-type-select').selectOption('etf')
  await expect(page.getByTestId('security-row-510300')).toBeVisible()

  await page.getByTestId('security-query-input').fill('')
  await page.getByTestId('security-type-select').selectOption('')
  await page.getByTestId('security-row-600000').click()

  await expect(page.getByTestId('trade-panel')).toContainText('600000')
  await expect(page.getByTestId('closed-position-summary')).toContainText('净盈亏')
  await expect(page.getByTestId('closed-position-summary')).toContainText('+¥236.60')
  await expect(page.getByTestId('closed-position-summary')).toContainText('万1.154')
  await expect(page.getByTestId('quote-maintenance-banner')).toBeVisible()
  await expect(page.getByTestId('kline-chart')).toBeVisible()
  await expect(page.getByTestId('kline-visible-range')).toContainText(
    '2026-01-31 至 2026-05-30',
  )
  await expect(page.getByTestId('kline-info-panel')).toContainText('2026-05-30')
  await expect(page.getByTestId('kline-volume-panel')).toBeVisible()
  await expect(page.getByTestId('kline-volume-20260510')).toBeVisible()
  await expect(page.getByTestId('kline-marker-label-20260510-buy')).toContainText('B')
  await expect(page.getByTestId('kline-marker-label-20260514-sell')).toContainText('S')
  await expect(page.getByTestId('trade-group-20260510-buy')).toContainText('均价')
  await expect(page.getByTestId('trade-group-20260510-buy')).toContainText('10.00')
  await expect(async () => {
    const chartUserSelect = await page
      .getByTestId('kline-chart')
      .evaluate((node) => getComputedStyle(node).userSelect)
    const buyFill = await page
      .getByTestId('kline-marker-label-20260510-buy')
      .evaluate((node) => getComputedStyle(node).fill)
    const sellFill = await page
      .getByTestId('kline-marker-label-20260514-sell')
      .evaluate((node) => getComputedStyle(node).fill)
    expect(chartUserSelect).toBe('none')
    expect(buyFill).toBe('rgb(184, 70, 46)')
    expect(sellFill).toBe('rgb(13, 143, 111)')
  }).toPass()

  await page.getByTestId('kline-candle-20260510').hover()
  await expect(async () => {
    const candleHitFill = await page
      .getByTestId('kline-candle-20260510')
      .evaluate((node) => getComputedStyle(node).fill)
    expect(transparentSvgFills).toContain(candleHitFill)
  }).toPass()
  await expect(page.getByTestId('kline-info-panel')).toContainText('2026-05-10')
  await expect(page.getByTestId('kline-info-panel')).toContainText('开盘')
  await expect(page.getByTestId('kline-info-panel')).toContainText('收盘')
  await expect(page.getByTestId('kline-info-panel')).toContainText('最高')
  await expect(page.getByTestId('kline-info-panel')).toContainText('最低')
  await expect(page.getByTestId('kline-info-panel')).toContainText('B 买入 2 笔')
  await expect(page.getByTestId('kline-info-panel')).toContainText('均价 10.00')
  await expect(page.getByTestId('kline-volume-active-metrics')).toContainText('当前量')
  await expect(page.getByTestId('kline-volume-active-metrics')).toContainText('成交额')
  await expect(page.getByTestId('kline-crosshair')).toBeVisible()
  await expect(page.getByTestId('kline-tooltip')).toHaveCount(0)

  await page.getByTestId('kline-marker-20260510-buy').hover()
  await expect(page.getByTestId('kline-info-panel')).toContainText('开盘')
  await expect(page.getByTestId('kline-info-panel')).toContainText('B 买入 2 笔')
  await expect(page.getByTestId('kline-info-panel')).toContainText('均价 10.00')

  await page.getByTestId('kline-marker-20260510-buy').click()
  await expect(page.getByTestId('trade-detail-dialog')).toHaveCount(0)

  await page.getByTestId('kline-range-recent60').click()
  await expect(page.getByTestId('kline-visible-range')).toContainText(
    '2026-04-01 至 2026-05-30',
  )
  await expect(page.getByTestId('kline-window-status')).toContainText('窗口 91-150 / 150')
  await expect(page.getByTestId('kline-window-slider')).toHaveCount(0)

  const panBox = await page.getByTestId('kline-pan-surface').boundingBox()
  expect(panBox).not.toBeNull()
  if (!panBox) {
    throw new Error('K line pan surface was not measurable')
  }
  const dragY = panBox.y + panBox.height * 0.45
  const dragStartX = panBox.x + panBox.width * 0.55
  await page.mouse.move(dragStartX, dragY)
  await page.mouse.down()
  await page.mouse.move(dragStartX + 220, dragY, { steps: 12 })
  await page.mouse.up()

  await expect(page.getByTestId('kline-latest-button')).toBeVisible()
  await expect(page.getByTestId('kline-window-status')).not.toContainText('窗口 91-150 / 150')

  await page.getByTestId('kline-latest-button').click()
  await expect(page.getByTestId('kline-visible-range')).toContainText(
    '2026-04-01 至 2026-05-30',
  )
  await expect(page.getByTestId('kline-window-status')).toContainText('窗口 91-150 / 150')
  await expect(page.getByTestId('kline-latest-button')).toHaveCount(0)

  await page.getByTestId('kline-range-all').click()
  await expect(page.getByTestId('kline-visible-range')).toContainText(
    '2026-01-01 至 2026-05-30',
  )
  await expect(page.getByTestId('kline-window-status')).toHaveCount(0)
  await expect(page.getByTestId('kline-overview-line')).toBeVisible()
  await expect(page.getByTestId('kline-volume-panel')).toBeVisible()
  await expect(async () => {
    const overviewHitFill = await page
      .getByTestId('kline-overview-hit-20260101')
      .evaluate((node) => getComputedStyle(node).fill)
    expect(transparentSvgFills).toContain(overviewHitFill)
  }).toPass()
  await expect(page.getByTestId('kline-candle-20260101')).toHaveCount(0)

  await page.getByTestId('trade-group-20260510-buy').click()

  await expect(page.getByTestId('trade-detail-dialog')).toBeVisible()
  await expect(page.getByTestId('trade-detail-dialog')).toContainText('600000')

  await page.getByTestId('trade-detail-close-button').click()
  await expect(page.getByTestId('trade-detail-dialog')).toHaveCount(0)
})

test('applies an optional inclusive analysis start date', async ({ page }) => {
  await mockApi(page)
  await page.goto('/')

  await page.getByTestId('security-row-600000').click()
  await expect(page.getByTestId('kline-marker-label-20260510-buy')).toBeVisible()

  await page.getByTestId('analysis-start-date-input').fill('2026-05-11')

  await expect(page.getByTestId('security-row-600000')).toContainText('买 0 / 卖 1')
  await expect(page.getByTestId('closed-position-summary')).toHaveCount(0)
  await expect(page.getByTestId('kline-marker-label-20260510-buy')).toHaveCount(0)
  await expect(page.getByTestId('kline-marker-label-20260514-sell')).toBeVisible()
  await expect(page.getByTestId('kline-visible-range')).toContainText(
    '2026-05-11 至 2026-05-30',
  )
})

test('shows quote diagnostics after quote failure and recovers with retry', async ({ page }) => {
  await mockApi(page, { initialQuoteMode: 'failed' })

  await page.goto('/')
  await page.getByTestId('security-row-600000').click()

  await expect(page.getByTestId('quote-failure-banner')).toBeVisible()
  await expect(page.getByTestId('quote-failure-banner')).toContainText('Quote provider unavailable')

  await page.getByTestId('quote-diagnostics-button').click()

  await expect(page.getByTestId('quote-diagnostics-panel')).toBeVisible()
  await expect(page.getByTestId('quote-diagnostics-panel')).toContainText('push2his.eastmoney.com')

  await page.getByTestId('quote-retry-button').click()

  await expect(page.getByTestId('quote-failure-banner')).toHaveCount(0)
  await expect(page.getByTestId('kline-chart')).toBeVisible()
})

test('clears quote cache and fetches quotes again', async ({ page }) => {
  await mockApi(page)

  await page.goto('/')
  await page.getByTestId('security-row-600000').click()

  await expect(page.getByTestId('kline-chart')).toBeVisible()

  page.once('dialog', async (dialog) => {
    expect(dialog.message()).toContain('600000')
    await dialog.accept()
  })
  await page.getByTestId('quote-clear-cache-button').click()

  await expect(page.getByTestId('quote-maintenance-message')).toContainText('150')
  await expect(page.getByTestId('kline-chart')).toHaveCount(0)

  await page.getByTestId('quote-refresh-button').click()

  await expect(page.getByTestId('kline-chart')).toBeVisible()
})

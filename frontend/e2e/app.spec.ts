import { expect, test } from '@playwright/test'
import { mockApi } from './fixtures/mockApi'

test('imports a statement and refreshes the security list', async ({ page }) => {
  await mockApi(page, { initialSecurities: false })

  await page.goto('/')

  await expect(page.getByTestId('import-panel')).toBeVisible()
  await expect(page.getByTestId('empty-trade-state')).toBeVisible()
  await expect(page.getByTestId('security-row-600000')).toHaveCount(0)

  await page.getByTestId('statement-file-input').setInputFiles('e2e/fixtures/sample-statement.tsv')

  await expect(page.getByTestId('import-result')).toContainText('sample-statement.tsv')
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
  await expect(page.getByTestId('quote-maintenance-banner')).toBeVisible()
  await expect(page.getByTestId('kline-chart')).toBeVisible()

  await page.getByTestId('trade-group-20260510-buy').click()

  await expect(page.getByTestId('trade-detail-dialog')).toBeVisible()
  await expect(page.getByTestId('trade-detail-dialog')).toContainText('600000')

  await page.getByTestId('trade-detail-close-button').click()
  await expect(page.getByTestId('trade-detail-dialog')).toHaveCount(0)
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

  await expect(page.getByTestId('quote-maintenance-message')).toContainText('4')
  await expect(page.getByTestId('kline-chart')).toHaveCount(0)

  await page.getByTestId('quote-refresh-button').click()

  await expect(page.getByTestId('kline-chart')).toBeVisible()
})


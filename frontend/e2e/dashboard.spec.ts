import { test, expect } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import type { Simulation } from '../src/transport'

const real = process.env.SS_E2E === 'uci-v2'
const sku = real ? '85123A' : '10001'
const release = real ? 'uci-v2' : 'demo'
test('inspect the stored release and compare advice with FastAPI', async ({ page, request }, info) => {
  const root = process.env.SS_CONTAINER === '1' ? '../data/container/dashboard/' : '../data/quality/dashboard/'
  const dir = root + release + '/' + info.project.name
  await mkdir(dir, { recursive: true })
  const capture = async (view: string) => {
    await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1)
    for (const control of await page.locator('input:visible,select:visible,button:visible,table:visible').all()) {
      await expect(control).toHaveAccessibleName(/\S/)
    }
    await expect(page.getByText(/Loading snapshot/)).toHaveCount(0)
    await expect(page.getByText('API connected')).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    await page.screenshot({ path: dir + '/' + view + '.png', fullPage: true, animations: 'disabled' })
  }
  const go = async (name: string) => {
    if (info.project.name === 'mobile') await page.getByRole('button', { name: 'Open menu' }).click()
    await page.getByRole('link', { name, exact: true }).click()
  }
  await page.goto('/')
  expect(await page.evaluate(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches)).toBe(true)
  await expect(page.locator('.source b')).toHaveText(real ? 'UCI Online Retail' : 'Synthetic demo')
  if (info.project.name === 'mobile') {
    await page.getByRole('button', { name: 'Open menu' }).click()
    await expect(page.getByRole('button', { name: 'Close menu' })).toBeFocused()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('button', { name: 'Open menu' })).toBeFocused()
  }
  await expect(page.locator('.metric').filter({ hasText: 'Forecasts' }).locator('strong')).toHaveText(real ? '622,738' : '2')
  await expect(page.locator('.chart .recharts-surface').first()).toBeVisible()
  await expect(page.locator('.ring')).toBeVisible()
  await capture('overview')
  // StrictMode can cancel the first fetch and mount another observer.
  // Hold the outage until the user can retry, regardless of request count.
  const catalog = (url: URL) => url.pathname === '/api/v1/products'
  let blocked = 0
  await page.route(catalog, route => {
    blocked++
    return route.abort()
  })
  await go('Product explorer')
  await expect.poll(() => blocked).toBeGreaterThan(0)
  const alert = page.getByRole('alert')
  await expect(alert).toBeVisible()
  const retry = alert.getByRole('button', { name: 'Try again' })
  await expect(retry).toBeEnabled()
  await expect(page.getByRole('table', { name: 'Catalog' })).toHaveCount(0)
  await page.unroute(catalog)
  const [response] = await Promise.all([
    page.waitForResponse(r => catalog(new URL(r.url())) && r.request().method() === 'GET'),
    retry.click()
  ])
  expect(response.status()).toBe(200)
  expect((await response.json()).snapshot).toBe(release)
  await expect(alert).toHaveCount(0)
  await expect(page.getByRole('table', { name: 'Catalog' })).toBeVisible()
  await capture('catalog')
  const search = page.getByLabel('Product ID', { exact: true })
  await search.fill(sku)
  await search.press('Enter')
  await expect(page.getByRole('heading', { name: 'Product ' + sku })).toBeVisible()
  await expect(page.getByRole('table', { name: 'Stored forecasts' })).toBeVisible()
  await capture('product')
  await page.getByRole('link', { name: 'Sales analytics' }).last().click()
  await expect(page.getByRole('heading', { name: 'Product ' + sku })).toBeVisible()
  await page.getByRole('button', { name: 'Daily' }).click()
  await page.getByText('View recorded values').click()
  const sale = (await (await request.get('/api/v1/products/' + sku + '/sales?limit=1')).json()).items[0]
  const row = page.locator('tbody tr').first()
  const day = new Date(sale.day + 'T00:00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric' })
  await expect(row.locator('td').first()).toHaveText(day)
  await expect(row.locator('td').last()).toHaveText(sale.units.toLocaleString('en-US'))
  await page.getByText('View recorded values').click()
  await capture('sales')
  await go('Forecasting')
  await expect(page.getByRole('table', { name: 'Weekly outcomes' })).toBeVisible()
  const prediction = (await (await request.get('/api/v1/products/' + sku + '/forecasts?model=MA28&include_actual=true&study=' + (real ? 'final' : 'example'))).json()).items[0]
  await expect(page.getByRole('table', { name: 'Weekly outcomes' }).locator('tbody tr').first()).toContainText(prediction.predicted.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }))
  await expect(page.getByRole('table', { name: 'Weekly outcomes' }).locator('tbody tr').first().locator('td').last()).toHaveText(prediction.actual_units.toLocaleString('en-US'))
  await capture('forecasts')
  await go('Inventory simulator')
  const policies = page.getByRole('table', { name: 'Simulated policies' })
  await expect(policies).toBeVisible()
  const scenario = page.getByRole('combobox', { name: 'Scenario', exact: true })
  await expect(scenario).toHaveValue('base')
  if (real) {
    await expect(scenario.getByRole('option', { name: 'lead2', exact: true })).toHaveCount(1)
    const cost = page.locator('.metric').filter({ hasText: 'Simulated cost' }).locator('strong')
    const previous = await cost.innerText()
    await scenario.selectOption({ value: 'lead2' })
    await expect(scenario).toHaveValue('lead2')
    await expect(page.getByRole('combobox', { name: 'Policy', exact: true })).toHaveValue('Buffered')
    const response = await request.get('/api/v1/inventory/simulations/lead2-Buffered')
    expect(response.ok()).toBe(true)
    const simulation: Simulation = await response.json()
    expect(simulation).toMatchObject({ scenario: 'lead2', policy: 'Buffered' })
    const m = simulation.metrics
    const decimal = (n: number) => n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    expect(m.fill_rate).not.toBeNull()
    const fill = decimal(m.fill_rate! * 100) + '%'
    await expect(cost).not.toHaveText(previous)
    await expect(cost).toHaveText(decimal(m.total_cost))
    await expect(page.locator('.metric').filter({ hasText: 'Fill rate' }).locator('strong')).toHaveText(fill)
    const buffered = policies.getByRole('row').filter({ has: page.getByRole('button', { name: 'Buffered', exact: true }) })
    await expect(buffered.getByRole('cell')).toHaveText([
      'Buffered', decimal(m.total_cost), fill, decimal(m.mean_stock),
      ...[m.shortage_weeks, m.orders, m.received].map(n => n?.toLocaleString('en-US') ?? '—')
    ])
  }
  await capture('inventory')
  await go('Replenishment planner')
  await page.getByLabel('Stock on hand').fill('0')
  await page.getByRole('button', { name: 'Calculate recommendation' }).click()
  await expect(page.getByRole('alert')).toContainText('No stock on hand')
  const result = await (await request.post('/api/v1/inventory/recommendations', { data: { product_id: sku, inventory_on_hand: 0, observation_date: '2011-09-15' } })).json()
  await expect(page.locator('.recommendation strong')).toHaveText(result.recommended_order_quantity.toLocaleString('en-US') + ' units')
  expect(result.purchase_order).toBe(false)
  await capture('planner')
})

if (process.env.SS_CONTAINER === '1') {
  test('direct SPA entry and reload through the local proxy', async ({ page }) => {
    for (const path of ['/', '/products', '/sales', '/forecasting', '/inventory', '/planner']) {
      await page.goto(path)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await page.reload()
      await expect(page.getByText('API connected')).toBeVisible()
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(page.getByRole('alert')).toHaveCount(0)
    }
  })
}

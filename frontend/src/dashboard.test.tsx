import { readFileSync } from 'node:fs'
import { describe, expect, it, vi } from 'vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { StrictMode } from 'react'
import { Catalog } from './Products'
import App from './App'
import { request, url } from './api'

function open(path: string, respond: (u: URL, init?: RequestInit) => unknown) {
  const fetcher = vi.fn(async (path: string, init?: RequestInit) => {
    const u = new URL(path, 'http://localhost')
    const body = u.pathname === '/ready' ? { status: 'ready' } : u.pathname === '/api/v1/models' ?
      { snapshot: 'demo', reference: 'MA28', models: ['MA28'] } : await respond(u, init)
    return body instanceof Response ? body : Response.json(body)
  })
  vi.stubGlobal('fetch', fetcher)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } })
  render(<QueryClientProvider client={client}>
    <MemoryRouter initialEntries={[path]}><App /></MemoryRouter>
  </QueryClientProvider>)
  return fetcher
}

const noRows = { snapshot: 'demo', items: [], limit: 12, offset: 0, has_more: false }
describe('dashboard contracts', () => {
  it('encodes product case and optional filters', () => {
    expect(url('/analytics/sales', { product_id: '15056bl', offset: 0, abc: '' })).toBe('/api/v1/analytics/sales?product_id=15056bl&offset=0')
  })
  it('rejects a response from a changed snapshot', async () => {
    vi.stubGlobal('fetch', async () => Response.json({ snapshot: 'uci-v2' }))
    await expect(request('/api/v1/products', undefined, undefined, 'demo')).rejects.toThrow('Snapshot changed')
  })
  it('paginates, resets offsets and displays empty cohorts', async () => {
    const user = userEvent.setup()
    const fetcher = open('/products', u => {
      if (u.searchParams.get('abc')) return noRows
      const offset = Number(u.searchParams.get('offset'))
      return {
        ...noRows,
        offset,
        has_more: !offset,
        items: [{ product_id: offset ? '15056bl' : '15056BL', first_seen: '2011-01-02', abc: 'C' }]
      }
    })
    expect(screen.getByText(/Loading snapshot/)).toBeInTheDocument()
    expect(await screen.findByText('15056BL')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByText('15056bl')).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('ABC category'), 'A')
    expect(await screen.findByText(/No products/)).toBeInTheDocument()
    expect(fetcher.mock.calls.at(-1)?.[0]).toBe('/api/v1/products?abc=A&limit=12&offset=0')
  })
  it('recovers from an API error', async () => {
    let fail = true
    open('/products', () => fail ? Response.json({ code: 'unavailable', message: 'Database offline' }, { status: 503 }) : noRows)
    expect(await screen.findByRole('alert')).toHaveTextContent('Database offline')
    fail = false
    await userEvent.click(screen.getByText('Try again'))
    expect(await screen.findByText(/No products/)).toBeInTheDocument()
  })
  it('recovers from a catalog outage after a StrictMode remount only on user retry', async () => {
    let offline = true
    const fetcher = vi.fn(async () => {
      if (offline) throw new TypeError('Failed to fetch')
      return Response.json(noRows)
    })
    vi.stubGlobal('fetch', fetcher)
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false, staleTime: 60000, refetchOnWindowFocus: false } }
    })
    render(<StrictMode>
      <QueryClientProvider client={client}>
        <MemoryRouter><Catalog /></MemoryRouter>
      </QueryClientProvider>
    </StrictMode>)

    expect(await screen.findByRole('alert')).toHaveTextContent('Failed to fetch')
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    const attempts = fetcher.mock.calls.length
    offline = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('table', { name: 'Catalog' })).toBeVisible()
    expect(fetcher).toHaveBeenCalledTimes(attempts + 1)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
  it('retains a case-sensitive product search', async () => {
    const fetcher = open('/products', u => u.pathname.endsWith('15056bl') ?
      { snapshot: 'demo', product_id: '15056bl', first_seen: '2011-01-01', abc: 'C' } : noRows)
    await userEvent.type(await screen.findByLabelText('Product ID'), '15056bl{Enter}')
    expect(await screen.findByRole('heading', { name: 'Product 15056bl' })).toBeVisible()
    expect(fetcher.mock.calls.some(([p]) => p === '/api/v1/products/15056bl')).toBe(true)
  })
  it('switches Buffered metrics and policy row from base to lead2 using the published aggregates', async ({ onTestFinished }) => {
    // jsdom has no layout engine. Give responsive charts a measurable viewport.
    const bounds = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect')
      .mockReturnValue(new DOMRect(0, 0, 500, 250))
    onTestFinished(() => { bounds.mockRestore() })
    const protocol = JSON.parse(readFileSync('../docs/inventory/protocol.json', 'utf8'))
    const report = JSON.parse(readFileSync('../docs/inventory/results.json', 'utf8'))
    const keys = ['base', 'lead2']
    const scenarios = keys.map(scenario => ({ scenario, parameters: protocol.scenarios[scenario] }))
    const simulations = keys.map(scenario => ({
      scenario, policy: 'Buffered', weeks: 8, metrics: report.scenarios[scenario].scores.Buffered
    }))
    open('/inventory', u => ({
      ...noRows, items: u.pathname.endsWith('/scenarios') ? scenarios : simulations
    }))
    const selector = await screen.findByRole('combobox', { name: 'Scenario' })
    const cost = within(screen.getByText('Simulated cost').closest('article')!)
    expect(selector).toHaveValue('base')
    expect(screen.getByText('Lead')).toHaveTextContent('Lead 1 wk')
    expect(cost.getByText('1,034,350.20')).toBeVisible()
    await userEvent.selectOptions(selector, 'lead2')
    expect(selector).toHaveValue('lead2')
    expect(screen.getByRole('combobox', { name: 'Policy' })).toHaveValue('Buffered')
    expect(screen.getByText('Lead')).toHaveTextContent('Lead 2 wk')
    expect(cost.getByText('1,268,534.80')).toBeVisible()
    const table = within(screen.getByRole('table', { name: 'Simulated policies' }))
    expect(table.getAllByRole('cell').map(cell => cell.textContent)).toEqual([
      'Buffered', '1,268,534.80', '82.20%', '128.28', '3,025', '13,766', '1,353,460'
    ])
  })
  it('requires valid service and stock before posting and clears stale advice', async () => {
    const user = userEvent.setup()
    const fetcher = open('/planner', (_, init) => ({
      ...JSON.parse(String(init?.body)),
      snapshot: 'demo',
      model: 'MA28',
      simulated: true, purchase_order: false,
      fallback: true,
      assumptions: ['Illustrative stock'],
      forecast_units: 7,
      inventory_position: 0,
      error_blocks: 0,
      recommended_order_quantity: 14,
      order_up_to: 14,
      buffer_quantile: .9,
      safety_stock: 0,
      arrival_date: '2011-09-23'
    }))
    const stock = await screen.findByLabelText('Stock on hand')
    const service = screen.getByLabelText(/Service level/)
    const button = screen.getByRole('button', { name: /Calculate/ })
    await user.type(stock, '-1')
    expect(stock).toBeInvalid()
    fireEvent.change(stock, { target: { value: '0' } })
    fireEvent.change(service, { target: { value: '1' } })
    await user.click(button)
    expect(screen.getByRole('alert')).toHaveTextContent('strictly between')
    expect(fetcher.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
    fireEvent.change(service, { target: { value: '0.9' } })
    await user.click(button)
    expect(await screen.findByText('Replenishment suggested')).toBeVisible()
    expect(screen.getByRole('alert')).toHaveTextContent('No stock')
    expect(screen.getByText(/Limited error/)).toBeVisible()
    const [path, init] = fetcher.mock.calls.at(-1)!
    expect(path).toBe('/api/v1/inventory/recommendations')
    expect(JSON.parse(String(init?.body))).toMatchObject({ inventory_on_hand: 0, lead_time: 1, policy: 'Buffered', forecast_horizon: 7 })
    await user.selectOptions(screen.getByLabelText('Lead time'), '2')
    await waitFor(() => expect(screen.queryByText('Replenishment suggested')).toBeNull())
    expect(screen.getByLabelText('Stock on order')).not.toHaveAttribute('readonly')
  })
  it('does not request backwards ranges', async () => {
    const fetcher = open('/sales', () => ({ snapshot: 'demo', series: [], products: 0, observations: 0, units: null }))
    await screen.findByText(/No recorded sales/)
    const before = fetcher.mock.calls.length
    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2011-12-09' } })
    expect(screen.getByRole('alert')).toBeVisible()
    expect(fetcher.mock.calls.length).toBe(before)
  })
  it('requests only the selected study and model', async () => {
    const fetcher = open('/forecasting', u => u.pathname.endsWith('/evaluations') ?
      { ...noRows, items: [{ study: 'example', model: 'MA28', n: 2, mae: 0, wape: 0, rmse: 0, bias: 0 }] } : noRows)
    expect(await screen.findByText(/No stored predictions/)).toBeVisible()
    expect(fetcher.mock.calls.some(([p]) => p.includes('study=example&model=MA28&include_actual=true'))).toBe(true)
  })
})

describe('quality gates', () => {
  it.each(['/', '/products', '/sales', '/forecasting', '/inventory', '/planner'])(
    'provides a main heading and named controls on %s', async path => {
      open(path, u => u.pathname.endsWith('/analytics/sales') ?
        { snapshot: 'demo', series: [], products: 0, observations: 0, units: null } : noRows)
      await screen.findByRole('heading', { level: 1 })
      await waitFor(() => expect(screen.queryByText(/Loading snapshot/)).toBeNull())
      expect(screen.getByRole('main')).toHaveFocus()
      expect(screen.queryByRole('alert')).toBeNull()
      for (const control of document.querySelectorAll('button, input, select, a, table')) {
        expect(control).toHaveAccessibleName()
      }
    })
  it('rejects malformed catalog pages and recovers', async () => {
    let bad = true
    open('/products', () => bad ? { ...noRows, items: null } : noRows)
    expect(await screen.findByRole('alert')).toHaveTextContent('Unexpected API response')
    bad = false
    await userEvent.click(screen.getByText('Try again'))
    expect(await screen.findByText(/No products/)).toBeVisible()
  })
  it('renders an API error as text', async () => {
    open('/products', () => Response.json({ code: 'error', message: '<b>offline</b>' }, { status: 503 }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('<b>offline</b>')
    expect(alert.querySelector('b')).toBeNull()
  })
  it('aborts in-flight guidance when stock changes', async () => {
    let pending: AbortSignal | undefined
    open('/planner', (_, init) => new Promise(resolve => {
      pending = init?.signal ?? undefined
      pending?.addEventListener('abort', () => resolve({ snapshot: 'demo' }))
    }))
    const input = await screen.findByLabelText('Stock on hand')
    await userEvent.type(input, '3')
    await userEvent.click(screen.getByRole('button', { name: /Calculate/ }))
    await waitFor(() => expect(pending?.aborted).toBe(false))
    await userEvent.type(input, '0')
    await waitFor(() => expect(pending?.aborted).toBe(true))
    expect(screen.queryByText('Replenishment suggested')).toBeNull()
    expect(screen.getByRole('button', { name: /Calculate/ })).toBeEnabled()
  })
  it('rejects guidance that echoes a different inventory position input', async () => {
    open('/planner', (_, init) => ({
      ...JSON.parse(String(init?.body)), snapshot: 'demo', simulated: true, model: 'MA28',
      purchase_order: false, assumptions: [], recommended_order_quantity: 1, inventory_on_hand: 8
    }))
    await userEvent.type(await screen.findByLabelText('Stock on hand'), '4')
    await userEvent.click(screen.getByRole('button', { name: /Calculate/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Unexpected API response')
  })
})

it('mounts the accessible sales table only while expanded', async ({ onTestFinished }) => {
  const bounds = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect')
    .mockReturnValue(new DOMRect(0, 0, 500, 250))
  onTestFinished(() => { bounds.mockRestore() })
  const fetcher = open('/sales', () => ({
    snapshot: 'demo', products: 1, observations: 1, units: 12,
    series: [{ start: '2011-09-15', end: '2011-09-15', units: 12, observed_days: 1 }]
  }))
  const toggle = await screen.findByText('View recorded values')
  const count = fetcher.mock.calls.length
  expect(document.querySelector('table')).toBeNull()
  await userEvent.click(toggle)
  const table = await screen.findByRole('table', { name: 'Gross bookings by interval' })
  expect(within(table).getByRole('cell', { name: '12' })).toBeVisible()
  await userEvent.click(toggle)
  await waitFor(() => expect(document.querySelector('table')).toBeNull())
  expect(fetcher.mock.calls.length).toBe(count)
})

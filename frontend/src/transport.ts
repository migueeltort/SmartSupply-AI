export type Product = { product_id: string; first_seen: string; abc: string | null; snapshot: string }
export type Sale = { day: string; units: number; price: string | null; partial_day: boolean }
export type Bucket = { start: string; end: string; units: number; observed_days: number }
export type Analytics = { products: number; units: number | null; observations: number; includes_partial_day: boolean; series: Bucket[] }
export type Forecast = { model: string; study: string; origin: string; target_start: string; target_end: string; predicted: number; actual_units: number }
export type Evaluation = { study: string; model: string; n: number; volume: number; mae: number; rmse: number; bias: number; wape: number | null }
export type Models = { snapshot: string; reference: string; models: string[] }
export type Scenario = { scenario: string; parameters: Record<string, number>; version: string }
export const policies = ['Fixed', 'LastWeek', 'MA28', 'Buffered', 'CostRatio'] as const
export type Policy = typeof policies[number]
export type Simulation = {
  simulation_id: string; policy: Policy; scenario: string; efficient: boolean; weeks: number
  metrics: {
    fill_rate: number | null; mean_stock: number; shortage_weeks: number | null; requested: number;
    served: number; lost: number; total_cost: number; orders: number | null; received: number | null; cycle_service: number | null
  }
}
export type Inputs = {
  product_id: string; observation_date: string; inventory_on_hand: number; inventory_on_order: number;
  policy: Policy; forecast_horizon: 7; lead_time: number; review_period: 1; service_level: number;
  holding_cost: number; ordering_cost: number; shortage_cost: number; unit_purchase_cost: number; pack: number
}
export type Advice = Inputs & {
  snapshot: string; model: string; forecast_units: number; inventory_position: number; safety_stock: number;
  order_up_to: number | null; arrival_date: string | null; recommended_order_quantity: number; fallback: boolean;
  weekly_order_basis: number; protection_forecast: number; assumptions: string[]; error_blocks: number;
  buffer_quantile: number | null; protocol: string; simulated: true; purchase_order: false
}
export type Page<T> = { snapshot: string; limit: number; offset: number; items: T[]; has_more: boolean }
export type Params = Record<string, string | number | boolean | undefined>
export const first = '2010-12-01', last = '2011-12-08', partial = '2011-12-09'
export const origins = ['2011-09-15', '2011-09-22', '2011-09-29', '2011-10-06', '2011-10-13', '2011-10-20', '2011-10-27', '2011-11-03']
export const skuPattern = /^[a-zA-Z0-9_-]{1,32}$/
export const skuPath = (sku: string) => '/products/' + encodeURIComponent(sku)
export function url(path: string, params: Params = {}) {
  const query = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== '') query.set(k, String(v))
  return '/api/v1' + path + (query.size ? '?' + query.toString() : '')
}

export async function request<T>(path: string, signal?: AbortSignal, body?: Inputs, snapshot?: string): Promise<T> {
  const timeout = typeof AbortSignal.timeout === 'function' ? AbortSignal.timeout(35000) : undefined
  const response = await fetch(path, {
    signal: signal && timeout && typeof AbortSignal.any === 'function' ? AbortSignal.any([signal, timeout]) : signal ?? timeout,
    cache: 'no-store',
    ...(body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  })
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    const message = data?.code && typeof data.message === 'string' ? data.message : 'Check the local API and database connection.'
    throw new Error(message + (typeof data?.request_id === 'string' ? ' · Request ' + data.request_id.slice(0, 8) : ''))
  }
  if (snapshot && data.snapshot !== snapshot) throw new Error('Snapshot changed. Refresh the workspace.')
  const endpoint = path.split('?')[0]
  const invalid = () => { throw new Error('Unexpected API response. Check the release and retry.') }
  if (typeof data !== 'object' || Array.isArray(data)) invalid()
  if (endpoint === '/ready' && data.status !== 'ready') invalid()
  if (endpoint === '/api/v1/models' &&
    (!['demo', 'uci-v2'].includes(data.snapshot) || typeof data.reference !== 'string' ||
      !Array.isArray(data.models) || !data.models.every((m: unknown) => typeof m === 'string'))) invalid()
  if (/^\/api\/v1\/(products|products\/[^/]+\/(sales|forecasts)|models\/evaluations|inventory\/(scenarios|simulations))$/.test(endpoint) &&
    (!Array.isArray(data.items) || typeof data.has_more !== 'boolean' || (snapshot && !data.snapshot))) invalid()
  if (endpoint.endsWith('/analytics/sales') &&
    (!Number.isInteger(data.observations) || !Number.isInteger(data.products) ||
      (path.includes('bucket=') && !Array.isArray(data.series)))) invalid()
  if (body && (data.snapshot !== snapshot || data.product_id !== body.product_id ||
    data.observation_date !== body.observation_date || data.policy !== body.policy ||
    data.purchase_order !== false || data.simulated !== true || data.model !== 'MA28' ||
    Object.entries(body).some(([field, value]) => data[field] !== value) ||
    !Number.isSafeInteger(data.recommended_order_quantity) || data.recommended_order_quantity < 0 ||
    !Array.isArray(data.assumptions))) invalid()
  return data as T
}

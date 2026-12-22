import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { ArrowRight, ClipboardList, ShieldCheck } from 'lucide-react'
import { type Advice, type Inputs, type Policy, origins, policies, request, skuPattern, url, useRelease } from './api'
import { date, Heading, number, Panel, pct } from './ui'

function Result({ advice: r }: { advice: Advice }) {
  const values = [
    ['Product', r.product_id], ['Observation', date(r.observation_date)], ['Estimated arrival', r.arrival_date ? date(r.arrival_date) : 'No order'],
    [r.model + ' · 7 days', number(r.forecast_units, 2)], ['Weekly order basis', number(r.weekly_order_basis, 2)],
    ['Position', number(r.inventory_position)], ['Safety stock', number(r.safety_stock)],
    ['Order-up-to level', r.order_up_to === null ? 'Fixed quantity' : number(r.order_up_to)],
    ['Closed error blocks', number(r.error_blocks)], ['Buffer quantile', pct(r.buffer_quantile, 100)]
  ]
  return <div aria-live="polite">
    <div className="recommendation">
      <small>{r.policy} · recommended quantity</small>
      <strong>{number(r.recommended_order_quantity)} <span>units</span></strong>
      <span>
        {r.recommended_order_quantity > 0 ? 'Replenishment suggested' : 'No replenishment suggested'}
      </span>
    </div>
    {r.inventory_on_hand === 0 && <p role="alert" className="notice">No stock on hand at this review.</p>}
    {r.fallback && <p className="notice">Limited error history. A conservative buffer was used.</p>}
    <dl>{values.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    <details>
      <summary>Assumptions and protocol</summary>
      {r.assumptions.map(a => <p key={a}>{a}</p>)}
      <code>{r.protocol}</code>
    </details>
  </div>
}

export default function Planner() {
  const { snapshot } = useRelease()
  const [params] = useSearchParams()
  const demo = snapshot === 'demo'
  const [lead, setLead] = useState(1)
  const [problem, setProblem] = useState('')
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])
  const calculate = useMutation({
    mutationFn: ({ body, signal }: { body: Inputs; signal: AbortSignal }) =>
      request<Advice>(url('/inventory/recommendations'), signal, body, snapshot)
  })
  const invalidate = () => { pending.current?.abort(); setProblem(''); calculate.reset() }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const num = (key: string) => Number(f.get(key))
    const sku = String(f.get('product_id'))
    const observation_date = String(f.get('observation_date'))
    const policy = String(f.get('policy')) as Policy
    if (!skuPattern.test(sku)) return setProblem('Use the exact product ID, including letter case.')
    if (!origins.includes(observation_date)) return setProblem('Choose a supported Thursday close.')
    const service = num('service_level')
    if (service <= 0 || service >= 1) return setProblem('Enter a service level strictly between 0 and 1.')
    setProblem('')
    pending.current?.abort()
    pending.current = new AbortController()
    const body: Inputs = {
      product_id: sku,
      observation_date,
      policy,
      inventory_on_hand: num('inventory_on_hand'),
      inventory_on_order: num('inventory_on_order'),
      forecast_horizon: 7,
      review_period: 1,
      lead_time: lead,
      pack: num('pack'),
      service_level: service,
      holding_cost: num('holding_cost'),
      shortage_cost: num('shortage_cost'),
      ordering_cost: num('ordering_cost'),
      unit_purchase_cost: num('unit_purchase_cost')
    }
    calculate.mutate({ body, signal: pending.current.signal })
  }
  return <>
    <Heading
      title="Replenishment planner"
      sub="Enter a simulated position after receipts. Advice is informational and never creates a purchase order." />
    <div className="pair planner">
      <Panel title="Review inputs" sub="Seven-day forecast · weekly review">
        <form onSubmit={submit} onChange={invalidate}>
          <div className="fields">
            <label>Product ID<input required name="product_id" maxLength={32} defaultValue={params.get('sku') ?? (demo ? '10001' : '85123A')} /></label>
            <label>Observation date<select name="observation_date">{origins.map(d => <option key={d} value={d}>{date(d)}</option>)}</select></label>
            <label>Stock on hand<input required name="inventory_on_hand" type="number" min="0" max="100000000" placeholder="Units" /></label>
            <label>Stock on order<input
              key={lead}
              required
              name="inventory_on_order"
              type="number"
              readOnly={lead === 1}
              min="0"
              max="100000000"
              defaultValue="0" /></label>
            <label>Policy<select name="policy" defaultValue="Buffered">{policies.map(p => <option key={p}>{p}</option>)}</select></label>
            <label>Lead time<select value={lead} onChange={e => setLead(Number(e.target.value))}>
              {[1, 2, 3].map(v => <option key={v} value={v}>{v} week{v > 1 ? 's' : ''}</option>)}
            </select></label>
            <label>Pack size<input name="pack" type="number" required min="1" max="10000" defaultValue="1" /></label>
            <label>Service level (0–1)<input name="service_level" type="number" required min="0" max="1" step="any" defaultValue="0.9" /></label>
          </div>
          {lead === 1 && <p>At one week, all previous orders are already due. Include receipts in stock on hand.</p>}
          <h3>Simulated costs (CU)</h3>
          <div className="fields">
            {([['holding_cost', 'Per unit-week', .2], ['shortage_cost', 'Per lost unit', 2], ['ordering_cost', 'Per order', 5], ['unit_purchase_cost', 'Per unit purchased', 0]] as const).map(([field, label, value], i) =>
              <label key={field}>
                {label}
                <input
                  required
                  type="number"
                  min={i < 2 ? .000001 : 0}
                  max="1000000"
                  step="any"
                  defaultValue={value}
                  name={field} />
              </label>)}
          </div>
          {(problem || calculate.error) && <p role="alert">{problem || calculate.error?.message}</p>}
          <button className="primary" disabled={calculate.isPending}>
            {calculate.isPending ? 'Calculating…' : 'Calculate recommendation'}
            <ArrowRight size={17} />
          </button>
        </form>
      </Panel>
      <Panel title="Order guidance" action={<ShieldCheck size={20} color="#39d9ad" />}>
        <div aria-live="polite" aria-atomic="true">
          {calculate.data ? <Result advice={calculate.data} /> : <div className="state">
            <ClipboardList size={34} />
            {calculate.isPending ? 'Calculating…' : 'Enter your stock position to review the suggested quantity.'}
          </div>}
        </div>
      </Panel>
    </div>
  </>
}

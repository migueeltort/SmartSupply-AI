import { useState } from 'react'
import { Box, CalendarDays, ChartNoAxesCombined, Cpu, Layers3 } from 'lucide-react'
import { type Analytics, type Evaluation, type Simulation, first, last, partial, useData, useStudy, useRelease } from './api'
import { SalesChart, ServiceRing } from './charts'
import { date, Empty, Heading, Metric, More, number, Panel, pct, Table, Tabs, Wait } from './ui'

export function Scores({ rows }: { rows: Evaluation[] }) {
  const { reference } = useRelease()
  if (!rows.length) return <Empty>No matching evaluations.</Empty>
  return <Table title="Study metrics" labels={['Model', 'MAE', 'RMSE', 'WAPE', 'Bias', 'Cases']}>
    {rows.map(r => <tr key={r.model} className={r.model === reference ? 'highlight' : ''}>
      <td>{r.model}{r.model === reference && <span className="badge">Reference</span>}</td>
      <td>{number(r.mae, 2)}</td>
      <td>{number(r.rmse, 2)}</td>
      <td>{pct(r.wape)}</td>
      <td>{number(r.bias, 2)}</td>
      <td>{number(r.n)}</td>
    </tr>)}
  </Table>
}

export default function Overview() {
  const { snapshot, reference } = useRelease()
  const demo = snapshot === 'demo'
  const [period, setPeriod] = useState('Weekly')
  const [policy, setPolicy] = useState('Buffered')
  const sales = useData<Analytics>('/analytics/sales', { start: first, end: last, bucket: period.toLowerCase() })
  const full = useData<Analytics>('/analytics/sales', { end: partial })
  const scores = useStudy<Evaluation>('/models/evaluations')
  const sims = useStudy<Simulation>('/inventory/simulations', { scenario: 'base' })
  const selected = sims.data?.find(row => row.policy === policy)
  const final = scores.data?.filter(s => s.study === (demo ? 'example' : 'final'))
  const benchmark = final?.find(s => s.model === reference)
  return <>
    <Heading title="Overview" sub="Catalog activity, forecast performance and simulated service.">
      <span className="stamp"><CalendarDays size={16} /> {date(first)} – {date(last)}</span>
    </Heading>
    {full.data && scores.data ? <div className="metrics">
      <Metric icon={Box} label="Products" value={number(full.data.products)} note="Entire catalog" tone="blue" />
      <Metric
        icon={Layers3}
        label="Gross units"
        value={number(full.data.units)}
        note={demo ? 'Synthetic bookings' : 'Includes partial Dec 9'} />
      <Metric
        icon={ChartNoAxesCombined}
        label="Forecasts"
        value={number(scores.data.reduce((n, r) => n + r.n, 0))}
        note="Across all study runs"
        tone="purple" />
      <Metric
        icon={Cpu}
        label="Reference model"
        value={reference}
        note={(demo ? 'Example' : 'Final') + ' MAE · ' + number(benchmark?.mae, 2) + ' units'}
        tone="amber" />
    </div> : <Wait queries={[full, scores]} />}
    <div className="overview">
      <Panel
        title="Sales volume"
        sub="Gross bookings · units through Dec 8"
        action={<Tabs values={['Daily', 'Weekly']} current={period} change={setPeriod} />}>
        {sales.data ? <SalesChart points={sales.data.series} /> : <Wait queries={[sales]} />}
      </Panel>
      <Panel
        title="Inventory service"
        sub="Simulated · base scenario"
        action={
          <select aria-label="Inventory policy" value={policy} onChange={e => setPolicy(e.target.value)}>
            {sims.data?.map(s => <option key={s.policy}>{s.policy}</option>)}
          </select>}>
        {!sims.data ? <Wait queries={[sims]} /> : selected ? <ServiceRing row={selected} /> : <Empty>No simulation available.</Empty>}
      </Panel>
    </div>
    <Panel
      title="Forecast performance"
      sub={(demo ? 'Synthetic example' : 'Final evaluation · Nov 11 – Dec 8, 2011') + ' · 7-day horizon'}
      action={<More to="/forecasting">Explore forecasts</More>}>
      {final ? <Scores rows={final} /> : <Wait queries={[scores]} />}
    </Panel>
  </>
}

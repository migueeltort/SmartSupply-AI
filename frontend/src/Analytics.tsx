import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Boxes, CalendarDays, Layers3, Rows3 } from 'lucide-react'
import { type Analytics, type Evaluation, type Forecast, first, last, partial, skuPath, skuPattern, useData, useStudy, useRelease } from './api'
import { ForecastChart, SalesChart } from './charts'
import { date, Empty, Heading, Lookup, Metric, number, Panel, Table, Tabs, Wait } from './ui'
import { Scores } from './Overview'

export function Sales() {
  const [params, setParams] = useSearchParams()
  const sku = params.get('sku') ?? ''
  const [start, setStart] = useState(first)
  const [end, setEnd] = useState(last)
  const [bucket, setBucket] = useState('Weekly')
  const valid = !!start && !!end && start >= first && end <= partial && start <= end && (!sku || skuPattern.test(sku))
  const sales = useData<Analytics>('/analytics/sales', { product_id: sku, start, end, bucket: bucket.toLowerCase() }, valid)
  const d = sales.data
  return <>
    <Heading
      title="Sales analytics"
      sub="Recorded gross bookings may include later reversals. Stock availability is unknown." />
    <div className="controls">
      <Lookup key={sku} optional initial={sku} submit={v => setParams(v ? { sku: v } : {})} />
      <label>From<input type="date" min={first} max={end || partial} value={start} onChange={e => setStart(e.target.value)} /></label>
      <label>Through<input type="date" min={start || first} max={partial} value={end} onChange={e => setEnd(e.target.value)} /></label>
      <button onClick={() => { setStart(first); setEnd(last); setParams({}) }}>Reset period &amp; product</button>
    </div>
    {!valid ? <p role="alert">Check the product ID and date order within the dataset.</p> : !d ? <Wait queries={[sales]} /> : <>
      {d.includes_partial_day && <p className="notice">December 9 is a partial trading day.</p>}
      <div className="metrics">
        <Metric label="Gross units" value={number(d.units)} icon={Layers3} note="Recorded sales" />
        <Metric label="Active products" value={number(d.products)} icon={Boxes} tone="blue" note="With observations" />
        <Metric label="Observations" value={number(d.observations)} icon={Rows3} tone="purple" note="Product-days" />
        <Metric
          label="Recorded days"
          value={number(d.series.reduce((a, b) => a + b.observed_days, 0))}
          icon={CalendarDays}
          tone="amber"
          note="Within selected dates" />
      </div>
      <Panel
        title={sku ? 'Product ' + sku : 'All products'}
        sub="Gross units · intervals without records are omitted"
        action={<Tabs current={bucket} change={setBucket} values={['Daily', 'Weekly']} />}>
        <SalesChart points={d.series} />
      </Panel>
      <p>Weekly intervals start on the selected date. The last interval may be shorter. Missing records do not establish zero demand.</p>
    </>}
  </>
}

const studies: Record<string, string> = {
  baselines: 'Validation · Baselines',
  ml: 'Validation · Supervised',
  evaluation: 'Validation · Selection',
  final: 'Final evaluation',
  example: 'Synthetic example'
}
export function Forecasting() {
  const { snapshot, reference } = useRelease()
  const [params, setParams] = useSearchParams()
  const sku = params.get('sku') ?? (snapshot === 'demo' ? '10001' : '85123A')
  const [study, setStudy] = useState(snapshot === 'demo' ? 'example' : 'final')
  const [model, setModel] = useState(reference)
  const evaluations = useStudy<Evaluation>('/models/evaluations')
  const scores = evaluations.data?.filter(e => e.study === study) ?? []
  const valid = skuPattern.test(sku)
  const forecasts = useStudy<Forecast>(skuPath(sku) + '/forecasts', { study, model, include_actual: true }, valid)
  return <>
    <Heading
      title="Forecasting"
      sub="Compare stored estimates with recorded units over the following seven calendar days." />
    <div className="controls">
      <Lookup initial={sku} key={sku} submit={value => setParams({ sku: value })} />
      <label>Study<select value={study} onChange={e => { setStudy(e.target.value); setModel(reference) }}>
        {[...new Set(evaluations.data?.map(r => r.study))].map(s => <option key={s} value={s}>{studies[s] ?? s}</option>)}
      </select></label>
      <label>Model<select value={model} onChange={e => setModel(e.target.value)}>
        {scores.map(r => <option key={r.model}>{r.model}</option>)}
      </select></label>
    </div>
    <Panel
      title={'Product ' + sku + ' · ' + model}
      sub={(studies[study] ?? study) + ' · gross units by target week ending'}>
      {!valid ? <Empty>Invalid product ID.</Empty> : !forecasts.data ? <Wait queries={[forecasts]} /> : forecasts.data.length ? <>
        <ForecastChart rows={forecasts.data} />
        <Table title="Weekly outcomes" labels={['Origin', 'Target start', 'Target end', 'Forecast', 'Recorded']}>
          {forecasts.data.map(r => <tr key={r.origin}>
            <td>{date(r.origin)}</td>
            <td>{date(r.target_start)}</td>
            <td>{date(r.target_end)}</td>
            <td>{number(r.predicted, 2)}</td>
            <td>{number(r.actual_units)}</td>
          </tr>)}
        </Table>
      </> : <Empty>No stored predictions for this product and study.</Empty>}
    </Panel>
    <Panel
      title="All-product comparison"
      sub={(studies[study] ?? study) + ' · errors in units except WAPE (%) · positive bias means overforecasting'}>
      {!evaluations.data ? <Wait queries={[evaluations]} /> : <Scores rows={scores} />}
    </Panel>
    {snapshot === 'uci-v2' && <p className="notice">MA28 remains the reference. Hybrid lowered validation MAE but missed the frozen acceptance criteria on the four final weeks. The final panel was reserved for evaluation.</p>}
  </>
}

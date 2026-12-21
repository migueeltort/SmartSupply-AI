import { useState } from 'react'
import { Archive, CircleDollarSign, PackageCheck, TriangleAlert } from 'lucide-react'
import { type Scenario, type Simulation, useStudy } from './api'
import { Comparison } from './charts'
import { Empty, Heading, Metric, number, Panel, pct, Table, Wait } from './ui'

function Parameters({ scenario }: { scenario: Scenario }) {
  const p = scenario.parameters
  return <div className="params">
    <span>Lead <b>{p.lead_time} wk</b></span>
    <span>Initial cover <b>{p.initial_weeks} wk</b></span>
    <span>Pack <b>{p.pack}</b></span>
    <span>Service target <b>{pct(p.service_level, 100)}</b></span>
    <span>Holding <b>{number(p.holding_cost, 2)} CU</b></span>
    <span>Shortage <b>{number(p.shortage_cost, 2)} CU</b></span>
    <span>Per order <b>{number(p.ordering_cost, 2)} CU</b></span>
  </div>
}

export default function Inventory() {
  const [scenario, setScenario] = useState('base')
  const [policy, setPolicy] = useState('Buffered')
  const scenarios = useStudy<Scenario>('/inventory/scenarios')
  const sims = useStudy<Simulation>('/inventory/simulations')
  const all = sims.data ?? []
  const config = scenarios.data?.find(s => s.scenario === scenario)
  const rows = sims.data?.filter(s => s.scenario === scenario) ?? []
  const sensitivity = sims.data?.filter(s => s.policy === policy) ?? []
  const current = rows.find(r => r.policy === policy)
  const m = current?.metrics
  return <>
    <Heading
      title="Inventory simulator"
      sub="Compare historical replays using hypothetical stock and costs in simulated currency units (CU)." />
    {(!scenarios.data || !sims.data) ? <Wait queries={[scenarios, sims]} /> : <>
      <div className="controls">
        <label>Scenario<select
          value={scenario}
          onChange={e => {
            setScenario(e.target.value)
            const match = all.find(s => s.scenario === e.target.value)
            if (match && !all.some(s => s.scenario === e.target.value && s.policy === policy)) setPolicy(match.policy)
          }}>
          {scenarios.data.map(s => <option key={s.scenario}>{s.scenario}</option>)}
        </select></label>
        <label>Policy<select value={policy} onChange={e => setPolicy(e.target.value)}>
          {rows.map(s => <option key={s.policy}>{s.policy}</option>)}
        </select></label>
        <span className="badge">Simulated · {current?.weeks} weeks</span>
      </div>
      {config && <Parameters scenario={config} />}
      {m ? <>
        <div className="metrics">
          <Metric
            label="Simulated cost"
            value={number(m.total_cost, 2)}
            icon={CircleDollarSign}
            note="Total CU"
            tone="blue" />
          <Metric
            label="Fill rate"
            value={pct(m.fill_rate, 100)}
            icon={PackageCheck}
            note={number(m.served) + ' units served'} />
          <Metric
            label="Mean stock"
            value={number(m.mean_stock, 2)}
            icon={Archive}
            note="Closing units per case"
            tone="purple" />
          <Metric
            label="Stockouts"
            value={number(m.shortage_weeks)}
            icon={TriangleAlert}
            note="Product-weeks with shortage"
            tone="amber" />
        </div>
        <div className="pair">
          <Panel title="Cost vs. service" sub={'Fill rate vs. simulated cost · ' + policy + ' in green'}>
            <Comparison rows={rows} by="policy" selected={policy} />
          </Panel>
          <Panel title="Scenario sensitivity" sub={policy + ' · total cost in CU'}>
            <Comparison rows={sensitivity} by="scenario" selected={scenario} />
          </Panel>
        </div>
        <Panel title="Policy comparison" sub={scenario + ' · select a policy to inspect its outcomes'}>
          <Table
            title="Simulated policies"
            labels={['Policy', 'Total CU', 'Fill rate', 'Mean units', 'Shortage weeks', 'Orders', 'Received units']}>
            {rows.map(r => <tr key={r.policy} className={r.policy === policy ? 'highlight' : ''}>
              <td><button className="text-button" onClick={() => setPolicy(r.policy)}>{r.policy}</button></td>
              <td>{number(r.metrics.total_cost, 2)}</td>
              <td>{pct(r.metrics.fill_rate, 100)}</td>
              <td>{number(r.metrics.mean_stock, 2)}</td>
              <td>{number(r.metrics.shortage_weeks)}</td>
              <td>{number(r.metrics.orders)}</td>
              <td>{number(r.metrics.received)}</td>
            </tr>)}
          </Table>
        </Panel>
        <details className="values">
          <summary>Compare {policy} across scenarios</summary>
          <Table title="Sensitivity" labels={['Scenario', 'Total CU', 'Fill rate', 'Lost units']}>
            {sensitivity.map(r => <tr key={r.scenario}>
              <td>{r.scenario}</td>
              <td>{number(r.metrics.total_cost, 2)}</td>
              <td>{pct(r.metrics.fill_rate, 100)}</td>
              <td>{number(r.metrics.lost)}</td>
            </tr>)}
          </Table>
        </details>
      </> : <Empty>No simulation for this selection.</Empty>}
    </>}
  </>
}

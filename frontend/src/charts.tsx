import { useId, useState } from 'react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line,
  Pie, PieChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis
} from 'recharts'
import type { Bucket, Forecast, Simulation } from './api'
import { date, Empty, number, pct, Table } from './ui'

const mint = '#37ddae', blue = '#74a4ff', amber = '#ffbb72'
const axis = { axisLine: false, tickLine: false, tick: { fill: '#a2b0c5', fontSize: 12 }, tickMargin: 10 }
const grid = <CartesianGrid stroke="#2a3546" vertical={false} strokeDasharray="3 4" />
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })
const tick = (v: number) => compact.format(v)
const day = (v: string) => date(v).split(',')[0]
const tip = {
  contentStyle: { background: '#172337', border: '1px solid #39475d', borderRadius: 9, fontSize: 13 },
  itemStyle: { color: '#e4eef9' },
  cursor: { stroke: '#7a91b0', fill: '#ffffff08' }
}

export function SalesChart({ points }: { points: Bucket[] }) {
  const [expanded, setExpanded] = useState(false)
  const gradient = useId().replaceAll(':', '')
  if (!points.length) return <Empty>No recorded sales in this period.</Empty>
  return <>
    <div className="chart" aria-label="Gross units by period">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart accessibilityLayer data={points} margin={{ top: 12, right: 18, bottom: 9, left: 1 }}>
          <defs>
            <linearGradient id={gradient} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor={mint} stopOpacity={.36} />
              <stop offset="100%" stopColor={mint} stopOpacity={.01} />
            </linearGradient>
          </defs>
          {grid}
          <XAxis {...axis} dataKey="start" minTickGap={30} tickFormatter={day} />
          <YAxis {...axis} tickFormatter={tick} width={52} />
          <Tooltip
            {...tip}
            labelFormatter={v => {
              const p = points.find(p => p.start === v)
              return p ? date(p.start) + (p.end === p.start ? '' : ' – ' + date(p.end)) + ' · ' + p.observed_days + 'd recorded' : ''
            }}
            formatter={v => [number(Number(v)) + ' units', 'Gross bookings']} />
          <Area
            dataKey="units"
            name="Gross units"
            type="linear"
            stroke={mint}
            strokeWidth={2.25}
            fill={'url(#' + gradient + ')'}
            dot={points.length === 1}
            activeDot={{ fill: mint, stroke: '#101927', strokeWidth: 3, r: 6 }}
            isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
    <details className="values" onToggle={e => setExpanded(e.currentTarget.open)}>
      <summary>View recorded values</summary>
      {expanded && <Table title="Gross bookings by interval" labels={['Period start', 'Period end', 'Days recorded', 'Units']}>
        {points.map(p => <tr key={p.start}>
          <td>{date(p.start)}</td>
          <td>{date(p.end)}</td>
          <td>{p.observed_days}</td>
          <td>{number(p.units)}</td>
        </tr>)}
      </Table>}
    </details>
  </>
}

export function ServiceRing({ row }: { row: Simulation }) {
  const { served, lost, fill_rate } = row.metrics
  if (fill_rate === null) return <Empty>No requested units.</Empty>
  const data = [{ name: 'Served', value: served }, { name: 'Lost', value: lost }]
  return <>
    <div className="ring">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            startAngle={90}
            endAngle={-270}
            innerRadius="74%"
            outerRadius="96%"
            strokeWidth={0}
            paddingAngle={2}
            cornerRadius={4}
            isAnimationActive={false}>
            <Cell fill={mint} />
            <Cell fill={amber} />
          </Pie>
          <Tooltip {...tip} wrapperStyle={{ zIndex: 2 }} formatter={v => number(Number(v)) + ' units'} />
        </PieChart>
      </ResponsiveContainer>
      <div><strong>{pct(fill_rate, 100)}</strong><small>Fill rate</small></div>
    </div>
    <div className="split">
      {data.map(d => <div key={d.name}><small><i className="dot" />{d.name} units</small><b>{number(d.value)}</b></div>)}
    </div>
  </>
}

export function ForecastChart({ rows }: { rows: Forecast[] }) {
  return <div className="chart large">
    <ResponsiveContainer width="100%" height="100%">
      <ComposedChart accessibilityLayer data={rows} margin={{ top: 16, right: 22, bottom: 10, left: 0 }}>
        {grid}
        <XAxis {...axis} dataKey="target_end" tickFormatter={day} minTickGap={20} />
        <YAxis {...axis} tickFormatter={tick} />
        <Tooltip
          {...tip}
          labelFormatter={v => 'Week ending ' + date(String(v))}
          formatter={v => number(Number(v), 2) + ' units'} />
        <Legend verticalAlign="top" height={40} />
        <Bar
          name="Recorded units"
          dataKey="actual_units"
          fill={blue}
          maxBarSize={60}
          radius={[5, 5, 0, 0]}
          isAnimationActive={false} />
        <Line
          name="Forecast units"
          dataKey="predicted"
          stroke={mint}
          strokeWidth={3}
          dot={{ fill: mint, r: 4 }}
          isAnimationActive={false} />
      </ComposedChart>
    </ResponsiveContainer>
  </div>
}

export function Comparison({ rows, by, selected }: { rows: Simulation[]; by: 'policy' | 'scenario'; selected: string }) {
  const values = rows.map(r => ({
    name: r[by],
    cost: r.metrics.total_cost,
    fill: r.metrics.fill_rate === null ? null : 100 * r.metrics.fill_rate
  }))
  return <div className="chart">
    <ResponsiveContainer width="100%" height="100%">
      {by === 'scenario' ? <BarChart accessibilityLayer data={values} layout="vertical" margin={{ left: 10, bottom: 8, right: 28 }}>
        <CartesianGrid stroke="#2a3546" horizontal={false} />
        <XAxis {...axis} type="number" tickFormatter={tick} />
        <YAxis {...axis} type="category" dataKey="name" width={86} interval={0} />
        <Tooltip {...tip} formatter={v => [number(Number(v), 2), 'Cost (sim. CU)']} />
        <Bar dataKey="cost" isAnimationActive={false} radius={[0, 5, 5, 0]} maxBarSize={14}>
          {values.map(p => <Cell key={p.name} fill={p.name === selected ? mint : blue} />)}
        </Bar>
      </BarChart> :
        <ScatterChart accessibilityLayer margin={{ left: 0, top: 15, bottom: 15, right: 35 }}>
          {grid}
          <XAxis
            {...axis}
            type="number"
            dataKey="cost"
            domain={['auto', 'auto']}
            tickFormatter={tick}
            name="Simulated cost"
            unit=" CU" />
          <YAxis {...axis} type="number" dataKey="fill" domain={[0, 100]} name="Fill rate" unit="%" />
          <Tooltip
            {...tip}
            content={({ active, payload }) => {
              const p = payload?.[0]?.payload
              return active && p ? <div className="tooltip">{p.name} · {number(p.cost, 2)} CU · {pct(p.fill)}</div> : null
            }} />
          <Scatter data={values.filter(p => p.fill !== null)} isAnimationActive={false}>
            {values.filter(p => p.fill !== null).map(p => <Cell key={p.name} fill={p.name === selected ? mint : blue} />)}
          </Scatter>
        </ScatterChart>}
    </ResponsiveContainer>
  </div>
}

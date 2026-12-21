import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, ChevronRight } from 'lucide-react'
import { type Forecast, type Page, type Product, type Sale, skuPath, skuPattern, useData } from './api'
import { date, Empty, Heading, Lookup, More, number, Pager, Panel, Table, Wait } from './ui'

export function Catalog() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const abc = params.get('abc') ?? ''
  const offset = Number(params.get('offset') ?? 0)
  const products = useData<Page<Product>>('/products', { abc, limit: 12, offset })
  return <>
    <Heading title="Product explorer" sub="Browse historical cohorts or find an exact, case-sensitive product ID." />
    <Panel title="Product catalog" sub="ABC by historical units at Sep 15, 2011">
      <div className="controls">
        <Lookup submit={sku => navigate(skuPath(sku))} />
        <select
          aria-label="ABC category"
          value={abc}
          onChange={e => setParams(e.target.value ? { abc: e.target.value } : {})}>
          <option value="">All categories</option>
          {['A', 'B', 'C', 'entrant'].map(v => <option key={v} value={v}>{v === 'entrant' ? 'Entrant' : 'Class ' + v}</option>)}
        </select>
      </div>
      {!products.data ? <Wait queries={[products]} /> : <>
        <Table title="Catalog" labels={['Product ID', 'ABC cohort', 'First recorded', 'Details']}>
          {products.data.items.map(p => <tr key={p.product_id}>
            <td><Link to={skuPath(p.product_id)}>{p.product_id}</Link></td>
            <td><span className={'tag ' + p.abc}>{p.abc ?? 'Unclassified'}</span></td>
            <td>{date(p.first_seen)}</td>
            <td>
              <Link className="more" to={skuPath(p.product_id)} aria-label={'Inspect ' + p.product_id}>Open <ChevronRight size={16} /></Link>
            </td>
          </tr>)}
        </Table>
        {!products.data.items.length && <Empty>No products in this cohort.</Empty>}
        <Pager
          {...products.data}
          count={products.data.items.length}
          more={products.data.has_more}
          change={n => setParams({ abc, offset: String(n) })} />
      </>}
    </Panel>
  </>
}

function History({ sku }: { sku: string }) {
  const [salesOffset, setSales] = useState(0)
  const [forecastOffset, setForecast] = useState(0)
  const sales = useData<Page<Sale>>(skuPath(sku) + '/sales', { limit: 8, offset: salesOffset })
  const forecasts = useData<Page<Forecast>>(skuPath(sku) + '/forecasts', { limit: 8, offset: forecastOffset, include_actual: true })
  return <>
    <Panel
      title="Sales history"
      sub="Observed gross bookings · prices in GBP"
      action={<More to={'/sales?sku=' + sku}>Sales analytics</More>}>
      {!sales.data ? <Wait queries={[sales]} /> : sales.data.items.length ? <>
        <Table title="Sales history" labels={['Date', 'Units', 'Unit price']}>
          {sales.data.items.map(r =>
            <tr key={r.day}>
              <td>{date(r.day)}</td>
              <td>{number(r.units)}</td>
              <td>{r.price === null ? 'Unavailable' : '£' + number(Number(r.price), 2)}</td>
            </tr>)}
        </Table>
        <Pager {...sales.data} count={sales.data.items.length} more={sales.data.has_more} change={setSales} />
      </> : <Empty>No sales through Dec 8.</Empty>}
    </Panel>
    <Panel
      title="Stored forecasts"
      sub="Seven-day gross units"
      action={<More to={'/forecasting?sku=' + sku}>Compare forecasts</More>}>
      {!forecasts.data ? <Wait queries={[forecasts]} /> : forecasts.data.items.length ? <>
        <Table
          title="Stored forecasts"
          labels={['Issue date', 'Study', 'Model', 'Target week', 'Prediction', 'Recorded']}>
          {forecasts.data.items.map(r => <tr key={r.study + r.model + r.origin}>
            <td>{date(r.origin)}</td>
            <td>{r.study}</td>
            <td>{r.model}</td>
            <td>{date(r.target_start)} – {date(r.target_end)}</td>
            <td>{number(r.predicted, 2)}</td>
            <td>{number(r.actual_units)}</td>
          </tr>)}
        </Table>
        <Pager
          {...forecasts.data}
          count={forecasts.data.items.length}
          more={forecasts.data.has_more}
          change={setForecast} />
      </> : <Empty>No stored forecasts for this product.</Empty>}
    </Panel>
  </>
}

export function ProductDetails() {
  const { sku = '' } = useParams()
  const valid = skuPattern.test(sku)
  const product = useData<Product>(skuPath(sku), {}, valid)
  return <>
    <Link className="more" to="/products"><ArrowLeft size={16} /> Product catalog</Link>
    {!valid ? <Empty>Invalid product ID.</Empty> : !product.data ? <Wait queries={[product]} /> : <>
      <Heading
        title={'Product ' + sku}
        sub={'First booked ' + date(product.data.first_seen) + ' · Cohort ' + (product.data.abc ?? 'unavailable')}>
        <Link className="primary" to={'/planner?sku=' + sku}>Plan replenishment</Link>
      </Heading>
      <History key={sku} sku={sku} />
    </>}
  </>
}

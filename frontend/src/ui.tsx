import { useState, type ReactNode } from 'react'
import { ArrowRight, ChevronLeft, ChevronRight, CircleAlert, Inbox, Search, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'

export const number = (v: number | null | undefined, digits = 0) => v == null ? '—' :
  v.toLocaleString('en-US', { maximumFractionDigits: digits, minimumFractionDigits: digits })
export const pct = (v: number | null, scale = 1) => v == null ? '—' : number(v * scale, 2) + '%'
export const date = (d: string) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric' })
export function Heading({ title, sub, children }: { title: string; sub: string; children?: ReactNode }) {
  return <header className="heading"><div><h1>{title}</h1><p>{sub}</p></div>{children}</header>
}
export function Panel({ title, sub, action, children, className = '' }: { title: string; sub?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return <section className={'panel ' + className}>
    <div className="panel-title">
      <div><h2>{title}</h2>{sub && <p>{sub}</p>}</div>
      {action}
    </div>
    {children}
  </section>
}
export function Metric({ icon: Icon, label, value, note, tone = 'mint' }: { icon: LucideIcon; label: string; value: string; note: string; tone?: string }) {
  return <article className={'metric ' + tone}>
    <div className="row"><span>{label}</span><Icon size={18} /></div>
    <strong>{value}</strong>
    <small>{note}</small>
  </article>
}
export function More({ to, children }: { to: string; children: ReactNode }) {
  return <Link className="more" to={to}>{children}<ArrowRight size={15} /></Link>
}
type State = { isPending: boolean; error: Error | null; refetch: () => unknown }
export function Wait({ queries }: { queries: State[] }) {
  const failed = queries.find(q => q.error)
  return failed ? <div className="state" role="alert"><CircleAlert /> {failed.error?.message}
    <button onClick={() => queries.forEach(q => void q.refetch())}>Try again</button></div> :
    <div role="status" className="state"><span className="pulse" /> Loading snapshot…</div>
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="state"><Inbox size={22} />{children}</div>
}
export function Table({ labels, children, title }: { labels: string[]; children: ReactNode; title: string }) {
  return <div className="table-scroll" tabIndex={0} role="region" aria-label={title}>
    <table aria-label={title}>
      <thead><tr>{labels.map(l => <th key={l} scope="col">{l}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>
}
export function Pager({ offset, limit, count, more, change }: { offset: number; limit: number; count: number; more: boolean; change: (n: number) => void }) {
  return <div className="pager"><small>{count ? number(offset + 1) + ' – ' + number(offset + count) : 'No results'}</small>
    <button disabled={!offset} onClick={() => change(offset - limit)}><ChevronLeft size={16} /> Previous</button>
    <button disabled={!more} onClick={() => change(offset + limit)}>Next <ChevronRight size={16} /></button></div>
}
export function Lookup({ initial = '', submit, optional = false }: { initial?: string; submit: (value: string) => void; optional?: boolean }) {
  const [value, setValue] = useState(initial)
  return <form className="lookup" onSubmit={e => { e.preventDefault(); submit(value) }}>
    <Search size={17} />
    <input
      aria-label="Product ID"
      required={!optional}
      pattern="[A-Za-z0-9_\-]{1,32}"
      maxLength={32}
      title="Use the exact case-sensitive product ID"
      placeholder={optional ? 'All products' : 'Enter product ID'}
      value={value}
      onChange={e => setValue(e.target.value)}
    />
    <button>{optional ? 'Apply' : 'Find'}</button>
  </form>
}
export function Tabs({ values, current, change }: { values: string[]; current: string; change: (v: string) => void }) {
  return <div className="tabs">{values.map(v => <button key={v} aria-pressed={current === v} onClick={() => change(v)}>{v}</button>)}</div>
}

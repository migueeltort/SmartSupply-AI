import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { Boxes, ChartColumn, ChartSpline, ChevronRight, ClipboardList, Database, ExternalLink, LayoutDashboard, Menu, RefreshCw, Warehouse, X } from 'lucide-react'
import { type Models, Release, request, url } from './api'
import { Wait } from './ui'
import Overview from './Overview'
import { Catalog, ProductDetails } from './Products'
import { Forecasting, Sales } from './Analytics'
import Inventory from './Inventory'
import Planner from './Planner'

const nav = [
  ['/', 'Overview', LayoutDashboard],
  ['/products', 'Product explorer', Boxes],
  ['/sales', 'Sales analytics', ChartColumn],
  ['/forecasting', 'Forecasting', ChartSpline],
  ['/inventory', 'Inventory simulator', Warehouse],
  ['/planner', 'Replenishment planner', ClipboardList]
] as const

export default function App() {
  const [open, setOpen] = useState(false)
  const workspace = useRef<HTMLDivElement>(null)
  const menu = useRef<HTMLButtonElement>(null)
  const close = useRef<HTMLButtonElement>(null)
  const location = useLocation()
  const ready = useQuery({
    queryKey: ['ready'],
    queryFn: ({ signal }) => request<{ status: string }>('/ready', signal),
    refetchInterval: 30000
  })
  const models = useQuery({
    queryKey: ['models'],
    queryFn: ({ signal }) => request<Models>(url('/models'), signal),
    enabled: ready.isSuccess,
    refetchInterval: 30000
  })
  const active = nav.find(([path]) => location.pathname === path || location.pathname.startsWith(path + '/'))?.[1]
  const connected = ready.isSuccess && models.isSuccess
  const isError = ready.isError || models.isError
  const info = models.data
  useEffect(() => {
    document.title = (active ?? 'Workspace') + ' · SmartSupply AI'
    if (workspace.current) workspace.current.inert = false
    document.getElementById('main')?.focus()
    window.scrollTo(0, 0)
  }, [active, location.pathname])
  useEffect(() => {
    if (workspace.current) workspace.current.inert = open
    if (open) close.current?.focus()
  }, [open])
  useEffect(() => {
    const wide = window.matchMedia('(min-width:1081px)')
    const update = () => { if (wide.matches) setOpen(false) }
    wide.addEventListener('change', update)
    return () => wide.removeEventListener('change', update)
  }, [])
  function hide() { setOpen(false); requestAnimationFrame(() => menu.current?.focus()) }
  function reload() {
    window.location.reload()
  }
  return <div className="shell" onKeyDown={e => { if (e.key === 'Escape' && open) hide() }}>
    <a className="skip" href="#main">Skip to content</a>
    {open && <div className="scrim" onClick={hide} />}
    <aside id="rail" className={open ? 'open' : ''}>
      <div className="brand">
        <svg width="35" height="36" viewBox="0 0 36 36" aria-hidden="true">
          <path fill="#42e5b3" d="M18 1 34 10 18 19 2 10Z" />
          <path fill="#24be98" d="M2 14 18 23 34 14V20L18 29 2 20Z" />
          <path fill="#188e78" d="M2 24 18 33 34 24V28L18 37 2 28Z" />
        </svg>
        <span>SmartSupply <em>AI</em></span>
        <button ref={close} className="mobile icon" aria-label="Close menu" onClick={hide}><X /></button>
      </div>
      <nav aria-label="Workspace">
        {nav.map(([path, label, Icon], i) => <div key={path}>
          {(i === 0 || i === 4) && <h3>{i === 0 ? 'Analytics' : 'Planning'}</h3>}
          <NavLink end={i === 0} to={path} onClick={() => setOpen(false)}><Icon size={19} />{label}</NavLink>
        </div>)}
      </nav>
      <div className="rail-base">
        <a href="/docs" target="_blank" rel="noreferrer"><ExternalLink size={17} />API documentation</a>
        <div className="source">
          <Database size={19} />
          <div>
            <b>{info?.snapshot === 'uci-v2' ? 'UCI Online Retail' : info ? 'Synthetic demo' : 'Data source'}</b>
            <small>{info?.snapshot ?? 'Disconnected'}</small>
          </div>
        </div>
      </div>
    </aside>
    <div className="workspace" ref={workspace}>
      <div className="top">
        <button
          ref={menu}
          className="mobile icon"
          aria-label="Open menu"
          aria-controls="rail"
          aria-expanded={open}
          onClick={() => setOpen(true)}>
          <Menu />
        </button>
        <span className="trail">Workspace <ChevronRight size={15} /></span>
        <b>{active ?? 'Unknown page'}</b>
        <span className={'connection ' + (connected ? 'online' : '')} role="status">
          <i className="dot" />
          {connected ? 'API connected' : isError ? 'API unavailable' : 'Connecting…'}
        </span>
        <button className="icon" aria-label="Refresh workspace" onClick={reload}><RefreshCw size={17} /></button>
      </div>
      <main id="main" tabIndex={-1}>
        {info && info.snapshot === 'demo' && <div className="notice">Synthetic demo · two example products</div>}
        {info && isError && <div className="notice" role="alert">Connection lost. Previously loaded values may be stale.</div>}
        {!info ? <Wait queries={ready.isSuccess ? [models] : [ready]} /> :
          <Release.Provider value={info} key={info.snapshot}>
            <Routes>
              <Route path="/" element={<Overview />} />
              <Route path="/products" element={<Catalog />} />
              <Route path="/products/:sku" element={<ProductDetails />} />
              <Route path="/sales" element={<Sales />} />
              <Route path="/forecasting" element={<Forecasting />} />
              <Route path="/inventory" element={<Inventory />} />
              <Route path="/planner" element={<Planner />} />
              <Route path="*" element={<Link to="/">Return to overview</Link>} />
            </Routes>
          </Release.Provider>}
      </main>
    </div>
  </div>
}

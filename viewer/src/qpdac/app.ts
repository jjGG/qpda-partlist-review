import './app.css'
import type { Tabulator } from '../shared/tabulator.js'
import { exportUrl, loadExport } from './data.js'
import { disagreementRows } from './projections/disagreements.js'
import { reviewRows } from './projections/reviews.js'
import { configTable } from './projections/tables.js'
import { toolList } from './projections/tools.js'
import { mountConfigTable, mountDisagreements, mountReviews } from './render/tabulator.js'
import './render/yaml-block.js'
import { scopeExport, scopedRoute } from './projections/sets.js'
import { parseRoute, routeHash, setFromHash } from './routes.js'
import { loadCatalog, selectedSet } from './directory.js'
import { selectLinks } from './links.js'
import type { Export, Route, ScopedExport } from './types.js'
import './shell/qpdac-app.js'
import '../shared/attribution.js'

// Resolve the publication once. A navigation can change the selected export without
// changing the generation of the guides, downloads or other comparisons.
async function main (): Promise<void> {
  const app = document.querySelector('qpdac-app')
  if (!app) throw new Error('QPDAC viewer shell is missing')
  try {
    const isRelease = app.hasAttribute('data-local') || new URLSearchParams(location.search).has('data')
    const directory = !isRelease && app.dataset.viewer ? await loadCatalog() : null
    let cached: { url: string; full: Export } | null = null
    let navigation = 0
    let table: { key: string; host: HTMLElement; table: Tabulator } | null = null

    // The table a route shows: its host key and how to build it; null for views without one.
    const tableFor = (route: Route, full: Export, data: ScopedExport): { key: string; build: (host: HTMLElement) => Promise<Tabulator> } | null => {
      if (route.view === 'reviews') return { key: 'reviews', build: async host => await mountReviews(host, reviewRows(data)) }
      if (route.view === 'disagreements') {
        return { key: 'disagreements', build: async host => await mountDisagreements(host, disagreementRows(data)) }
      }
      if (route.view !== 'tables') return null
      const config = configTable(full, route.table)
      return config ? { key: `table-${config.id}`, build: async host => await mountConfigTable(host, config, full.chapters) } : null
    }

    const mount = async (full: Export, data: ScopedExport, token: number): Promise<void> => {
      await app.updateComplete
      if (token !== navigation) return
      const wanted = tableFor(app.route, full, data)
      if (!wanted) {
        table?.table.destroy()
        table = null
        return
      }
      const host = app.hostFor(wanted.key)
      if (table?.key === wanted.key && table.host === host) return
      table?.table.destroy()
      const built = await wanted.build(host)
      if (token === navigation) table = { key: wanted.key, host, table: built }
      else built.destroy()
    }
    const navigate = async (token: number): Promise<void> => {
      const hash = window.location.hash || (isRelease ? '#/overview' : '')
      const selected = directory ? selectedSet(directory, hash) : undefined
      const url = exportUrl(selected)
      const before = app.route.view
      app.error = ''
      if (selected && directory) {
        app.directory = { sets: directory.sets, comparison: selected }
        selectLinks(directory.sets, selected)
        const route = parseRoute(hash, { chapter: '', run: '', tool: '', table: '' })
        if (route.view === 'home' || cached?.url !== url) {
          table?.table.destroy()
          table = null
          app.data = null
          app.route = route
          if (route.view === 'home') return
        }
      }
      const full = cached?.url === url ? cached.full : await loadExport(url, selected)
      if (token !== navigation) return
      cached = { url, full }
      const id = setFromHash(hash)
      const data = scopeExport(full, selected?.id ?? id)
      if (app.data?.comparison.id !== data.comparison.id) {
        table?.table.destroy()
        table = null
        app.data = data
      }
      const defaults = { chapter: data.chapters[0]?.id ?? '', run: data.runs[0]?.id ?? '', tool: toolList(data)[0]?.id ?? '', table: data.tables[0]?.id ?? '' }
      const requested = parseRoute(hash, defaults)
      app.route = scopedRoute(data, requested)
      // Replace an unavailable selection so a copied address describes the visible page.
      if (id && (data.comparison.id !== id || routeHash(requested) !== routeHash(app.route))) {
        history.replaceState(null, '', routeHash(app.route, data.comparison.id))
      }
      if (app.route.view !== before) window.scrollTo(0, 0)
      await mount(full, data, token)
    }

    const change = (): void => {
      const token = ++navigation
      void navigate(token).catch(error => {
        if (token === navigation) app.error = String(error)
      })
    }
    window.addEventListener('hashchange', change)
    change()
  } catch (error) {
    app.error = String(error)
  }
}

void main()

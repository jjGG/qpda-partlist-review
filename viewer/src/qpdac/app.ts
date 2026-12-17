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
import type { Route } from './types.js'
import './shell/qpdac-app.js'
import '../shared/attribution.js'

// Load the export once. The address names the view; the shell renders it, and the composition
// root mounts the one table a view shows (the reviews, the disagreements, or a table of config/)
// when the view or its host changes.

async function main (): Promise<void> {
  const app = document.querySelector('qpdac-app')
  if (!app) throw new Error('QPDAC viewer shell is missing')
  try {
    const url = exportUrl()
    const full = await loadExport(url)
    const isRelease = app.hasAttribute('data-local') || new URLSearchParams(location.search).has('data')
    const available = isRelease ? undefined : app.dataset.sets?.split(' ')
    if (available) {
      full.sets = full.sets.filter(s => available.includes(s.id)).map(s => ({ ...s, is_default: s.id === available[0] }))
    }
    const defaultId = full.sets.find(s => s.is_default)?.id ?? null
    let data = scopeExport(full, setFromHash(window.location.hash))
    let table: { key: string; host: HTMLElement; table: Tabulator } | null = null

    // The table a route shows: its host key and how to build it; null for views without one.
    const tableFor = (route: Route): { key: string; build: (host: HTMLElement) => Promise<Tabulator> } | null => {
      if (route.view === 'reviews') return { key: 'reviews', build: async host => await mountReviews(host, reviewRows(data)) }
      if (route.view === 'disagreements') {
        return { key: 'disagreements', build: async host => await mountDisagreements(host, disagreementRows(data)) }
      }
      if (route.view !== 'tables') return null
      const config = configTable(full, route.table)
      return config ? { key: `table-${config.id}`, build: async host => await mountConfigTable(host, config, full.chapters) } : null
    }

    const mount = async (): Promise<void> => {
      await app.updateComplete
      const wanted = tableFor(app.route)
      if (!wanted) {
        table?.table.destroy()
        table = null
        return
      }
      const host = app.hostFor(wanted.key)
      if (table?.key === wanted.key && table.host === host) return
      table?.table.destroy()
      table = { key: wanted.key, host, table: await wanted.build(host) }
    }
    const report = (error: unknown): void => { app.error = String(error) }
    const navigate = async (): Promise<void> => {
      // A different round owns both the JSON and all its relative evidence links.
      if (exportUrl() !== url) {
        window.location.reload()
        return
      }
      const before = app.route.view
      const id = setFromHash(window.location.hash)
      if ((id ?? defaultId) !== data.comparison.id) {
        table?.table.destroy()
        table = null
        data = scopeExport(full, id)
      }
      app.data = data
      const defaults = { chapter: data.chapters[0]?.id ?? '', run: data.runs[0]?.id ?? '', tool: toolList(data)[0]?.id ?? '', table: data.tables[0]?.id ?? '' }
      const hash = window.location.hash || (isRelease ? '#/overview' : '')
      const requested = parseRoute(hash, defaults)
      app.route = scopedRoute(data, requested)
      // Replace an unavailable selection so a copied address describes the visible page.
      if (id && (data.comparison.id !== id || routeHash(requested) !== routeHash(app.route))) {
        history.replaceState(null, '', routeHash(app.route, data.comparison.id))
      }
      if (app.route.view !== before) window.scrollTo(0, 0)
      await mount()
    }

    window.addEventListener('hashchange', () => { void navigate().catch(report) })
    await navigate()
  } catch (error) {
    app.error = String(error)
    throw error
  }
}

void main()

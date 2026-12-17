import type { Route } from './types.js'

// The address names the view and its selection, so any view, chapter or tool can be shared:
// #/overview?model=<label>, #/repositories, #/comparison/<chapter>?section=<id>&tool=<tool>, #/chapters/<chapter>?line=<n>,
// #/prompts/<run>?tool=<tool>&model=<label>,
// #/reviews, #/downloads, #/disagreements,
// #/tools/<tool>, #/catalog?view=terms&snapshot=<id>&term=<id>, #/tables/<table>.

/** What an address falls back to: the first chapter, run, tool and table. */
export interface Defaults { chapter: string; run: string; tool: string; table: string }

/** An empty hash opens Home. An unknown view falls back to the Overview. */
export function parseRoute (hash: string, defaults: Defaults): Route {
  const [path = '', search = ''] = hash.replace(/^#\/?/, '').split('?', 2)
  if (!path && !search) return { view: 'home' }
  const [view = '', item] = path.split('/').map(decodeURIComponent)
  const query = new URLSearchParams(search)
  switch (view) {
    case 'home': return { view }
    case 'comparison': {
      const standard = query.get('standard')
      return { view, chapter: item || defaults.chapter, section: query.get('section'), tool: query.get('tool'), ...(standard ? { standard } : {}) }
    }
    case 'chapters': {
      const line = Number(query.get('line'))
      return { view, chapter: item || defaults.chapter, line: Number.isInteger(line) && line > 0 ? line : null }
    }
    case 'prompts': return { view, run: item || defaults.run, tool: query.get('tool'), model: query.get('model') }
    case 'repositories': return { view }
    case 'reviews': return { view }
    case 'downloads': return { view }
    case 'disagreements': return { view }
    case 'tools': return { view, tool: item || defaults.tool }
    case 'tables': return { view, table: item || defaults.table }
    case 'catalog': {
      const snapshot = query.get('snapshot')
      const term = query.get('term')
      if (snapshot && term) return { view, mode: 'terms', term: { snapshot, id: term } }
      const mode = query.get('view')
      return { view, mode: mode === 'terms' || mode === 'features' ? mode : 'matrix', term: null }
    }
    default: {
      const member = query.get('member')
      return { view: 'overview', model: query.get('model'), ...(member ? { member } : {}) }
    }
  }
}

function withQuery (path: string, entries: Record<string, string | null>): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(entries)) if (value !== null) query.set(key, value)
  const text = query.toString()
  return text ? `${path}?${text}` : path
}

/** A missing set parameter opens the registered default. */
export function setFromHash (hash: string): string | null {
  return new URLSearchParams(hash.split('?')[1]).get('set')
}

/** Comparison views inherit the current set unless they name a set. */
export function routeHash (route: Route, set = setFromHash(globalThis.location?.hash ?? '')): string {
  const path = routePath(route)
  return set && route.view !== 'home' ? `${path}${path.includes('?') ? '&' : '?'}set=${encodeURIComponent(set)}` : path
}

function routePath (route: Route): string {
  switch (route.view) {
    case 'home': return '#/home'
    case 'overview': return withQuery('#/overview', { model: route.model, member: route.member ?? null })
    case 'comparison': return withQuery(`#/comparison/${encodeURIComponent(route.chapter)}`, {
      section: route.section, tool: route.tool, standard: route.standard ?? null
    })
    case 'chapters': return withQuery(`#/chapters/${encodeURIComponent(route.chapter)}`, { line: route.line === null ? null : String(route.line) })
    case 'prompts': return withQuery(`#/prompts/${encodeURIComponent(route.run)}`, { tool: route.tool, model: route.model })
    case 'repositories': return '#/repositories'
    case 'reviews': return '#/reviews'
    case 'downloads': return '#/downloads'
    case 'disagreements': return '#/disagreements'
    case 'tools': return `#/tools/${encodeURIComponent(route.tool)}`
    case 'tables': return `#/tables/${encodeURIComponent(route.table)}`
    case 'catalog':
      if (route.term) return withQuery('#/catalog', { snapshot: route.term.snapshot, term: route.term.id })
      return withQuery('#/catalog', { view: route.mode === 'matrix' ? null : route.mode })
  }
}

/** Each published round has its own export, evidence pages and archives. */
export function setFolder (ids: string[], hash: string): string {
  const requested = setFromHash(hash)
  const selected = ids.find(id => id === requested) ?? ids[0]
  return selected ? `sets/${encodeURIComponent(selected)}/` : ''
}

/** The publisher lists the default set first. Standalone exports keep their own layout. */
export function siteFolder (): string {
  const site = globalThis.document?.querySelector('qpdac-app')?.getAttribute('data-sets')
  if (!site || new URLSearchParams(location.search).has('data')) return ''
  return setFolder(site.split(' '), location.hash)
}

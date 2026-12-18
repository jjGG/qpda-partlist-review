import { LitElement, html, nothing } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import type { Directory } from '../directory.js'
import { DOCS, ROUNDS } from '../links.js'
import { comparisonTabs, navigation } from '../projections/navigation.js'
import type { Tab } from '../projections/navigation.js'
import { mastheadPicture } from '../render/masthead.js'
import { routeHash } from '../routes.js'
import type { Export, ScopedExport, Route } from '../types.js'
import { catalogView, termAnchor } from './catalog.js'
import { chaptersView } from './chapters.js'
import { comparisonView, openKey } from './comparison.js'
import { disagreementsView } from './disagreements.js'
import { downloadsView } from './downloads.js'
import { homeView } from './home.js'
import { overviewView } from './overview.js'
import { promptsView } from './prompts.js'
import { repositoriesView } from './repositories.js'
import { reviewsView } from './reviews.js'
import { tablesView } from './tables.js'
import { toolsView } from './tools.js'

// The light-DOM shell renders the route it is given. Composition supplies the export and the
// route, and mounts the tables into the hosts the Reviews, Disagreements and Tables views leave.
export class QpdacApp extends LitElement {
  static properties = {
    directory: { attribute: false },
    data: { attribute: false },
    route: { attribute: false },
    error: { type: String },
    open: { state: true },
    catalogQuery: { state: true },
    catalogSection: { state: true }
  }

  directory: Directory | null = null
  data: ScopedExport | null = null
  route: Route = { view: 'home' }
  error = ''
  /** Tool and standard pairs whose reasons the Comparison shows (`openKey`). */
  open: ReadonlySet<string> = new Set()
  /** The features catalog's search text and section filter. */
  catalogQuery = ''
  catalogSection = ''

  createRenderRoot (): this { return this }

  /** The element the composition root mounts a table into. */
  hostFor (id: string): HTMLElement {
    const host = this.querySelector<HTMLElement>(`[data-host="${id}"]`)
    if (!host) throw new Error(`Host "${id}" has not rendered`)
    return host
  }

  willUpdate (changed: Map<PropertyKey, unknown>): void {
    if (changed.has('data')) {
      this.open = new Set()
      this.catalogQuery = ''
      this.catalogSection = ''
    }
    const previous = changed.get('route') as Route | undefined
    if (previous && this.route.view === 'comparison' && this.route.standard && this.route.tool) {
      this.open = new Set([openKey(this.route.tool, this.route.standard)])
    }
    const termsChanged = previous?.view === 'catalog' && this.route.view === 'catalog' &&
      (previous.mode === 'terms') !== (this.route.mode === 'terms')
    if (previous && (previous.view !== this.route.view || termsChanged)) {
      this.catalogQuery = ''
    }
  }

  updated (changed: Map<PropertyKey, unknown>): void {
    if (!changed.has('route')) return
    const route = this.route
    if (route.view === 'comparison' && route.tool && route.standard) {
      const key = openKey(route.tool, route.standard)
      this.querySelector(`[data-reasons="${CSS.escape(key)}"]`)?.scrollIntoView({ block: 'nearest' })
    }
    if (route.view === 'catalog' && route.term) {
      document.getElementById(termAnchor(route.term.snapshot, route.term.id))?.scrollIntoView({ block: 'nearest' })
    }
    if (route.view === 'chapters') {
      for (const element of this.querySelectorAll('.chapter-text .located')) element.classList.remove('located')
      const target = route.line === null ? null : this.querySelector<HTMLElement>(`.chapter-text [id="L${route.line}"]`)
      target?.classList.add('located')
      target?.scrollIntoView({ block: 'start' })
    }
  }

  #toggle (tool: string, standard: string): void {
    const key = openKey(tool, standard)
    const open = new Set(this.open)
    if (open.has(key)) open.delete(key)
    else open.add(key)
    this.open = open
  }

  #status (data: Export): string {
    const commit = data.build.commit ? ` · commit ${data.build.commit.slice(0, 7)}${data.build.dirty ? ' with local changes' : ''}` : ''
    return `Exported ${data.build.generated.slice(0, 10)}${commit} · ${data.reviews.length.toLocaleString('en')} reviews`
  }

  #view (data: ScopedExport): TemplateResult {
    const route = this.route
    switch (route.view) {
      case 'home': return homeView(data)
      case 'overview': return overviewView(data, route.model, route.member)
      case 'repositories': return repositoriesView(data)
      case 'comparison': return comparisonView(data, route.chapter, route.section, route.tool, this.open, (tool, standard) => { this.#toggle(tool, standard) })
      case 'chapters': return chaptersView(data, route.chapter)
      case 'prompts': return promptsView(data, route.run, route.tool, route.model)
      case 'reviews': return reviewsView(data)
      case 'downloads': return this.hasAttribute('data-local')
        ? html`<p><a href="/releases/">Choose a local release</a></p>`
        : downloadsView(data)
      case 'disagreements': return disagreementsView()
      case 'tools': return toolsView(data, route.tool)
      case 'tables': return tablesView(data, route.table)
      case 'catalog': return catalogView(data, route, {
        query: this.catalogQuery,
        section: this.catalogSection,
        setQuery: query => { this.catalogQuery = query },
        setSection: section => { this.catalogSection = section }
      })
    }
  }

  render (): TemplateResult {
    const data = this.data
    const directory = this.directory ?? data
    const revision = this.dataset.viewer
    const local = this.hasAttribute('data-local')
    const isHome = this.route.view === 'home'
    const tabs = data && !isHome ? navigation(data, this.route) : null
    const link = (tab: Tab) => {
      // Leave a pinned local release when returning to the newest comparisons on Home.
      const base = local && tab.route.view === 'home' ? '/' : ''
      return html`<a href=${base + routeHash(tab.route)} aria-current=${String(tab.route.view === this.route.view)}>${tab.label}</a>`
    }
    return html`
      <header class="masthead">
        <div class="brand">
          <h1>MethodMark</h1>
          <span class="motto">reviews scientific software against published standards</span>
        </div>
        ${mastheadPicture()}
        <div class="meta">
          ${revision ? html`<span class="status" title=${revision}>Viewer ${revision.slice(0, 7)}</span>` : nothing}
          ${(isHome || this.route.view === 'downloads') && directory && !this.error ? nothing : html`
            <span class="status ${this.error ? 'error' : ''}">${this.error || (data ? this.#status(data) : 'loading…')}</span>`}
        </div>
      </header>
      ${directory ? html`<nav class="tabs" aria-label="Site navigation">
        ${link({ label: 'Home', route: { view: 'home' } })}
        ${comparisonTabs(directory, this.route).map(tab => html`
          <a href=${tab.href} aria-current=${String(tab.current)}>${tab.label}</a>`)}
        <span class="external">
          ${local ? html`<a href="/releases/">Local releases</a>` : nothing}
          ${local && !isHome ? html`<a href=${DOCS + '../reports/'}>All reports</a>` : nothing}
          <a href=${DOCS}>Documentation</a>
          ${isHome || local ? nothing : html`<a href=${ROUNDS}>Review rounds</a>`}
          <a href=${data?.repository ?? 'https://github.com/wolski/qpda-partlist-review'} target="_blank">GitHub</a>
        </span>
      </nav>` : nothing}
      ${tabs ? html`<nav class="tabs subtabs" aria-label="Views">${tabs.primary.map(link)}</nav>` : nothing}
      ${tabs?.configuration.length
        ? html`<nav class="segments" aria-label="Configuration">${tabs.configuration.map(link)}</nav>`
        : nothing}
      <main>${isHome && directory ? homeView(directory) : data ? this.#view(data) : nothing}</main>
    `
  }
}

customElements.define('qpdac-app', QpdacApp)

declare global {
  interface HTMLElementTagNameMap { 'qpdac-app': QpdacApp }
}

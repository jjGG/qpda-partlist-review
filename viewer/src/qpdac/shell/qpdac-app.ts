import { LitElement, html, nothing } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { DOCS, ROUNDS } from '../links.js'
import { navigation } from '../projections/navigation.js'
import type { Tab } from '../projections/navigation.js'
import { routeHash } from '../routes.js'
import type { Export, ScopedExport, Route } from '../types.js'
import { catalogView, termAnchor } from './catalog.js'
import { chaptersView } from './chapters.js'
import { comparisonView, openKey } from './comparison.js'
import { disagreementsView } from './disagreements.js'
import { downloadsView } from './downloads.js'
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
    data: { attribute: false },
    route: { attribute: false },
    error: { type: String },
    open: { state: true },
    catalogQuery: { state: true },
    catalogSection: { state: true }
  }

  data: ScopedExport | null = null
  route: Route = { view: 'overview', model: null }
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
      case 'overview': return overviewView(data, route.model, route.member)
      case 'repositories': return repositoriesView(data)
      case 'comparison': return comparisonView(data, route.chapter, route.section, route.tool, this.open, (tool, standard) => { this.#toggle(tool, standard) })
      case 'chapters': return chaptersView(data, route.chapter)
      case 'prompts': return promptsView(data, route.run, route.tool, route.model)
      case 'reviews': return reviewsView(data)
      case 'downloads': return this.hasAttribute('data-local')
        ? html`<p><a href="/">Choose a local release</a></p>`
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
    const tabs = data ? navigation(data, this.route) : null
    const link = (tab: Tab) => html`
      <a href=${routeHash(tab.route)} aria-current=${String(tab.route.view === this.route.view)}>${tab.label}</a>`
    return html`
      <header class="masthead">
        <h1><abbr title="Quantitative Proteomics Downstream Analysis Comparison">QPDAC</abbr>
          <span>Quantitative Proteomics Downstream Analysis Comparison</span></h1>
        ${data ? html`<label class="comparison-picker">Comparison set
          <select @change=${(event: Event) => {
            const id = (event.target as HTMLSelectElement).value
            window.location.hash = routeHash(this.route, id)
          }}>
            ${data.sets.map(group => html`<option value=${group.id} .selected=${data.comparison.id === group.id}>${group.title}</option>`)}
          </select>
        </label>` : nothing}
        ${this.route.view === 'downloads' && data && !this.error ? nothing : html`
          <span class="status ${this.error ? 'error' : ''}">${this.error || (data ? this.#status(data) : 'loading…')}</span>`}
      </header>
      <nav class="tabs" aria-label="Views">
        ${tabs?.primary.map(link)}
        <span class="external">
          <a href=${DOCS}>Documentation</a>
          ${this.hasAttribute('data-local') ? nothing : html`<a href=${ROUNDS}>Review rounds</a>`}
          ${data ? html`<a href=${data.repository} target="_blank">GitHub</a>` : nothing}
        </span>
      </nav>
      ${tabs?.configuration.length
        ? html`<nav class="segments" aria-label="Configuration">${tabs.configuration.map(link)}</nav>`
        : nothing}
      <main>${data ? this.#view(data) : nothing}</main>
    `
  }
}

customElements.define('qpdac-app', QpdacApp)

declare global {
  interface HTMLElementTagNameMap { 'qpdac-app': QpdacApp }
}

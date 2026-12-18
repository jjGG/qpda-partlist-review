import { routeHash } from '../routes.js'
import type { Export, Route } from '../types.js'
import { presentation } from '../directory.js'
import type { Directory, Flow, Label } from '../directory.js'
import { toolList } from './tools.js'

export interface Tab { label: string; route: Route }

interface ComparisonTab { set: Label; label: string; href: string; current: boolean }

/** Open a set's Overview from Home and keep the current view when switching sets. */
export function comparisonTabs (data: Directory, route: Route): ComparisonTab[] {
  const destination: Route = route.view === 'home' ? { view: 'overview', model: null } : route
  return data.sets.map(set => ({
    set,
    label: presentation.get(set.id)?.label ?? set.title,
    href: routeHash(destination, set.id),
    current: route.view !== 'home' && set.id === data.comparison.id
  }))
}

export interface Topic { id: string; label: string; title: string; description: string; flow: Flow | null; href: string }

/** Home gives each published set a banner: its name, what it compares, and how data flows through its tools. */
export function homeTopics (data: Directory): Topic[] {
  return comparisonTabs(data, { view: 'home' }).map(({ set, label, href }) => {
    const copy = presentation.get(set.id)
    return {
      id: set.id,
      label,
      title: set.title,
      description: copy?.description ?? set.question ?? 'Open comparison',
      flow: copy?.flow ?? null,
      href
    }
  })
}

/** Group existing destinations without changing bookmarked addresses. */
export function navigation (data: Export, route: Route): { primary: Tab[]; configuration: Tab[] } {
  const chapter = data.chapters[0]?.id ?? ''
  const chapters: Tab = { label: 'Chapters', route: { view: 'chapters', chapter, line: null } }
  const configuration: Tab[] = [
    chapters,
    { label: 'Tool configurations', route: { view: 'tools', tool: toolList(data)[0]?.id ?? '' } },
    { label: 'Prompts', route: { view: 'prompts', run: data.runs[0]?.id ?? '', tool: null, model: null } },
    { label: 'Tables', route: { view: 'tables', table: data.tables[0]?.id ?? '' } },
    { label: 'Disagreements', route: { view: 'disagreements' } }
  ]
  const active = configuration.some(tab => tab.route.view === route.view)
  return {
    primary: [
      { label: 'Overview', route: { view: 'overview', model: null } },
      { label: 'Repositories', route: { view: 'repositories' } },
      { label: 'Comparison', route: { view: 'comparison', chapter, section: null, tool: null } },
      { label: 'Features', route: { view: 'catalog', mode: 'matrix', term: null } },
      { label: 'Reviews', route: { view: 'reviews' } },
      { label: 'Downloads', route: { view: 'downloads' } },
      { label: 'Configuration', route: active ? route : chapters.route }
    ],
    configuration: active ? configuration : []
  }
}

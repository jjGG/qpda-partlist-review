import type { Export, Route } from '../types.js'
import { toolList } from './tools.js'

export interface Tab { label: string; route: Route }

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

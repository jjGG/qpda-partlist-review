import type { Export, Review, Route, ScopedExport, Standard, Tool, Verdict } from '../types.js'

/** Project one comparison from the shared export. Tables always describe the whole registry. */
export function scopeExport (source: Export, id: string | null): ScopedExport {
  const comparison = source.sets.find(s => s.id === id) ?? source.sets.find(s => s.is_default)
  if (!comparison) throw new Error('Missing default comparison')
  const chapters = comparison.chapters.flatMap(id => source.chapters.filter(c => c.id === id))
  const sections = chapters.flatMap(chapter => source.sections.filter(s => s.chapter === chapter.id))
  const sectionIds = new Set(sections.map(s => s.id))
  const scope = comparison.feature_scope
  const catalogSections = scope ? sections.map(section => ({
    ...section, features: section.features.filter(f => f.id && Object.hasOwn(scope, f.id))
  })) : sections
  if (scope) {
    const outside = source.sections.filter(section => !sectionIds.has(section.id)).flatMap(s => s.features)
    const features = [...outside, ...comparison.unsectioned ?? []].filter(f => f.id && Object.hasOwn(scope, f.id))
    if (features.length) catalogSections.push({ id: 'Set', title: comparison.title, chapter: '', location: '', standards: [], features })
  }
  const members = new Map(comparison.members.map(m => [m.tool, m]))
  const selected = (r: { tool: string; run: string }) => members.get(r.tool)?.runs.includes(r.run)
  const reviews = source.reviews.filter(selected)
  const prompts = new Set(reviews.map(r => r.prompt))
  const tools = source.tools.flatMap(tool => {
    const member = members.get(tool.id)
    return member ? [{ ...tool, chapters: member.chapters, excluded_sections: tool.excluded_sections.filter(s => sectionIds.has(s)) }] : []
  })
  return {
    ...source, comparison, tools, chapters, sections, reviews, catalogSections, featureScope: scope,
    feature_scans: source.feature_scans?.filter(scan => scan.set_id === comparison.id && members.has(scan.tool)),
    runs: source.runs.filter(r => comparison.members.some(m => m.runs.includes(r.id))),
    standards: sections.flatMap(section => source.standards.filter(s => s.section === section.id)),
    issues: source.issues.filter(selected),
    prompts: source.prompts.filter(p => prompts.has(p.id)),
    models: source.models.filter(m => reviews.some(r => r.label === m.label)),
    scores: source.scores.filter(s => s.set_id === comparison.id)
  }
}

/** Keep the current view when changing sets and discard selections outside its scope. */
export function scopedRoute (data: ScopedExport, route: Route): Route {
  const tool = (id: string | null) => data.tools.some(t => t.id === id) ? id : null
  const model = (label: string | null) => data.reviewers.some(r => r.label === label) ? label : null
  const chapter = data.chapters[0]?.id ?? ''
  switch (route.view) {
    case 'tools': return tool(route.tool) ? route : { ...route, tool: data.tools[0]?.id ?? '' }
    case 'chapters': return data.chapters.some(c => c.id === route.chapter) ? route : { ...route, chapter, line: null }
    case 'comparison': {
      const current = data.chapters.find(c => c.id === route.chapter)
      const section = route.section && current?.sections.includes(route.section) ? route.section : null
      const chosen = tool(route.tool)
      const standard = chosen && section && data.tools.some(t => t.id === chosen && t.chapters.includes(route.chapter))
        ? data.standards.find(s => s.section === section && s.code === route.standard)?.code
        : undefined
      return { view: 'comparison', chapter: current?.id ?? chapter, section, tool: chosen, ...(standard ? { standard } : {}) }
    }
    case 'prompts': return { ...route, run: data.runs.some(r => r.id === route.run) ? route.run : data.runs[0]?.id ?? '', tool: tool(route.tool), model: model(route.model) }
    case 'overview': {
      const valid = data.comparison.members.some(m => m.role === 'member' && m.tool === route.member)
      return { view: 'overview', model: model(route.model), ...(valid ? { member: route.member } : {}) }
    }
    default: return route
  }
}

interface Evidence { tool: Tool; review: Review; verdict: Verdict }
interface Improvement { standard: Standard; evidence: Evidence[] }

/** One model must find N for the member and Y for every reference on a counted standard. */
export function improvements (data: ScopedExport, member: string, model: string): Improvement[] {
  const refs = data.comparison.members.filter(m => m.role === 'reference')
  if (!refs.length || !data.comparison.members.some(m => m.tool === member && m.role === 'member')) return []
  const ids = [member, ...refs.map(m => m.tool)]
  const byCode = new Map<string, Map<string, Evidence>>()
  for (const review of data.reviews) {
    const tool = data.tools.find(t => t.id === review.tool)
    if (review.label !== model || !tool || !ids.includes(tool.id)) continue
    for (const verdict of review.verdicts) {
      const evidence = byCode.get(verdict.standard) ?? new Map<string, Evidence>()
      evidence.set(tool.id, { tool, review, verdict })
      byCode.set(verdict.standard, evidence)
    }
  }
  return data.standards.flatMap(standard => {
    const row = byCode.get(standard.code)
    const evidence = ids.flatMap((id, index) => {
      const item = row?.get(id)
      return item && !item.tool.excluded_sections.includes(standard.section) &&
        item.verdict.verdict === (index === 0 ? 'N' : 'Y') ? [item] : []
    })
    return evidence.length === ids.length ? [{ standard, evidence }] : []
  })
}

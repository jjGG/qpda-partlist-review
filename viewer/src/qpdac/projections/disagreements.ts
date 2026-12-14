import { standardSource } from '../links.js'
import { routeHash } from '../routes.js'
import type { Export } from '../types.js'

// The standards the reviewers disagree on: for a tool, its models give different verdicts on the
// standard, or an adversary review disputed a verdict on it.

export interface DisagreementRow {
  code: string
  label: string
  /** Where the standard's text is. */
  source: string
  /** The chapter's short title, and its id for the link to its comparison. */
  chapter: string
  chapterId: string
  /** The section's id and title, e.g. `QP1 · Normalisation`, and its id for the link to its comparison. */
  section: string
  sectionId: string
  /** Number of tools with a disagreement on the standard. */
  count: number
  /** Plain text for filtering and sorting, with a direct link to each tool's reasons. */
  tools: string
  links: Array<{ title: string; href: string }>
}

/** One row per standard where at least one tool shows a disagreement, most tools first; ties keep
 * the export's standard order. */
export function disagreementRows (data: Export): DisagreementRow[] {
  const sections = new Map(data.sections.map(section => [section.id, section]))
  const chapters = new Map(data.chapters.map(chapter => [chapter.id, chapter]))
  const rows = data.standards.flatMap(standard => {
    const tools = data.tools.filter(tool => {
      const verdicts = data.reviews.filter(review => review.tool === tool.id)
        .flatMap(review => review.verdicts.filter(verdict => verdict.standard === standard.code))
      return new Set(verdicts.map(verdict => verdict.verdict)).size > 1 || verdicts.some(verdict => verdict.disputed)
    })
    if (tools.length === 0) return []
    const section = sections.get(standard.section)
    if (!section) throw new Error(`No section ${standard.section}`)
    const chapter = chapters.get(section.chapter)
    if (!chapter) throw new Error(`No chapter ${section.chapter}`)
    return [{
      code: standard.code,
      label: standard.label,
      source: standardSource(data.chapters, standard),
      chapter: chapter.short_title,
      chapterId: chapter.id,
      section: `${section.id} · ${section.title}`,
      sectionId: section.id,
      count: tools.length,
      tools: tools.map(tool => tool.title).join(', '),
      links: tools.map(tool => ({
        title: tool.title,
        href: routeHash({ view: 'comparison', chapter: chapter.id, section: section.id, tool: tool.id, standard: standard.code })
      }))
    }]
  })
  return rows.sort((a, b) => b.count - a.count)
}

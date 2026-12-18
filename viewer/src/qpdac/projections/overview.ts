import type { Chapter, Export, Score, Tool, VerdictCounts } from '../types.js'

// The Overview: summary tiles and one heatmap row per tool, one column per chapter. Scores come
// from the export; the projection only places and orders them.

/** Number of colour steps; step n covers n/5 up to (n+1)/5 of the verdicts. */
export const SCORE_LEVELS = 5

export type Cell =
  | { kind: 'score'; percent: number; level: number; ticks: number; votes: number; counts: VerdictCounts }
  | { kind: 'out' }
  | { kind: 'missing' }

/** A heatmap column: the chapter's short label for the heading, its full title, where its standards come
 * from, how many it has, and its section titles in document order to say what it covers. */
export interface Column { chapter: string; label: string; title: string; source: string; standards: number; sections: string[] }

/** A paper of a tool and how often it is cited. */
export interface Citation { doi: string; count: number }

export interface Row { tool: Tool; models: number; overall: Cell; chapters: Cell[]; citations: Citation[] }

export interface Tile { label: string; value: number }

export interface Heatmap { columns: Column[]; rows: Row[]; standards: number }

/** The tool's papers with a known citation count. */
export function citations (tool: Tool): Citation[] {
  return tool.papers.flatMap(paper => paper.cited_by === null ? [] : [{ doi: paper.doi, count: paper.cited_by }])
}

/** The counts above the heatmap. */
export function tiles (data: Export): Tile[] {
  return [
    { label: 'Tools compared', value: data.tools.length },
    { label: 'Chapters', value: data.chapters.length },
    { label: 'Standards in scope', value: data.standards.length },
    { label: 'Reviews', value: data.reviews.length },
    { label: 'Adversary checks', value: data.reviews.reduce((total, review) => total + review.adversaries.length, 0) }
  ]
}

/** A score as a heatmap cell; no score is missing data. */
export function scoreCell (score: Score | undefined): Cell {
  if (!score) return { kind: 'missing' }
  return { kind: 'score', percent: score.percent, level: score.level, ticks: score.ticks, votes: score.votes, counts: score.counts }
}

/** The share of Y a cell orders by; -1 for a cell without a score. */
export function cellShare (cell: Cell): number {
  return cell.kind === 'score' ? cell.ticks / cell.votes : -1
}

/** The colour step boundaries, e.g. level 1 → "20–39%". */
export function levelRange (level: number): string {
  const low = Math.floor(100 * level / SCORE_LEVELS)
  const high = level === SCORE_LEVELS - 1 ? 100 : Math.floor(100 * (level + 1) / SCORE_LEVELS) - 1
  return `${low}–${high}%`
}

/** The number of standards in `chapter`'s sections. */
export function chapterStandards (data: Export, chapter: Chapter): number {
  return data.standards.filter(standard => chapter.sections.includes(standard.section)).length
}

/** One row per tool for `model` (null: all models), ordered by its overall share of Y verdicts;
 * tools without a verdict come last, in their export order. A chapter the tool is not reviewed in
 * is out of scope. */
export function heatmap (data: Export, model: string | null): Heatmap {
  const scores = new Map(data.scores.filter(score => score.model === model && score.section === null)
    .map(score => [`${score.tool} ${score.chapter ?? ''}`, score]))
  const columns = data.chapters.map(chapter => ({
    chapter: chapter.id,
    label: chapter.short_title,
    title: chapter.title,
    source: chapter.source,
    standards: chapterStandards(data, chapter),
    sections: chapter.sections.map(id => data.sections.find(section => section.id === id)?.title ?? id)
  }))
  const rows = data.tools.map(tool => ({
    tool,
    models: new Set(data.reviews.filter(review => review.tool === tool.id).map(review => review.label)).size,
    overall: scoreCell(scores.get(`${tool.id} `)),
    chapters: data.chapters.map(chapter => tool.chapters.includes(chapter.id)
      ? scoreCell(scores.get(`${tool.id} ${chapter.id}`))
      : { kind: 'out' as const }),
    citations: citations(tool)
  }))
  const order = new Map(rows.map((row, index) => [row, index]))
  rows.sort((a, b) => cellShare(b.overall) - cellShare(a.overall) || (order.get(a) ?? 0) - (order.get(b) ?? 0))
  return { columns, rows, standards: data.standards.length }
}

import type { Chapter, Export, Finding, Model, Review, Section, Standard, Tool, Verdict, VerdictValue } from '../types.js'
import { catalogFeatures } from './catalog.js'
import type { CatalogFeature } from './catalog.js'
import { cellShare, scoreCell } from './overview.js'
import type { Cell } from './overview.js'

// One chapter across the tools reviewed in it. The chapter view gives each tool's score per
// section; a section view has one row per tool and one column per standard or feature, each cell
// one mark per model in the export's model order, with the reasons and the defects that name the
// standard. A model without a verdict shows —.

export const SYMBOLS: Record<VerdictValue, string> = { Y: 'Y', N: 'N', NA: 'NA' }

export type Mark =
  | { kind: 'verdict'; model: Model; symbol: string; verdict: VerdictValue; disputed: boolean; report: string }
  | { kind: 'missing'; model: Model }

/**
 * What the models' verdicts on one standard for one tool add up to. `agreed` when more than half of
 * the verdicts are the same (`unanimous` when all are); `split` otherwise, with each verdict's count,
 * most votes first. Models without a verdict do not count.
 */
export type Consensus =
  | { kind: 'agreed'; verdict: VerdictValue; votes: number; total: number; unanimous: boolean }
  | { kind: 'split'; counts: Array<{ verdict: VerdictValue; votes: number }>; total: number }

const VERDICT_ORDER: VerdictValue[] = ['Y', 'N', 'NA']

/** The consensus of one cell's marks, or null when no model has a verdict. */
export function consensus (marks: Mark[]): Consensus | null {
  const counts = VERDICT_ORDER
    .map(verdict => ({ verdict, votes: marks.filter(item => item.kind === 'verdict' && item.verdict === verdict).length }))
    .filter(count => count.votes > 0)
    .sort((a, b) => b.votes - a.votes)
  const total = counts.reduce((sum, count) => sum + count.votes, 0)
  const top = counts[0]
  if (top === undefined) return null
  if (top.votes * 2 > total) return { kind: 'agreed', verdict: top.verdict, votes: top.votes, total, unanimous: top.votes === total }
  return { kind: 'split', counts, total }
}

export type FeatureMark =
  | { kind: 'found'; model: Model; name: string; evidence: string; falseClaim: boolean }
  | { kind: 'not found' | 'unclear'; model: Model; report: string; note: string }
  | { kind: 'missing'; model: Model }

/** One model's verdict on a standard for a tool, with its reason. */
export interface Reason { model: Model; verdict: VerdictValue; disputed: boolean; reason: string; report: string }

/** A tool and its score in the chapter over all models. */
export interface ToolScore { tool: Tool; score: Cell }

export interface ChapterDefect { tool: Tool; model: Model; run: string; summary: string; evidence: string; standard: string | null; report: string }

/** A section in the chapter view: per tool (in the view's tool order) its score in the section, or excluded. */
export interface SectionSummary { section: Section; standards: number; cells: Array<{ excluded: boolean; score: Cell }> }

/** Per tool, one mark per model for each proposed feature. */
export interface ProposedRow { tool: Tool; marks: FeatureMark[][] }

export interface ChapterView {
  chapter: Chapter
  /** Tools reviewed in the chapter, by their chapter score, highest first; tools without a score last. */
  tools: ToolScore[]
  /** Tools whose entries do not review the chapter. */
  notReviewed: Tool[]
  /** Models with at least one review in the chapter, in export order. */
  models: Model[]
  sections: SectionSummary[]
  /** Features the reviews found that no row of the chapter covers, and who found them. */
  proposed: string[]
  proposedRows: ProposedRow[]
  defects: ChapterDefect[]
}

/** One tool's row of a section: per standard column its marks, reasons and defects; per feature column its marks. */
export interface ToolRow {
  tool: Tool
  /** The tool's entry leaves the section out of its scores; the verdicts are still shown. */
  excluded: boolean
  score: Cell
  marks: Mark[][]
  /** Per standard column, what its marks add up to; null when no model has a verdict. */
  consensus: Array<Consensus | null>
  reasons: Reason[][]
  defects: ChapterDefect[][]
  features: FeatureMark[][]
}

export interface SectionView {
  chapter: Chapter
  section: Section
  models: Model[]
  standards: Standard[]
  features: CatalogFeature[]
  /** Tools in the chapter view's order. */
  rows: ToolRow[]
}

function featureMark (model: Model, reviews: Review[], label: string): FeatureMark {
  for (const review of reviews) {
    const finding: Finding | undefined = review.features.find(item => item.label === label)
    if (!finding) continue
    if (finding.status === 'found') {
      return { kind: 'found', model, name: finding.name ?? finding.label, evidence: finding.evidence, falseClaim: finding.false_claim }
    }
    return { kind: finding.status, model, report: review.report, note: finding.note }
  }
  return { kind: 'missing', model }
}

function sectionOf (data: Export, id: string): Section {
  const section = data.sections.find(item => item.id === id)
  if (!section) throw new Error(`No section ${id}`)
  return section
}

function standardOf (data: Export, code: string): Standard {
  const standard = data.standards.find(item => item.code === code)
  if (!standard) throw new Error(`No standard ${code}`)
  return standard
}

/** What both views of a chapter need: its reviews, models, ordered tools, lookups and defects. */
function chapterContext (data: Export, chapterId: string) {
  const chapter = data.chapters.find(item => item.id === chapterId)
  if (!chapter) throw new Error(`No chapter ${chapterId}`)
  const runs = new Map(data.runs.filter(run => run.chapter === chapter.id).map(run => [run.id, run]))
  const reviews = data.reviews.filter(review => runs.has(review.run))
  const models = data.models.filter(model => reviews.some(review => review.label === model.label))

  const scoreOf = (tool: Tool, section: string | null): Cell => scoreCell(data.scores.find(score =>
    score.model === null && score.tool === tool.id && score.chapter === chapter.id && score.section === section))
  const ranked = data.tools.filter(tool => tool.chapters.includes(chapter.id)).map(tool => ({ tool, score: scoreOf(tool, null) }))
  const order = new Map(ranked.map((item, index) => [item, index]))
  ranked.sort((a, b) => cellShare(b.score) - cellShare(a.score) || (order.get(a) ?? 0) - (order.get(b) ?? 0))

  /** The tool's reviews by `model` in the chapter; with `section`, only those whose run covers it. */
  const reviewsOf = (tool: Tool, model: Model, section?: string): Review[] => reviews.filter(review =>
    review.tool === tool.id && review.label === model.label && (section === undefined || runs.get(review.run)?.sections.includes(section)))
  const verdictOf = (tool: Tool, model: Model, code: string): { review: Review; verdict: Verdict } | undefined => {
    for (const review of reviewsOf(tool, model)) {
      const verdict = review.verdicts.find(item => item.standard === code)
      if (verdict) return { review, verdict }
    }
    return undefined
  }
  const defects: ChapterDefect[] = ranked.flatMap(({ tool }) => models.flatMap(model => reviewsOf(tool, model).flatMap(review =>
    review.defects.map(defect => ({
      tool,
      model,
      run: runs.get(review.run)?.title ?? review.run,
      summary: defect.summary,
      evidence: defect.evidence,
      standard: defect.standard,
      report: review.report
    })))))
  return { chapter, reviews, models, tools: ranked, scoreOf, reviewsOf, verdictOf, defects }
}

/** The comparison of one chapter: each tool's score per section, proposed features and defects. */
export function chapterView (data: Export, chapterId: string): ChapterView {
  const { chapter, reviews, models, tools, scoreOf, reviewsOf, defects } = chapterContext(data, chapterId)
  const sections = chapter.sections.map(id => sectionOf(data, id)).map(section => ({
    section,
    standards: section.standards.length,
    cells: tools.map(({ tool }) => ({ excluded: tool.excluded_sections.includes(section.id), score: scoreOf(tool, section.id) }))
  }))

  const known = new Set(sections.flatMap(group => group.section.features.map(feature => feature.label)))
  const proposed = [...new Set(reviews.flatMap(review => review.features.filter(finding => finding.proposed).map(finding => finding.label)))]
    .filter(label => !known.has(label))
    .sort((a, b) => a.localeCompare(b))

  return {
    chapter,
    tools,
    notReviewed: data.tools.filter(tool => !tool.chapters.includes(chapter.id)),
    models,
    sections,
    proposed,
    proposedRows: tools.map(({ tool }) => ({ tool, marks: proposed.map(label => models.map(model => featureMark(model, reviewsOf(tool, model), label))) })),
    defects
  }
}

/** One section of a chapter: one row per tool, one column per standard and per feature row. */
export function sectionView (data: Export, chapterId: string, sectionId: string): SectionView {
  const { chapter, models, tools, scoreOf, reviewsOf, verdictOf, defects } = chapterContext(data, chapterId)
  if (!chapter.sections.includes(sectionId)) throw new Error(`No section ${sectionId} in chapter ${chapter.id}`)
  const section = sectionOf(data, sectionId)
  const standards = section.standards.map(code => standardOf(data, code))

  const rows = tools.map(({ tool }): ToolRow => {
    const marks = standards.map(standard => models.map((model): Mark => {
      const found = verdictOf(tool, model, standard.code)
      if (!found) return { kind: 'missing', model }
      const { review, verdict } = found
      return { kind: 'verdict', model, symbol: SYMBOLS[verdict.verdict], verdict: verdict.verdict, disputed: verdict.disputed, report: review.report }
    }))
    return {
      tool,
      excluded: tool.excluded_sections.includes(section.id),
      score: scoreOf(tool, section.id),
      marks,
      consensus: marks.map(consensus),
      reasons: standards.map(standard => models.flatMap(model => {
        const found = verdictOf(tool, model, standard.code)
        return found
          ? [{ model, verdict: found.verdict.verdict, disputed: found.verdict.disputed, reason: found.verdict.reason, report: found.review.report }]
          : []
      })),
      defects: standards.map(standard => defects.filter(defect => defect.tool === tool && defect.standard === standard.code)),
      features: section.features.map(feature => models.map(model => featureMark(model, reviewsOf(tool, model, section.id), feature.label)))
    }
  })

  const features = catalogFeatures(data, '', sectionId)[0]?.features ?? []
  return { chapter, section, models, standards, features, rows }
}

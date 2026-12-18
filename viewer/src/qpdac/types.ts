// The export `qpdac export` writes, as schema/qpdac.schema.json describes it. Projections and
// the shell take these types and never fetch, so their tests run on inline data.

export interface Build { commit: string | null; dirty: boolean | null; generated: string }

/** The pinned rOpenSci statistical software standards; our copy is in standards/ of this repository. */
export interface StandardsSource { url: string; repository: string; commit: string }

/** A chapter of standards from rOpenSci or QPDA. Use `source` for citation and `location`
 * for the heading in our version, e.g. `config/standards/general.md#L4`. */
export interface Chapter {
  id: string
  title: string
  /** For tabs and headings: spelled out, never an abbreviation. */
  short_title: string
  source: 'rOpenSci' | 'QPDA'
  location: string
  /** Section ids in document order. */
  sections: string[]
  /** The chapter document's Markdown. */
  text: string
}

/** A numbered section of a chapter (e.g. G2, QP3): its standards and the feature rows reviews look for. */
export interface Section {
  id: string
  chapter: string
  title: string
  location: string
  /** Codes of its standards in document order. */
  standards: string[]
  features: Feature[]
}

/** A standard a review judges Y, N or NA, with the line of its text in our version of its chapter,
 * e.g. `config/standards/general.md#L60`. */
export interface Standard {
  code: string
  section: string
  label: string
  location: string
}

/** A run: a set of sections of one chapter, reviewed in one agent session. */
export interface Run {
  id: string
  chapter: string
  title: string
  sections: string[]
}

export interface TermReference { snapshot: string; id: string; relation: string }

/** A method's standing: established; valid only under assumptions that often fail; known to break the test's error control. */
export type FeatureClass = 'standard' | 'disputed' | 'unsafe'

export interface Feature {
  id: string | null
  label: string
  description: string | null
  prepaired_row: string | null
  class: FeatureClass
  /** Why the method is disputed or unsafe; null for standard rows. */
  caution: string | null
  /** DOIs behind the caution. */
  references: string[]
  terms: TermReference[]
}

/** A table as its file in `config/` holds it: `rows[n]` is line n + 2 of `path`. */
export interface ConfigTable {
  id: string
  path: string
  columns: string[]
  rows: string[][]
}

export interface Term {
  id: string
  label: string
  branch: string
  parents: string
  synonyms: string
  definition: string
  psi_ms_relation: string
  psi_ms_anchor_id: string
  psi_ms_anchor_label: string
}

export interface Vocabulary { id: string; title: string; source_url: string; path: string; terms: Term[] }

/** A reviewer: its run folder name, `<harness>/<model>`, the model id and its short form. */
export interface Model { label: string; name: string; model: string; short: string }

export interface Stats {
  revision: string
  first_revision: string
  last_revision: string
  first_ai_date: string | null
  first_ai_revision: string | null
  ai_commits: number
  source_lines: number
  ci_configs: number
  coverage_configured: boolean
  coverage_percent: number | null
  coverage_source: string | null
}

export interface ComponentProfile {
  first_commit: string
  last_commit: string
  commits: number
  contributors: number
  tags: number
  stats: Stats | null
}

export interface Component {
  name: string
  repository: string
  version: string
  licence: string
  language: string
  /** Sections the component is read for; null: every run. */
  sections: string[] | null
  profile: ComponentProfile | null
}

export interface Paper { doi: string; cited_by: number | null }

export interface Tool {
  id: string
  title: string
  /** The chapters the tool is reviewed in. */
  chapters: string[]
  /** Sections left out of the tool's scores; still reviewed. */
  excluded_sections: string[]
  yaml: string
  profiled_on: string | null
  papers: Paper[]
  components: Component[]
}

/** rOpenSci's srr verdicts: met, not met, not applicable. */
export type VerdictValue = 'Y' | 'N' | 'NA'

export interface Verdict { standard: string; verdict: VerdictValue; reason: string; disputed: boolean }

export type FindingStatus = 'found' | 'not found' | 'unclear'

export interface Finding {
  label: string
  status: FindingStatus
  proposed: boolean
  name: string | null
  implementation: string
  evidence: string
  documentation: string
  note: string
  false_claim: boolean
}

export interface Defect { summary: string; evidence: string; standard: string | null }

export interface Adversary { label: string; model: string; report: string; findings: string[] }

/** One tool × run × model session: one verdict per standard of the run's sections, and the
 * feature findings where the sections have feature rows. */
/** What reviews of a run were sent after their task, from the skill's SKILL.md block on. */
export interface Prompt { id: string; run: string; text: string }

export interface Review {
  tool: string
  run: string
  label: string
  harness: string
  effort: string | null
  report: string
  /** The prompt's task: the lines before its SKILL.md block. */
  task: string
  /** The id of the prompt text that followed the task. */
  prompt: string
  verdicts: Verdict[]
  features: Finding[]
  defects: Defect[]
  adversaries: Adversary[]
}

export interface VerdictCounts { Y: number; N: number; NA: number }

/** Share Y / (Y + N + NA) of verdicts for one model (null: all models), tool and chapter (null: every
 * chapter); verdicts on the tool's excluded sections are left out. */
export interface Score {
  set_id: string
  model: string | null
  tool: string
  chapter: string | null
  /** Null for the whole chapter. */
  section: string | null
  ticks: number
  votes: number
  counts: VerdictCounts
  percent: number
  level: number
}

export interface Coverage {
  tool: string
  model: string | null
  chapter: string | null
  expected: number
  completed: number
  checks: number
}

export interface Member {
  tool: string
  role: 'member' | 'reference'
  review_url: string | null
  chapters: string[]
  runs: string[]
}

export interface ScanProposal { label: string; scope: string; call: string; evidence: string; difference: string }

export interface FeatureVerdict {
  verdict: 'confirmed' | 'contradicted' | 'insufficient evidence'
  reason: string
  correction: string
  evidence: string
}

export interface FeatureScan {
  adversaries?: Array<{ label: string; report: string; structural: string; verdicts: Record<string, FeatureVerdict> }>
  set_id: string
  tool: string
  label: string
  report: string
  tables: {
    public_api: Array<{ component: string; language: string; interface: string; clarity: string; call: string; evidence: string }>
    features: Array<{ id: string; status: FindingStatus; call: string; note: string; evidence: string }>
    new_features: ScanProposal[]
  }
}

export interface ComparisonSet {
  feature_scope?: Record<string, string[]>
  unsectioned?: Feature[]
  id: string
  title: string
  question: string
  is_default: boolean
  members: Member[]
  chapters: string[]
  coverage: Coverage[]
}

export interface ScopedExport extends Export { comparison: ComparisonSet }

export interface Export {
  feature_scans?: FeatureScan[]
  featureScope?: Record<string, string[]>
  catalogSections?: Section[]
  sets: ComparisonSet[]
  reviewers: Array<{ label: string; harness: string; model: string; effort: string | null; adversary: string | null; primary: boolean }>
  issues: Array<{ tool: string; run: string; path: string; reason: string }>
  format: number
  title: string
  repository: string
  build: Build
  standards_source: StandardsSource
  chapters: Chapter[]
  sections: Section[]
  standards: Standard[]
  runs: Run[]
  tables: ConfigTable[]
  vocabularies: Vocabulary[]
  models: Model[]
  tools: Tool[]
  prompts: Prompt[]
  reviews: Review[]
  scores: Score[]
}

export type ViewId = Route['view']

/** What the address names: a view and its selection. */
export type Route =
  | { view: 'home' }
  | { view: 'overview'; model: string | null; member?: string }
  | { view: 'repositories' }
  | { view: 'comparison'; chapter: string; section: string | null; tool: string | null; standard?: string }
  | { view: 'chapters'; chapter: string; line: number | null }
  | { view: 'prompts'; run: string; tool: string | null; model: string | null }
  | { view: 'reviews' }
  | { view: 'downloads' }
  | { view: 'disagreements' }
  | { view: 'tools'; tool: string }
  | { view: 'catalog'; mode: 'matrix' | 'features' | 'terms'; term: { snapshot: string; id: string } | null }
  | { view: 'tables'; table: string }

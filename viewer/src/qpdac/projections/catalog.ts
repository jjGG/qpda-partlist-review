import type { Chapter, Export, Feature, Finding, FindingStatus, Review, FeatureScan, ScanProposal, Section, Term, Tool, Vocabulary } from '../types.js'

// The features catalog: feature rows by section with their PSI term references, and the PSI
// terms, both filtered by a search. Each word of the search must occur somewhere in the entry.

export interface Reference { snapshot: string; term: Term | undefined; id: string; relation: string }

export interface CatalogFeature { feature: Feature; references: Reference[] }

// Reading examples belong to the viewer. The scope is the verbatim text sent to reviewers.
const examples = new Map([
  ['overall_detection_filter', 'Keep a protein observed in at least 3 of 10 samples, pooling all groups. The count measures how many samples have a value, regardless of its size.'],
  ['group_detection_filter', 'Count samples with an observed value separately in each group. For example, keep a protein observed in at least 3 samples in any one group.'],
  ['sample_detection', 'Count observed features in each sample. For example, drop a sample with fewer than 500 observed proteins.'],
  ['minimum_intensity_threshold', 'Compare each measured intensity with a cutoff. For example, a cutoff of 4 makes a value of 2 missing. The cutoff applies to the value itself.']
])

/** Show the complete catalog entry, keeping illustrative thresholds separate from review scope. */
export function featureDetails ({ feature, references }: CatalogFeature): Array<[string, string]> {
  const lines: Array<[string, string]> = []
  if (feature.description) lines.push(['Review scope', feature.description])
  const example = examples.get(feature.id ?? '')
  if (example) lines.push(['Example', example])
  if (feature.caution) lines.push([`Why ${feature.class}?`, feature.caution])
  for (const doi of feature.references) lines.push(['DOI', doi])
  for (const ref of references) {
    const term = ref.term ? `${ref.term.label} · ` : ''
    lines.push(['PSI draft term', `${term}${ref.relation} · ${ref.snapshot}/${ref.id}`])
  }
  if (feature.prepaired_row) lines.push(['PrePAIReD', feature.prepaired_row])
  if (feature.id) lines.push(['Feature ID', feature.id])
  return lines
}

export interface CatalogSection { section: Section; features: CatalogFeature[] }

export interface CatalogTerm { snapshot: Vocabulary; term: Term }

export interface FeatureEvidence {
  reviewer: string
  review: Pick<Review, 'report' | 'adversaries'>
  finding: Finding
  links?: string[]
  check?: ReturnType<typeof scanCheck>
}

export function scanCheck (data: Export, scan: FeatureScan, table: keyof FeatureScan['tables'], index: number) {
  const check = scan.adversaries?.[0]
  const result = check?.verdicts[`${table}:${index + 1}`]
  if (!check || !result) return null
  const checker = data.reviewers.find(r => r.label === check.label)?.model ?? check.label
  const relationship = check.label === scan.label ? 'same-model' : 'cross-model'
  return { ...result, checker, relationship, report: check.report }
}

export function proposals (data: Export, query: string) {
  const groups = new Map<string, Array<{ scan: FeatureScan; row: ScanProposal }>>()
  for (const scan of data.feature_scans ?? []) {
    for (const row of scan.tables.new_features) {
      if (!matches(queryWords(query), scan.tool, row.label, row.scope, row.call, row.difference)) continue
      const key = searchText(row.label).replace(/[\s_-]+/g, ' ').trim()
      const items = groups.get(key) ?? []
      items.push({ scan, row })
      groups.set(key, items)
    }
  }
  return [...groups.values()]
}
export interface FeatureCell {
  status: FindingStatus | 'missing' | 'out of scope'
  contested: boolean
  evidence: FeatureEvidence[]
}

/** A negative finding can include prose and references together in its search record. */
function scanEvidence (row: FeatureScan['tables']['features'][number]) {
  if (row.status !== 'not found') return { note: row.note, links: row.evidence.split(/\s+/) }
  const links: string[] = []
  const text = [...new Set([row.note, row.evidence].filter(Boolean))].join(' ')
  const note = text.replace(/https:\/\/[^\s<>"']*[^\s<>"'.,;:!?)]/g, url => `[${links.push(url)}]`)
  return { note, links }
}

/** A current scan supersedes older findings by the same reviewer. */
export function featureCell (data: Export, section: Section, feature: Feature, tool: Tool): FeatureCell {
  const selected = data.featureScope?.[feature.id ?? '']
  const applies = selected ? !selected.length || selected.includes(tool.id) : tool.chapters.includes(section.chapter)
  if (!applies) return { status: 'out of scope', contested: false, evidence: [] }
  const run = data.runs.find(r => r.sections.includes(section.id))
  const evidence: FeatureEvidence[] = []
  const scans = data.feature_scans?.filter(scan => scan.tool === tool.id) ?? []
  for (const scan of scans) {
    const row = scan.tables.features.find(row => row.id === feature.id)
    if (!row) continue
    const { note, links } = scanEvidence(row)
    evidence.push({
      reviewer: data.reviewers.find(r => r.label === scan.label)?.model ?? scan.label,
      check: scanCheck(data, scan, 'features', scan.tables.features.indexOf(row)),
      review: { report: scan.report, adversaries: [] }, links,
      finding: {
        label: feature.label, status: row.status, name: null, proposed: false, false_claim: false,
        implementation: row.call, note,
        evidence: links[0] ?? '', documentation: links[1] ?? ''
      }
    })
  }
  for (const review of data.reviews) {
    if (scans.some(scan => scan.label === review.label)) continue
    if (review.tool !== tool.id || review.run !== run?.id) continue
    const finding = review.features.find(f => !f.proposed && f.label === feature.label)
    if (!finding) continue
    const reviewer = data.models.find(m => m.label === review.label)?.short ?? review.label
    evidence.push({ reviewer, review, finding })
  }
  const statuses = new Set(evidence.map(e => e.finding.status))
  const contested = (statuses.has('found') && statuses.has('not found')) ||
    evidence.some(e => e.finding.false_claim || e.check?.verdict === 'contradicted')
  const status = statuses.has('found') ? 'found' : statuses.has('unclear') ? 'unclear'
    : statuses.has('not found') ? 'not found' : 'missing'
  return { status, contested, evidence }
}

function key (snapshot: string, id: string): string {
  return `${snapshot}/${id}`
}

/** Search text: words split at lower-to-upper case changes, in lower case. */
export function searchText (value: string): string {
  return value.replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase()
}

/** The words of a search. */
export function queryWords (query: string): string[] {
  return searchText(query.trim()).split(/\s+/).filter(Boolean)
}

function matches (words: string[], ...values: Array<string | null | undefined>): boolean {
  const haystack = searchText(values.filter(value => value).join(' '))
  return words.every(word => haystack.includes(word))
}

function termIndex (data: Export): Map<string, Term> {
  return new Map(data.vocabularies.flatMap(snapshot => snapshot.terms.map(term => [key(snapshot.id, term.id), term] as const)))
}

/** The feature rows matching `query`, by section; `sectionId` (empty: all) limits the sections. */
export function catalogFeatures (data: Export, query: string, sectionId: string): CatalogSection[] {
  const words = queryWords(query)
  const terms = termIndex(data)
  return (data.catalogSections ?? data.sections)
    .filter(section => !sectionId || section.id === sectionId)
    .map(section => ({
      section,
      features: section.features
        .map(feature => ({
          feature,
          references: feature.terms.map(ref => ({ snapshot: ref.snapshot, id: ref.id, relation: ref.relation, term: terms.get(key(ref.snapshot, ref.id)) }))
        }))
        .filter(({ feature, references }) => matches(words, section.title, section.id, feature.id, feature.label, feature.description, feature.prepaired_row,
          feature.class === 'standard' ? null : feature.class, feature.caution,
          ...references.flatMap(ref => [ref.id, ref.term?.label, ref.term?.synonyms, ref.term?.definition])))
    }))
    .filter(section => section.features.length > 0)
}

/** The sections with feature rows, by chapter, for the section filter; chapters without any are left out. */
export function featureSections (data: Export): Array<{ chapter: Pick<Chapter, 'title' | 'id'>; sections: Section[] }> {
  const chapters = [...data.chapters, { title: 'Comparison set', id: '' }]
  return chapters
    .map(chapter => ({ chapter, sections: (data.catalogSections ?? data.sections).filter(section => section.chapter === chapter.id && section.features.length > 0) }))
    .filter(group => group.sections.length > 0)
}

/** The PSI terms matching `query`. */
export function catalogTerms (data: Export, query: string): CatalogTerm[] {
  const words = queryWords(query)
  return data.vocabularies.flatMap(snapshot => snapshot.terms
    .filter(term => matches(words, term.id, term.label, term.branch, term.definition, term.parents, term.synonyms, term.psi_ms_anchor_id))
    .map(term => ({ snapshot, term })))
}

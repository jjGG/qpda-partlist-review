import type { ComparisonSet } from './types.js'
import { setFromHash } from './routes.js'

export type Label = Pick<ComparisonSet, 'id' | 'title'> & { question?: string }
export interface Directory { sets: Label[]; comparison: Label }
export interface PublishedSet extends Label {
  folder: string
  sha256: string
  digest: string
  release: number | null
  format: number
}
export interface Catalog {
  format: number
  generation: string
  default: string
  sets: PublishedSet[]
}

/** Both site builds and the ZIP server mark catalog-backed shells with data-viewer. */
export async function viewerSource (dataset: DOMStringMap, search: string): Promise<{ directory: Catalog | null; defaultHash: string }> {
  if (new URLSearchParams(search).has('data')) return { directory: null, defaultHash: '#/overview' }
  const directory = dataset.viewer === undefined ? null : await loadCatalog()
  return { directory, defaultHash: '' }
}

/** The page uses one catalog generation even when a new publication arrives mid-session. */
export async function loadCatalog (): Promise<Catalog> {
  const response = await fetch('sets/current/catalog.json', { cache: 'no-cache' })
  if (!response.ok) throw new Error('Cannot read the published comparisons')
  const catalog = await response.json() as Catalog
  const ids = new Set(catalog.sets.map(s => s.id))
  if (catalog.format !== 1 || !catalog.generation || !ids.has(catalog.default) ||
    ids.size !== catalog.sets.length || catalog.sets.some(s =>
      !/^[a-z][a-z0-9_-]*$/.test(s.id) || s.id === 'current' ||
      !(s.folder === `sets/${s.id}/` || new RegExp(`^results/@[a-f0-9]{32}-${s.id}/$`).test(s.folder)))) {
    throw new Error('Invalid comparison catalog')
  }
  return catalog
}

export function selectedSet (catalog: Catalog, hash: string): PublishedSet {
  const id = setFromHash(hash)
  return catalog.sets.find(s => s.id === id) ?? catalog.sets.find(s => s.id === catalog.default)!
}

// Presentation is independent of questions used to generate review prompts.
/** What a set's tools take in, what they are, and what they produce: Home draws it as a flow. */
export interface Flow { from: string; tools: string; to: string }
interface Copy { label?: string; description: string; question?: string; flow?: Flow }
export const presentation = new Map<string, Copy>([
  ['qpda', {
    label: 'QPDAC',
    description: 'Quantitative Proteomics Downstream Analysis Comparison. Compare tools for processing proteomics quantification tables and testing for differential expression.',
    flow: { from: 'Quantification tables', tools: 'Downstream analysis tools', to: 'Differential expression' }
  }],
  ['data_import', {
    description: 'Compare tools for reading scientific files and bringing the data into analysis workflows.',
    question: 'How do tools for importing scientific data compare?',
    flow: { from: 'Scientific files', tools: 'Data import tools', to: 'Analysis-ready data' }
  }],
  ['ropensci_stats', {
    description: 'Compare R packages for exploratory data analysis, regression, and unsupervised learning.',
    question: 'How do R packages for exploratory data analysis, regression, and unsupervised learning compare?',
    flow: { from: 'Data', tools: 'Statistical R packages', to: 'Statistical results' }
  }]
])

// Where the viewer links to: the guides and report pages under docs/, the round zips under
// rounds/, the standards' text, and files of this repository on GitHub.

import { routeHash } from './routes.js'
import type { Chapter, ComparisonSet, Standard } from './types.js'

import type { Directory, PublishedSet } from './directory.js'

// The composition root updates these together before rendering a selected comparison.
export let DOCS = 'docs/'
export let ROUNDS = 'rounds/'
let published: PublishedSet[] = []

export function selectLinks (sets: PublishedSet[], selected?: PublishedSet): void {
  published = sets
  DOCS = `${selected?.folder ?? ''}docs/`
  ROUNDS = `${selected?.folder ?? ''}rounds/`
}

export type DownloadGroup = Pick<ComparisonSet, 'id' | 'title'> & { folder: string }

export function downloadGroups (data: Directory, sets = published): DownloadGroup[] {
  const { id, title } = data.comparison
  if (!sets.length) return [{ id, title, folder: 'rounds/' }]
  return [...sets].sort((a, b) => Number(b.id === id) - Number(a.id === id))
    .map(s => ({ id: s.id, title: s.title, folder: s.folder + 'rounds/' }))
}

/** Suggest a readable filename without changing the immutable download URL. */
export function releaseFilename (set: Pick<ComparisonSet, 'id' | 'title'>, release: number, generated: string, extension: 'zip' | 'json'): string {
  const title = set.title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '')
  return `${set.id}-${title}-release-${release}-${generated.replace(/[-:]/g, '')}.${extension}`
}

/** The page of a report or adversary review: `reviews/a/b/c/report.md` → `docs/reviews/a/b/c/report/`. */
export function reportPage (path: string): string {
  return `${DOCS}${path.replace(/\.md$/, '/')}`
}

/** A file staged next to a report page, e.g. `prompt.txt`: `reviews/a/b/c/report.md` → `docs/reviews/a/b/c/prompt.txt`. */
export function runFile (report: string, name: string): string {
  return `${DOCS}${report.replace(/[^/]+$/, '')}${name}`
}

/** A guide page by its file name without `.md`, with an optional anchor. */
export function guidePage (name: string, anchor = ''): string {
  return `${DOCS}${name}/${anchor ? `#${anchor}` : ''}`
}

/** A guide page with an anchor: `ropensci-general.md#G2_0` → `docs/ropensci-general/#G2_0`. */
export function guideAnchor (page: string): string {
  return `${DOCS}${page.replace(/\.md#/, '/#')}`
}

/** A file of this repository on GitHub, at `commit` when known, else on main. */
export function repositoryFile (repository: string, commit: string | null, path: string): string {
  return `${repository}/blob/${commit ?? 'main'}/${path}`
}

/** Where a standard's, section's or chapter's text is: the Chapters view at its line, e.g.
 * `config/standards/general.md#L60` → `#/chapters/general?line=60`. */
export function standardSource (chapters: Array<Pick<Chapter, 'id' | 'location'>>, item: Pick<Standard, 'location'>): string {
  const { chapter, line } = chapterLine(chapters, item)
  return routeHash({ view: 'chapters', chapter: chapter.id, line })
}

/** The chapter whose document holds `item`'s location, and the line in it. */
export function chapterLine<C extends Pick<Chapter, 'location'>> (chapters: C[], item: Pick<Standard, 'location'>): { chapter: C; line: number } {
  const [path = '', line = ''] = item.location.split('#')
  const chapter = chapters.find(candidate => candidate.location.split('#')[0] === path)
  if (!chapter) throw new Error(`No chapter document ${path}`)
  return { chapter, line: Number(line.replace(/^L/, '')) }
}

/** A repository URL without a trailing slash or `.git`. */
export function repositoryUrl (repository: string): string {
  return repository.replace(/\/+$/, '').replace(/\.git$/, '')
}

/** A commit page on GitHub; null for other hosts. */
export function commitUrl (repository: string, revision: string): string | null {
  const repo = repositoryUrl(repository)
  return repo.startsWith('https://github.com/') ? `${repo}/commit/${revision}` : null
}

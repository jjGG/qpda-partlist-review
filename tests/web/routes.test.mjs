import assert from 'node:assert/strict'
import { test } from 'node:test'
import { downloadGroups, guideAnchor, guidePage, releaseFilename, reportPage, repositoryUrl, runFile, standardSource } from '../../viewer/src/qpdac/links.ts'
import { comparisonTabs } from '../../viewer/src/qpdac/projections/navigation.ts'
import { setFolder, parseRoute, routeHash } from '../../viewer/src/qpdac/routes.ts'

const DEFAULTS = { chapter: 'general', run: 'general_docs', tool: 'alpha', table: 'chapters' }

test('routes survive a round trip through the address', () => {
  const routes = [
    { view: 'home' },
    { view: 'overview', model: null },
    { view: 'overview', model: 'codex-gpt-6-2-sol' },
    { view: 'comparison', chapter: 'qp', section: null, tool: null },
    { view: 'comparison', chapter: 'unsupervised', section: 'UL2', tool: 'prolfqua' },
    { view: 'comparison', chapter: 'general', section: 'G1', tool: 'alpha', standard: 'G1.4a' },
    { view: 'repositories' },
    { view: 'prompts', run: 'eda', tool: null, model: null },
    { view: 'prompts', run: 'eda', tool: 'dapar', model: 'codex-gpt-6-2-sol' },
    { view: 'reviews' },
    { view: 'downloads' },
    { view: 'disagreements' },
    { view: 'tools', tool: 'dapar' },
    { view: 'catalog', mode: 'matrix', term: null },
    { view: 'catalog', mode: 'features', term: null },
    { view: 'catalog', mode: 'terms', term: null },
    { view: 'catalog', mode: 'terms', term: { snapshot: 'psi-quant-overlap', id: 'R8Y2' } },
    { view: 'tables', table: 'run_sections' }
  ]
  for (const route of routes) assert.deepEqual(parseRoute(routeHash(route), DEFAULTS), route)
})

test('the catalog opens the matrix and keeps the selected set when switching views', () => {
  const matrix = { view: 'catalog', mode: 'matrix', term: null }
  assert.deepEqual(parseRoute('#/catalog?set=qpda', DEFAULTS), matrix)
  assert.equal(routeHash(matrix, 'qpda'), '#/catalog?set=qpda')
  assert.equal(routeHash({ ...matrix, mode: 'features' }, 'qpda'), '#/catalog?view=features&set=qpda')
})

test('the site root opens Home and its tab drops the selected comparison', () => {
  assert.deepEqual(parseRoute('', DEFAULTS), { view: 'home' })
  assert.deepEqual(parseRoute('#/', DEFAULTS), { view: 'home' })
  assert.equal(routeHash({ view: 'home' }, 'data_import'), '#/home')
  assert.deepEqual(parseRoute('#/?set=data_import', DEFAULTS), { view: 'overview', model: null })
})

test('unknown and partial addresses fall back to the defaults', () => {
  assert.deepEqual(parseRoute('#/nowhere', DEFAULTS), { view: 'overview', model: null })
  assert.deepEqual(parseRoute('#/comparison', DEFAULTS), { view: 'comparison', chapter: 'general', section: null, tool: null })
  assert.equal(routeHash({ view: 'comparison', chapter: 'qp', section: 'QP3', tool: 'alpha' }), '#/comparison/qp?section=QP3&tool=alpha')
  assert.deepEqual(parseRoute('#/tools/', DEFAULTS), { view: 'tools', tool: 'alpha' })
  assert.deepEqual(parseRoute('#/tables', DEFAULTS), { view: 'tables', table: 'chapters' })
  assert.deepEqual(parseRoute('#/prompts', DEFAULTS), { view: 'prompts', run: 'general_docs', tool: null, model: null })
})

test('links lead to report pages, guides and standards', () => {
  assert.equal(reportPage('reviews/a/io/codex/report.md'), 'docs/reviews/a/io/codex/report/')
  assert.equal(reportPage('reviews/a/io/codex/adversary/pi/adversary.md'), 'docs/reviews/a/io/codex/adversary/pi/adversary/')
  assert.equal(guidePage('qpda-standards', 'flt-unb-labels'), 'docs/qpda-standards/#flt-unb-labels')
  assert.equal(guidePage('running'), 'docs/running/')
  assert.equal(runFile('reviews/a/io/codex/report.md', 'prompt.txt'), 'docs/reviews/a/io/codex/prompt.txt')
  assert.equal(guideAnchor('ropensci-general.md#G5_8a'), 'docs/ropensci-general/#G5_8a')
  assert.equal(repositoryUrl('https://github.com/x/y.git/'), 'https://github.com/x/y')
})

test('a standard or section links to its line in the Chapters view', () => {
  const chapters = [{ id: 'general', location: 'config/standards/general.md#L4' }, { id: 'qp', location: 'config/standards/qp.md#L1' }]
  assert.equal(standardSource(chapters, { location: 'config/standards/general.md#L60' }), '#/chapters/general?line=60')
  assert.equal(standardSource(chapters, { location: 'config/standards/qp.md#L32' }), '#/chapters/qp?line=32')
  assert.throws(() => standardSource(chapters, { location: 'config/other.md#L1' }), /No chapter document config\/other\.md/)
})

test('a chapter address names its line', () => {
  const defaults = DEFAULTS
  assert.deepEqual(parseRoute('#/chapters/qp?line=32', defaults), { view: 'chapters', chapter: 'qp', line: 32 })
  assert.deepEqual(parseRoute('#/chapters', defaults), { view: 'chapters', chapter: 'general', line: null })
  assert.equal(routeHash({ view: 'chapters', chapter: 'qp', line: 32 }), '#/chapters/qp?line=32')
})

test('independent sites resolve the selected round, including deep links and default routes', () => {
  const ids = ['qpda', 'data_import']
  assert.equal(setFolder(ids, '#/reviews?set=data_import'), 'sets/data_import/')
  assert.equal(setFolder(ids, '#/comparison/general'), 'sets/qpda/')
  assert.equal(setFolder(ids, '#/overview?set=../bad'), 'sets/qpda/')
  assert.equal(setFolder([], '#/overview?set=data_import'), '')
})

test('comparison tabs name QPDAC and link to the same view in each set', () => {
  const proteomics = { id: 'qpda', title: 'Proteomics downstream analysis' }
  const imports = { id: 'data_import', title: 'Scientific data import' }
  const stats = { id: 'ropensci_stats', title: 'rOpenSci statistical software' }
  const data = { sets: [proteomics, imports, stats], comparison: imports }
  assert.deepEqual(comparisonTabs(data, { view: 'reviews' }), [
    { set: proteomics, label: 'QPDAC', href: '#/reviews?set=qpda', current: false },
    { set: imports, label: imports.title, href: '#/reviews?set=data_import', current: true },
    { set: stats, label: stats.title, href: '#/reviews?set=ropensci_stats', current: false }
  ])
  assert.deepEqual(comparisonTabs(data, { view: 'home' }), [
    { set: proteomics, label: 'QPDAC', href: '#/overview?set=qpda', current: false },
    { set: imports, label: imports.title, href: '#/overview?set=data_import', current: false },
    { set: stats, label: stats.title, href: '#/overview?set=ropensci_stats', current: false }
  ])
})

test('Downloads lists every published set with the selected set first and independent archive paths', () => {
  const proteomics = { id: 'qpda', title: 'Proteomics downstream analysis' }
  const imports = { id: 'data_import', title: 'Scientific data import' }
  const data = { sets: [proteomics, imports], comparison: imports }
  assert.deepEqual(downloadGroups(data, 'sets/data_import/'), [
    { ...imports, folder: 'sets/data_import/rounds/' },
    { ...proteomics, folder: 'sets/qpda/rounds/' }
  ])
  assert.deepEqual(downloadGroups(data, ''), [{ ...imports, folder: 'rounds/' }])
})

test('both files identify the comparison and release even when two sets share a timestamp', () => {
  const set = { id: 'qpda', title: 'Proteomics downstream analysis' }
  const when = '2026-12-14T20:39:07Z'
  assert.equal(releaseFilename(set, 2, when, 'zip'), 'qpda-proteomics-downstream-analysis-release-2-20261214T203907Z.zip')
  assert.equal(releaseFilename(set, 2, when, 'json'), 'qpda-proteomics-downstream-analysis-release-2-20261214T203907Z.json')
  assert.equal(releaseFilename({ id: 'data_import', title: 'Scientific data import' }, 1, when, 'zip'),
    'data_import-scientific-data-import-release-1-20261214T203907Z.zip')
})

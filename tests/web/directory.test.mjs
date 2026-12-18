import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { test } from 'node:test'
import { loadCatalog, presentation, selectedSet, viewerSource } from '../../viewer/src/qpdac/directory.ts'
import { downloadGroups, reportPage, selectLinks } from '../../viewer/src/qpdac/links.ts'
import { loadExport } from '../../viewer/src/qpdac/data.ts'
import { comparisonTabs, homeTopics } from '../../viewer/src/qpdac/projections/navigation.ts'

const generation = '@' + 'a'.repeat(32)
const qpda = { id: 'qpda', title: 'Proteomics', folder: `results/${generation}-qpda/`, format: 10 }
const next = { id: 'future', title: 'New comparison', folder: 'sets/future/', format: 10 }
const publication = { generation, format: 1, default: 'qpda', sets: [qpda, next] }

test('hosted and portable viewers start on the same Home, even without a revision label', async t => {
  const requests = []
  t.mock.method(globalThis, 'fetch', async path => {
    requests.push(path)
    return Response.json(publication)
  })
  const site = await viewerSource({ viewer: 'abc123' }, '')
  const local = await viewerSource({ viewer: '', local: '' }, '')
  assert.deepEqual(local, site)
  assert.deepEqual(local, { directory: publication, defaultHash: '' })
  assert.deepEqual(await viewerSource({ viewer: 'abc123' }, '?data=one.json'),
    { directory: null, defaultHash: '#/overview' })
  assert.deepEqual(await viewerSource({}, ''), { directory: null, defaultHash: '' })
  assert.deepEqual(requests, ['sets/current/catalog.json', 'sets/current/catalog.json'])
})

test('Home and navigation use the published roster independently of the default export', async t => {
  const seen = []
  t.mock.method(globalThis, 'fetch', async path => {
    seen.push(path)
    return Response.json(publication)
  })
  const catalog = await loadCatalog()
  const selected = selectedSet(catalog, '#/overview?set=future')
  assert.equal(selected.id, 'future')
  assert.equal(selectedSet(catalog, '#/reviews?set=../bad').id, 'qpda')
  const directory = { sets: catalog.sets, comparison: selected }
  const cards = comparisonTabs(directory, { view: 'home' })
  assert.deepEqual(cards.map(c => c.label), ['QPDAC', 'New comparison'])
  assert.deepEqual(seen, ['sets/current/catalog.json'])
  selectLinks(catalog.sets, qpda)
  assert.equal(reportPage('reviews/report.md'), qpda.folder + 'docs/reviews/report/')
  assert.deepEqual(downloadGroups(directory).map(s => s.folder),
    [next.folder + 'rounds/', qpda.folder + 'rounds/'])
  selectLinks([])
})

test('untrusted paths, unsupported catalogs and duplicate IDs never direct requests', async t => {
  for (const candidate of [
    { ...publication, sets: [qpda, qpda] },
    { ...publication, format: 999 },
    { ...publication, sets: [{ ...qpda, folder: 'https://bad.example/' }] }
  ]) {
    const mock = t.mock.method(globalThis, 'fetch', async () => Response.json(candidate))
    await assert.rejects(loadCatalog(), /Invalid comparison catalog/)
    mock.mock.restore()
  }
})

test('a damaged comparison does not prevent loading another published export', async t => {
  const raw = JSON.stringify({ format: 10, sets: [next] })
  const sha256 = createHash('sha256').update(raw).digest('hex')
  t.mock.method(globalThis, 'fetch', async url => url === 'missing'
    ? new Response(null, { status: 404 }) : new Response(raw))
  await assert.rejects(loadExport('missing', qpda), /404/)
  await assert.rejects(loadExport('broken', { ...qpda, sha256: 'bad' }), /checksum/)
  await assert.rejects(loadExport('other', { ...qpda, sha256 }), /Missing comparison/)
  await assert.rejects(loadExport('old', { ...next, format: 999, sha256 }), /incompatible/)
  assert.equal((await loadExport('ok', { ...next, sha256 })).sets[0].id, next.id)
})

test('Home gives each set a banner; a set without presentation copy still gets one, without a flow', () => {
  const [known, unknown] = homeTopics({ sets: [qpda, next], comparison: qpda })
  const [tab] = comparisonTabs({ sets: [qpda], comparison: qpda }, { view: 'home' })
  assert.equal(known.label, tab.label)
  assert.equal(known.title, 'Proteomics')
  assert.equal(known.description, presentation.get('qpda').description)
  assert.deepEqual(known.flow,
    { from: 'Quantification tables', tools: 'Downstream analysis tools', to: 'Differential expression' })
  assert.equal(known.href, tab.href)
  assert.deepEqual(unknown,
    { id: 'future', label: 'New comparison', title: 'New comparison', description: 'Open comparison', flow: null, href: '#/overview?set=future' })
  assert.equal(homeTopics({ sets: [{ ...next, question: 'What next?' }], comparison: qpda })[0].description, 'What next?')
})

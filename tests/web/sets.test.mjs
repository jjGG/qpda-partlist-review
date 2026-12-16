import assert from 'node:assert/strict'
import { test } from 'node:test'
import { DATA } from './fixture.mjs'
import { EXPORT_FORMAT, loadExport } from '../../viewer/src/qpdac/data.ts'
import { improvements, scopeExport, scopedRoute } from '../../viewer/src/qpdac/projections/sets.ts'
import { heatmap } from '../../viewer/src/qpdac/projections/overview.ts'
import { parseRoute, routeHash, setFromHash } from '../../viewer/src/qpdac/routes.ts'

test('reopening a set revalidates its export at the same URL', async t => {
  const url = 'https://example.org/sets/qpda/data/qpdac.json'
  let count = 174
  t.mock.method(globalThis, 'fetch', async (path, options) => {
    assert.equal(path, url)
    assert.equal(options.cache, 'no-cache')
    return Response.json({ format: EXPORT_FORMAT, reviews: Array(count).fill({}) })
  })
  assert.equal((await loadExport(url)).reviews.length, 174)
  count = 232
  assert.equal((await loadExport(url)).reviews.length, 232)
})

function fixture () {
  const members = DATA.tools.map(tool => ({
    tool: tool.id,
    chapters: tool.chapters,
    runs: DATA.runs.filter(r => tool.chapters.includes(r.chapter)).map(r => r.id),
    review_url: null,
    role: 'member'
  }))
  const second = members.filter(m => m.tool !== 'gamma').map(m => ({
    ...m, chapters: ['qp'], runs: ['normalisation', 'ui'], role: m.tool === 'alpha' ? 'reference' : 'member'
  }))
  return structuredClone({
    ...DATA,
    sets: [
      { id: 'main', is_default: true, chapters: ['general', 'qp'], members },
      { id: 'small', is_default: false, chapters: ['qp'], members: second }
    ],
    issues: [{ tool: 'alpha', run: 'general_docs' }, { tool: 'alpha', run: 'ui' }],
    reviewers: DATA.models,
    scores: [
      ...DATA.scores.map(s => ({ ...s, set_id: 'main' })),
      ...DATA.scores.filter(s => s.chapter === 'qp').map(s => ({ ...s, set_id: 'small' }))
    ]
  })
}

test('one export yields independent views, with shared tables and scoped scores and evidence', () => {
  const source = fixture()
  const small = scopeExport(source, 'small')
  assert.deepEqual(small.tools.map(t => t.id), ['beta', 'alpha'])
  assert.deepEqual(small.tools[0].chapters, ['qp'])
  assert.deepEqual(small.chapters.map(c => c.id), ['qp'])
  assert.ok(small.standards.every(s => s.section.startsWith('QP')))
  assert.ok(small.prompts.every(p => p.run !== 'general_docs'))
  assert.equal(small.reviews.length, 6)
  assert.deepEqual(small.issues, [{ tool: 'alpha', run: 'ui' }])
  assert.equal(small.tables, source.tables)
  assert.equal(heatmap(small, null).rows[0].overall.kind, 'missing')
  assert.equal(heatmap(scopeExport(source, null), null).rows[0].overall.kind, 'score')
  assert.equal(scopeExport(source, 'unknown').comparison.id, 'main')
})

test('links preserve set, model and member and fall back within the destination set', () => {
  const data = scopeExport(fixture(), 'small')
  const route = { view: 'overview', model: 'pi-qwen', member: 'beta' }
  const hash = routeHash(route, 'small')
  assert.equal(setFromHash(hash), 'small')
  assert.equal(setFromHash('#/overview'), null)
  assert.deepEqual(parseRoute(hash, {}), route)
  assert.equal(routeHash({ view: 'reviews' }, 'small'), '#/reviews?set=small')
  assert.deepEqual(scopedRoute(data, { view: 'comparison', chapter: 'general', section: 'G1', tool: 'gamma' }),
    { view: 'comparison', chapter: 'qp', section: null, tool: null })
  assert.equal(scopedRoute(data, { view: 'prompts', run: 'general_docs' }).run, 'normalisation')
  assert.equal(scopedRoute(data, { view: 'tools', tool: 'gamma' }).tool, 'beta')
  assert.equal(scopedRoute(data, { view: 'chapters', chapter: 'general', line: 3 }).line, null)
})

test('links to reasons only expand a standard in the selected section and set', () => {
  const small = scopeExport(fixture(), 'small')
  const route = { view: 'comparison', chapter: 'qp', section: 'QP1', tool: 'beta', standard: 'QP1.1' }
  assert.deepEqual(scopedRoute(small, parseRoute(routeHash(route, 'small'), {})), route)
  assert.equal(scopedRoute(small, { ...route, section: 'QP2' }).standard, undefined)
  assert.equal(scopedRoute(small, { ...route, tool: 'gamma' }).standard, undefined)
  assert.equal(scopedRoute(small, { ...route, chapter: 'general' }).standard, undefined)
})

test('flags require one model and unanimous Y from every reference, with eligible disputes', () => {
  const data = scopeExport(fixture(), 'small')
  const flags = () => improvements(data, 'beta', 'codex-gpt')
  assert.deepEqual(flags().map(f => f.standard.code), ['QP1.0'])
  assert.deepEqual(improvements(data, 'alpha', 'codex-gpt'), [])
  const alpha = data.reviews.find(r => r.tool === 'alpha' && r.label === 'codex-gpt')
  const verdict = alpha.verdicts[0]
  verdict.disputed = true
  assert.equal(flags()[0].evidence[1].verdict.disputed, true)
  assert.equal(flags()[0].evidence[1].review.report, alpha.report)
  for (const value of ['N', 'NA']) {
    verdict.verdict = value
    assert.deepEqual(flags(), [])
  }
  verdict.verdict = 'Y'
  for (const tool of data.tools) {
    tool.excluded_sections.push('QP1')
    assert.deepEqual(flags(), [])
    tool.excluded_sections.pop()
  }
  data.comparison.members.push({ role: 'reference', tool: 'gamma' })
  assert.deepEqual(flags(), [])
  data.tools.push({ ...data.tools[0], id: 'gamma' })
  data.reviews.push({ ...alpha, tool: 'gamma', label: 'pi-qwen' })
  assert.deepEqual(flags(), [])
  data.reviews.push({ ...alpha, tool: 'gamma' })
  assert.equal(flags()[0].evidence.length, 3)
})

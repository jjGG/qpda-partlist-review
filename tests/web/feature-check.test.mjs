import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, rmSync, mkdirSync, writeFileSync, symlinkSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { DATA } from './fixture.mjs'
import register from '../../skills/qpdac-feature-adversary/review.mjs'
import { featureCell, scanCheck } from '../../viewer/src/qpdac/projections/catalog.ts'
import { checkSummary } from '../../viewer/src/qpdac/render/feature-check.ts'

test('checks preserve original findings and distinguish reviewer relationships', () => {
  const data = structuredClone(DATA)
  const section = data.sections.find(s => s.id === 'QP1')
  const tool = data.tools[0]
  const feature = section.features[0]
  const row = { id: feature.id, status: 'found', call: 'save()', evidence: '', note: '' }
  const scan = { label: 'qwen', tool: tool.id, report: 'features.md', tables: { features: [row] } }
  data.reviewers = [{label: 'qwen', model: 'Qwen'}]
  data.feature_scans = [scan]
  data.reviews = []
  const cell = () => featureCell(data, section, feature, tool)
  assert.equal(checkSummary(cell().evidence[0].check), 'Unchecked')
  const verdict = { verdict: 'contradicted', reason: 'CSV raises', correction: 'Remove CSV', evidence: '' }
  scan.adversaries = [{ label: 'qwen', report: 'adversary.md', verdicts: { 'features:1': verdict } }]
  assert.equal(cell().status, 'found')
  assert.equal(cell().contested, true)
  assert.match(checkSummary(cell().evidence[0].check), /same-model.*CSV raises.*Remove CSV/)
  scan.label = 'deepseek'
  verdict.verdict = 'insufficient evidence'
  assert.equal(cell().contested, false)
  assert.equal(cell().evidence[0].check.relationship, 'cross-model')
  assert.equal(scanCheck(data, scan, 'new_features', 0), null)
})

test('the static checker can only read task files and replace its own verdicts', async t => {
  const cwd = mkdtempSync(join(tmpdir(), 'qpdac-check-'))
  t.after(() => rmSync(cwd, { recursive: true, force: true }))
  mkdirSync(join(cwd, 'src'))
  writeFileSync(join(cwd, 'src/lib.R'), 'stop("never execute")')
  writeFileSync(join(cwd, 'claims.jsonl'), '{"claim":"features:1"}\n')
  writeFileSync(join(cwd, 'private'), 'secret')
  symlinkSync(join(cwd, 'private'), join(cwd, 'src/link'))
  const tools = {}
  register({ registerTool: tool => { tools[tool.name] = tool } })
  assert.deepEqual(Object.keys(tools), ['inspect', 'record', 'check_draft'])
  const call = async (name, args) => (await tools[name].execute('test', args, null, null, {cwd})).content[0].text
  assert.match(await call('inspect', {path: 'src', search: 'stop'}), /lib.R:1/)
  await assert.rejects(call('inspect', {path: 'src/link'}), /Read only/)
  await assert.rejects(call('inspect', {path: 'src/../private'}), /Read only/)
  await assert.rejects(call('record', { rows: [{claim:'bogus'}] }), /Unknown claim/)
  for (const verdict of ['confirmed', 'contradicted']) {
    assert.equal(await call('record', {rows:[{claim:'features:1', verdict}]}), '1/1 recorded')
  }
  assert.match(await call('inspect', {path:'adversary.md'}), /contradicted/)
})

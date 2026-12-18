import assert from 'node:assert/strict'
import { test } from 'node:test'
import { catalogFeatures, catalogTerms, featureCell, featureDetails, featureSections, queryWords } from '../../viewer/src/qpdac/projections/catalog.ts'
import { chapterView, consensus, sectionView } from '../../viewer/src/qpdac/projections/comparison.ts'
import { disagreementRows } from '../../viewer/src/qpdac/projections/disagreements.ts'
import { navigation } from '../../viewer/src/qpdac/projections/navigation.ts'
import { promptsView } from '../../viewer/src/qpdac/projections/prompts.ts'
import { heatmap, levelRange, tiles } from '../../viewer/src/qpdac/projections/overview.ts'
import { defectGroups, reviewRows } from '../../viewer/src/qpdac/projections/reviews.ts'
import { configTable, tableLabel, tableRows } from '../../viewer/src/qpdac/projections/tables.ts'
import { repositoryGroups, toolList, toolPage } from '../../viewer/src/qpdac/projections/tools.ts'
import { DATA } from './fixture.mjs'

const ids = items => items.map(item => item.id)
const symbols = marks => marks.map(mark => mark.kind === 'verdict' ? `${mark.symbol}${mark.disputed ? '†' : ''}` : '—')

test('tiles count tools, chapters, standards, reviews and adversary checks', () => {
  assert.deepEqual(tiles(DATA).map(tile => tile.label), ['Tools compared', 'Chapters', 'Standards in scope', 'Reviews', 'Adversary checks'])
  assert.deepEqual(tiles(DATA).map(tile => tile.value), [3, 2, 6, 8, 1])
})

test('the heatmap has one column per chapter, orders tools by overall share and marks chapters out of scope', () => {
  const map = heatmap(DATA, null)
  assert.deepEqual(map.columns, [
    { chapter: 'general', label: 'General', title: 'General standards', standards: 3 },
    { chapter: 'qp', label: 'QP', title: 'QPDA standards', standards: 3 }
  ])
  assert.equal(map.standards, 6)
  assert.deepEqual(map.rows.map(row => row.tool.id), ['alpha', 'beta', 'gamma'])
  const [alpha, beta, gamma] = map.rows
  assert.deepEqual(alpha.overall, { kind: 'score', percent: 45, level: 2, ticks: 5, votes: 11, counts: { Y: 5, N: 4, NA: 2 } })
  assert.deepEqual(alpha.chapters[0], { kind: 'score', percent: 17, level: 0, ticks: 1, votes: 6, counts: { Y: 1, N: 3, NA: 2 } })
  assert.deepEqual(beta.chapters.map(cell => cell.kind), ['out', 'score'])
  assert.deepEqual(beta.chapters[1].counts, { Y: 1, N: 2, NA: 1 })
  assert.deepEqual(gamma.chapters.map(cell => cell.kind), ['missing', 'missing'])
  assert.deepEqual([alpha.models, beta.models, gamma.models], [2, 2, 0])
  assert.deepEqual(alpha.citations, [{ doi: '10.1/alpha', count: 12 }])
})

test('one model shows and orders by its own scores', () => {
  const map = heatmap(DATA, 'pi-qwen')
  assert.deepEqual(map.rows.map(row => row.tool.id), ['beta', 'alpha', 'gamma'])
  assert.deepEqual(map.rows[1].overall, { kind: 'score', percent: 40, level: 2, ticks: 2, votes: 5, counts: { Y: 2, N: 2, NA: 1 } })
})

test('level ranges cover 0 to 100 percent', () => {
  assert.deepEqual([0, 1, 4].map(levelRange), ['0–19%', '20–39%', '80–100%'])
})

test('a chapter has the tools reviewed in it as rows, by chapter score, and leaves the others out', () => {
  const qp = chapterView(DATA, 'qp')
  assert.deepEqual(qp.tools.map(row => row.tool.id), ['alpha', 'beta', 'gamma'])
  assert.deepEqual(qp.tools[0].score, { kind: 'score', percent: 80, level: 4, ticks: 4, votes: 5, counts: { Y: 4, N: 1, NA: 0 } })
  assert.equal(qp.tools[2].score.kind, 'missing')
  assert.deepEqual(qp.notReviewed, [])
  assert.deepEqual(qp.models.map(model => model.label), ['codex-gpt', 'pi-qwen'])
  const general = chapterView(DATA, 'general')
  assert.deepEqual(general.tools.map(row => row.tool.id), ['alpha', 'gamma'])
  assert.deepEqual(ids(general.notReviewed), ['beta'])
  assert.throws(() => chapterView(DATA, 'eda'), /No chapter eda/)
})

test('a chapter gives each tool its score per section, or marks the section excluded', () => {
  const [normalisation, ui] = chapterView(DATA, 'qp').sections
  assert.deepEqual([normalisation.section.id, normalisation.standards, ui.section.id, ui.standards], ['QP1', 2, 'QP2', 1])
  assert.deepEqual(normalisation.cells.map(cell => [cell.excluded, cell.score.kind === 'score' ? cell.score.percent : '—']), [[false, 75], [false, 25], [false, '—']])
  assert.deepEqual(ui.cells.map(cell => [cell.excluded, cell.score.kind === 'score' ? cell.score.percent : '—']), [[false, 100], [true, '—'], [false, '—']])
})

test('a section has one row per tool and one column per standard, one mark per model', () => {
  const view = sectionView(DATA, 'qp', 'QP1')
  assert.deepEqual(view.standards.map(standard => standard.code), ['QP1.0', 'QP1.1'])
  assert.deepEqual(view.rows.map(row => row.tool.id), ['alpha', 'beta', 'gamma'])
  assert.deepEqual(view.rows.map(row => row.marks.map(symbols)), [[['Y', 'Y'], ['N†', 'Y']], [['N', 'N'], ['NA', 'Y']], [['—', '—'], ['—', '—']]])
  assert.equal(view.rows[0].marks[1][0].report, 'reviews/alpha/normalisation/codex-gpt/report.md')
  assert.equal(view.rows[0].score.percent, 75)
  assert.deepEqual(view.rows[0].reasons[1].map(reason => [reason.model.label, reason.verdict, reason.disputed]), [['codex-gpt', 'N', true], ['pi-qwen', 'Y', false]])
  assert.deepEqual(view.rows[2].reasons, [[], []])
  assert.deepEqual(sectionView(DATA, 'general', 'G1').rows[0].marks.map(symbols)[0], ['Y', 'N'])
  assert.throws(() => sectionView(DATA, 'qp', 'G1'), /No section G1 in chapter qp/)
})

test('a cell\'s consensus is the verdict of more than half its models, else a split', () => {
  const model = { label: 'm', short: 'm', name: 'm' }
  const marks = (...verdicts) => verdicts.map(verdict => verdict === null
    ? { kind: 'missing', model }
    : { kind: 'verdict', model, symbol: verdict, verdict, disputed: false, report: 'r' })
  assert.deepEqual(consensus(marks('Y', 'Y', 'Y', 'Y')), { kind: 'agreed', verdict: 'Y', votes: 4, total: 4, unanimous: true })
  assert.deepEqual(consensus(marks('N', 'Y', 'N', 'N')), { kind: 'agreed', verdict: 'N', votes: 3, total: 4, unanimous: false })
  assert.deepEqual(consensus(marks('NA', null, 'NA')), { kind: 'agreed', verdict: 'NA', votes: 2, total: 2, unanimous: true })
  assert.deepEqual(consensus(marks('N', 'Y', 'Y', 'N')),
    { kind: 'split', counts: [{ verdict: 'Y', votes: 2 }, { verdict: 'N', votes: 2 }], total: 4 })
  assert.deepEqual(consensus(marks('NA', 'N', 'Y')),
    { kind: 'split', counts: [{ verdict: 'Y', votes: 1 }, { verdict: 'N', votes: 1 }, { verdict: 'NA', votes: 1 }], total: 3 })
  assert.equal(consensus(marks(null, null)), null)
  assert.equal(consensus([]), null)
})

test('a section gives each tool\'s standard cells their consensus', () => {
  const view = sectionView(DATA, 'qp', 'QP1')
  const split = { kind: 'split', counts: [{ verdict: 'Y', votes: 1 }, { verdict: 'N', votes: 1 }], total: 2 }
  assert.deepEqual(view.rows.map(row => row.consensus), [
    [{ kind: 'agreed', verdict: 'Y', votes: 2, total: 2, unanimous: true }, split],
    [{ kind: 'agreed', verdict: 'N', votes: 2, total: 2, unanimous: true },
      { kind: 'split', counts: [{ verdict: 'Y', votes: 1 }, { verdict: 'NA', votes: 1 }], total: 2 }],
    [null, null]
  ])
})

test('a section a tool excludes is shown with its verdicts, marked as excluded', () => {
  const view = sectionView(DATA, 'qp', 'QP2')
  assert.deepEqual(view.rows.map(row => row.excluded), [false, true, false])
  assert.deepEqual(view.rows.map(row => row.marks.map(symbols)), [[['Y', '—']], [['Y†', '—']], [['—', '—']]])
})

test('a section lists its features per tool; the chapter its proposed features and defects', () => {
  const view = sectionView(DATA, 'qp', 'QP1')
  const [median] = view.features
  assert.deepEqual(median, catalogFeatures(DATA, '', 'QP1')[0].features[0])
  assert.deepEqual(featureDetails(median), [
    ['Review scope', 'Centre on the median.'],
    ['Why disputed?', 'Assumes few changes.'],
    ['DOI', '10.1/x'],
    ['PSI draft term', 'MedianNormalization · exact · psi/T1'],
    ['Feature ID', 'median']
  ])
  assert.deepEqual(view.rows.map(row => row.features.map(marks => marks.map(mark => mark.kind))), [[['found', 'unclear']], [['not found', 'found']], [['missing', 'missing']]])
  assert.deepEqual(view.rows[0].defects.map(defects => defects.map(defect => defect.summary)), [[], ['Drops NA silently.']])
  assert.deepEqual(sectionView(DATA, 'qp', 'QP2').features, [])
  const chapter = chapterView(DATA, 'qp')
  assert.deepEqual(chapter.proposed, ['robust z-score'])
  assert.deepEqual(chapter.proposedRows[0].marks[0].map(mark => mark.kind), ['found', 'missing'])
  assert.deepEqual(chapter.defects.map(defect => [defect.tool.id, defect.run, defect.standard, defect.summary]),
    [['alpha', 'Normalisation', null, 'Docs say mean.'], ['alpha', 'Normalisation', 'QP1.1', 'Drops NA silently.']])
})

test('Downloads is a main tab and Configuration groups the review settings and disagreements', () => {
  const overview = navigation(DATA, { view: 'overview', model: null })
  assert.deepEqual(overview.primary.map(tab => tab.label),
    ['Overview', 'Repositories', 'Comparison', 'Features', 'Reviews', 'Downloads', 'Configuration'])
  assert.deepEqual(overview.primary[5].route, { view: 'downloads' })
  assert.deepEqual(navigation(DATA, { view: 'downloads' }).configuration, [])
  assert.equal(overview.primary[3].route.mode, 'matrix')
  assert.deepEqual(overview.configuration, [])
  const config = navigation(DATA, overview.primary.at(-1).route)
  assert.deepEqual(config.configuration.map(tab => tab.route.view), ['chapters', 'tools', 'prompts', 'tables', 'disagreements'])
  for (const { route } of config.configuration) {
    const tabs = navigation(DATA, route)
    assert.deepEqual(tabs.configuration, config.configuration)
    assert.deepEqual(tabs.primary.filter(tab => tab.route.view === route.view).map(tab => tab.label), ['Configuration'])
  }
})

test('disagreements list the standards where a tool\'s models differ or an adversary disputed, most tools first', () => {
  const rows = disagreementRows(DATA)
  assert.deepEqual(rows.map(row => [row.code, row.count, row.tools]), [['QP1.1', 2, 'Beta, Alpha'], ['G1.0', 1, 'Alpha'], ['QP2.0', 1, 'Beta']])
  assert.deepEqual(rows[0], {
    code: 'QP1.1',
    label: 'Retention of raw values',
    source: '#/chapters/qp?line=12',
    chapter: 'QP',
    chapterId: 'qp',
    section: 'QP1 · Normalisation',
    sectionId: 'QP1',
    count: 2,
    tools: 'Beta, Alpha',
    links: [
      { title: 'Beta', href: '#/comparison/qp?section=QP1&tool=beta&standard=QP1.1' },
      { title: 'Alpha', href: '#/comparison/qp?section=QP1&tool=alpha&standard=QP1.1' }
    ]
  })
})

test('reviews list one row per review with its run and verdict counts', () => {
  const [first] = reviewRows(DATA)
  assert.deepEqual(first, {
    tool: 'Alpha',
    run: 'Normalisation',
    model: 'gpt',
    harness: 'codex 0.1',
    y: 1,
    n: 1,
    na: 0,
    checkedBy: 'Qwen: QP1.1',
    report: 'reviews/alpha/normalisation/codex-gpt/report.md'
  })
  assert.equal(reviewRows(DATA).length, 8)
  const groups = defectGroups(DATA)
  assert.deepEqual(groups.map(group => group.tool.id), ['alpha'])
  assert.equal(groups[0].items[0].run, 'Normalisation')
  assert.deepEqual(groups[0].items.map(item => item.standard), [null, 'QP1.1'])
})

test('a tool page names its chapters, its excluded sections and the sections its components are read for', () => {
  const beta = toolPage(DATA, 'beta')
  assert.deepEqual(beta.chapters, ['QPDA standards'])
  assert.deepEqual(beta.excluded, ['QP2 · UI'])
  assert.equal(beta.components[0].repository, 'https://github.com/example/beta')
  assert.equal(beta.components[0].sections, 'All runs')
  assert.equal(beta.stats[0].commits, '—')
  assert.equal(beta.yamlUrl, 'https://github.com/wolski/qpda-partlist-review/blob/abcdef1234567/tools/beta.yaml')
  const alpha = toolPage(DATA, 'alpha')
  assert.deepEqual([alpha.chapters, alpha.excluded], [['General standards', 'QPDA standards'], []])
  assert.equal(alpha.components[0].sections, 'QP1 · Normalisation')
  assert.deepEqual(toolList(DATA).map(tool => tool.id), ['alpha', 'beta', 'gamma'])
})

test('the repositories view lists every tool\'s repositories with its citations, tools alphabetically', () => {
  const groups = repositoryGroups(DATA)
  assert.deepEqual(groups.map(group => group.tool.id), ['alpha', 'beta', 'gamma'])
  assert.deepEqual(groups[0].citations, [{ doi: '10.1/alpha', count: 12 }])
  assert.deepEqual(groups[0].stats, toolPage(DATA, 'alpha').stats)
  assert.equal(groups[1].stats[0].commits, '—')
})

test('the catalog lists features by section, filtered by section and by every word of the search', () => {
  assert.deepEqual(queryWords('  MedianNormalization  scaling '), ['median', 'normalization', 'scaling'])
  assert.deepEqual(catalogFeatures(DATA, 'median scaling', '').map(group => group.section.id), ['QP1'])
  assert.deepEqual(catalogFeatures(DATA, 'normalisation', 'QP1').map(group => group.section.id), ['QP1'])
  assert.deepEqual(catalogFeatures(DATA, 'median', 'QP2'), [])
  assert.deepEqual(catalogFeatures(DATA, 'disputed', '').map(group => group.features.length), [1])
  assert.deepEqual(catalogFeatures(DATA, 'standard', ''), [])
  assert.equal(catalogFeatures(DATA, '', '')[0].features[0].references[0].term.label, 'MedianNormalization')
  assert.deepEqual(featureSections(DATA).map(group => [group.chapter.id, ids(group.sections)]), [['qp', ['QP1']]])
  assert.deepEqual(catalogTerms(DATA, 'quantiles').map(entry => entry.term.id), ['T2'])
})

test('feature hints distinguish sample counts and intensity cutoffs without changing the review scope', () => {
  const details = id => Object.fromEntries(featureDetails({
    feature: { id, description: 'Original scope.', class: 'standard', references: [], prepaired_row: 'Filtering' },
    references: []
  }))
  const counts = details('overall_detection_filter')
  assert.equal(counts['Review scope'], 'Original scope.')
  assert.equal(counts.PrePAIReD, 'Filtering')
  assert.match(counts.Example, /3 of 10 samples/)
  assert.match(details('group_detection_filter').Example, /separately in each group/)
  assert.match(details('sample_detection').Example, /features in each sample/)
  assert.match(details('minimum_intensity_threshold').Example, /each measured intensity/)
  assert.equal(details('unrelated').Example, undefined)
})

test('feature cells distinguish disputed methods from conflicting evidence for one tool', () => {
  const section = DATA.sections.find(s => s.id === 'QP1')
  const [feature] = section.features
  assert.equal(feature.class, 'disputed')
  const cell = id => featureCell(DATA, section, feature, DATA.tools.find(t => t.id === id))
  const alpha = cell('alpha')
  assert.equal(alpha.status, 'found')
  assert.equal(alpha.contested, false)
  assert.deepEqual(alpha.evidence.map(e => [e.reviewer, e.finding.status]), [['gpt', 'found'], ['Qwen', 'unclear']])
  assert.equal(cell('beta').status, 'found')
  assert.equal(cell('beta').contested, true)
  assert.deepEqual(cell('gamma'), { status: 'missing', contested: false, evidence: [] })
})

test('feature cells keep unclear, negative and challenged findings distinct', () => {
  const data = structuredClone(DATA)
  const section = data.sections.find(s => s.id === 'QP1')
  const tool = data.tools.find(t => t.id === 'alpha')
  const cell = () => featureCell(data, section, section.features[0], tool)
  const [first, second] = cell().evidence
  first.finding.false_claim = true
  assert.equal(cell().contested, true)
  first.finding.false_claim = false
  first.finding.status = 'not found'
  assert.equal(cell().status, 'unclear')
  assert.equal(cell().contested, false)
  second.finding.status = 'not found'
  assert.equal(cell().status, 'not found')
  assert.equal(cell().contested, false)
})

test('the matrix ignores proposals, other runs and tools outside the chapter', () => {
  const section = DATA.sections.find(s => s.id === 'QP1')
  const tool = DATA.tools.find(t => t.id === 'alpha')
  const [feature] = section.features
  assert.equal(featureCell(DATA, section, { ...feature, label: 'robust z-score' }, tool).status, 'missing')
  assert.equal(featureCell(DATA, { ...section, id: 'QP2' }, feature, tool).status, 'missing')
  assert.equal(featureCell(DATA, section, feature, { ...tool, chapters: ['general'] }).status, 'out of scope')
})

test('a config table gives one object per row, keyed by its columns', () => {
  const standards = configTable(DATA, 'standards')
  assert.equal(tableLabel(standards), 'standards.tsv')
  assert.deepEqual(tableRows(standards)[1], { code: 'QP2.0', section: 'QP2', label: 'Export of settings', location: 'config/standards/qp.md#L24' })
  assert.equal(configTable(DATA, 'nowhere'), undefined)
})

test('a run\'s prompts give each review its version, and the chosen review\'s prompt as sent', () => {
  const view = promptsView(DATA, 'normalisation', 'beta', 'pi-qwen')
  assert.deepEqual(view.versions.map(prompt => prompt.id), ['normalisation-1', 'normalisation-2'])
  assert.deepEqual(view.models.map(model => model.label), ['codex-gpt', 'pi-qwen'])
  assert.deepEqual(view.rows.map(row => [row.tool.id, row.cells.map(cell => cell?.version ?? null)]), [['alpha', [1, 2]], ['beta', [1, 1]]])
  assert.deepEqual([view.chosen.tool.id, view.chosen.model.label, view.chosen.version], ['beta', 'pi-qwen', 1])
  assert.equal(view.chosen.text, 'Tool: beta\n\n<file path="SKILL.md">\nv1\n</file>\n')
  assert.equal(promptsView(DATA, 'normalisation', null, null).chosen.review.tool, 'alpha')
  assert.equal(promptsView(DATA, 'tracing', null, null).chosen, null)
  assert.throws(() => promptsView(DATA, 'nowhere', null, null), /No run nowhere/)
})

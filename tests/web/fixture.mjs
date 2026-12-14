// A small export in the structure of schema/qpdac.schema.json: chapters general (sections G1, G2)
// and qp (QP1, QP2), three tools, two models. beta is reviewed in qp only and leaves QP2 out of
// its scores; gamma has no review. alpha's models disagree on G1.0 and QP1.1, beta's on QP1.1,
// and an adversary disputed beta's verdict on QP2.0.

const verdict = (standard, value, disputed = false) => ({ standard, verdict: value, reason: `${standard} reason`, disputed })

const finding = (label, status, extra = {}) => ({
  label,
  status,
  proposed: false,
  name: status === 'found' ? 'normalise' : null,
  implementation: status === 'found' ? 'normalise(method = "median")' : '',
  evidence: status === 'found' ? 'https://example.org/code#L1' : '',
  documentation: '',
  note: status === 'unclear' ? 'two readings' : '',
  false_claim: false,
  ...extra
})

const review = (tool, run, label, verdicts, { features = [], defects = [], adversaries = [], prompt = `${run}-1` } = {}) => ({
  tool,
  run,
  label,
  harness: 'codex 0.1',
  effort: null,
  report: `reviews/${tool}/${run}/${label}/report.md`,
  task: `Tool: ${tool}`,
  prompt,
  verdicts,
  features,
  defects,
  adversaries
})

const score = (model, tool, chapter, Y, N, NA, section = null) => {
  const votes = Y + N + NA
  return { model, tool, chapter, section, ticks: Y, votes, counts: { Y, N, NA }, percent: Math.floor(100 * Y / votes + 0.5), level: Math.min(4, Math.floor(5 * Y / votes)) }
}

const tool = (id, title, chapters, excluded = [], sections = null) => ({
  id,
  title,
  chapters,
  excluded_sections: excluded,
  yaml: `tool: ${id}\n`,
  profiled_on: null,
  papers: [{ doi: `10.1/${id}`, cited_by: id === 'alpha' ? 12 : null }],
  components: [{ name: `${id}lib`, repository: `https://github.com/example/${id}.git`, version: 'v1.0.0', licence: 'MIT', language: 'R', sections, profile: null }]
})

const section = (id, chapter, title, location, standards, features = []) => ({ id, chapter, title, location, standards, features })

const standard = (code, section, label, location) => ({ code, section, label, location })

export const DATA = {
  format: 10,
  title: 'QPDAC',
  repository: 'https://github.com/wolski/qpda-partlist-review',
  build: { commit: 'abcdef1234567', dirty: false, generated: '2026-12-10T17:00:00Z' },
  standards_source: { url: 'https://stats-devguide.ropensci.org/standards.html', repository: 'r', commit: 'c' },
  chapters: [
    { id: 'general', title: 'General standards', short_title: 'General', source: 'rOpenSci', location: 'config/standards/general.md#L1', sections: ['G1', 'G2'], text: '## General standards\n' },
    { id: 'qp', title: 'QPDA standards', short_title: 'QP', source: 'QPDA', location: 'config/standards/qp.md#L1', sections: ['QP1', 'QP2'], text: '## QPDA standards\n' }
  ],
  sections: [
    section('G1', 'general', 'Documentation', 'config/standards/general.md#L5', ['G1.0', 'G1.1']),
    section('G2', 'general', 'Input structures', 'config/standards/general.md#L20', ['G2.0']),
    section('QP1', 'qp', 'Normalisation', 'config/standards/qp.md#L7', ['QP1.0', 'QP1.1'], [
      { id: 'median', label: 'median centring', description: 'Centre on the median.', prepaired_row: null, class: 'disputed', caution: 'Assumes few changes.', references: ['10.1/x'], terms: [{ snapshot: 'psi', id: 'T1', relation: 'exact' }] }
    ]),
    section('QP2', 'qp', 'UI', 'config/standards/qp.md#L22', ['QP2.0'])
  ],
  standards: [
    standard('G1.0', 'G1', 'Primary reference', 'config/standards/general.md#L7'),
    standard('G1.1', 'G1', 'Statistical terminology', 'config/standards/general.md#L8'),
    standard('G2.0', 'G2', 'Input assertions', 'config/standards/general.md#L22'),
    standard('QP1.0', 'QP1', 'Reference per method', 'config/standards/qp.md#L9'),
    standard('QP1.1', 'QP1', 'Retention of raw values', 'config/standards/qp.md#L12'),
    standard('QP2.0', 'QP2', 'Export of settings', 'config/standards/qp.md#L24')
  ],
  runs: [
    { id: 'general_docs', chapter: 'general', title: 'Documentation and input', sections: ['G1', 'G2'] },
    { id: 'normalisation', chapter: 'qp', title: 'Normalisation', sections: ['QP1'] },
    { id: 'ui', chapter: 'qp', title: 'UI', sections: ['QP2'] },
    { id: 'tracing', chapter: 'qp', title: 'Tracing', sections: ['QP2'] }
  ],
  tables: [
    { id: 'chapters', path: 'config/chapters.tsv', columns: ['id', 'title', 'short_title', 'prefix', 'source', 'location'], rows: [['general', 'General standards', 'General', 'G', 'rOpenSci', 'config/standards/general.md#L1'], ['qp', 'QPDA standards', 'QP', 'QP', 'QPDA', 'config/standards/qp.md#L1']] },
    { id: 'standards', path: 'config/standards.tsv', columns: ['code', 'section', 'label', 'location'], rows: [['G1.0', 'G1', 'Primary reference', 'config/standards/general.md#L7'], ['QP2.0', 'QP2', 'Export of settings', 'config/standards/qp.md#L24']] }
  ],
  vocabularies: [{
    id: 'psi',
    title: 'PSI snapshot',
    source_url: 'https://example.org/psi',
    path: 'config/vocabularies/psi.tsv',
    terms: [
      { id: 'T1', label: 'MedianNormalization', branch: 'Normalization', parents: '', synonyms: 'median scaling', definition: 'Scales by the median.', psi_ms_relation: 'novel', psi_ms_anchor_id: 'MS:1', psi_ms_anchor_label: 'normalization' },
      { id: 'T2', label: 'QuantileNormalization', branch: 'Normalization', parents: '', synonyms: '', definition: 'Matches quantiles.', psi_ms_relation: 'related', psi_ms_anchor_id: '', psi_ms_anchor_label: '' }
    ]
  }],
  models: [
    { label: 'codex-gpt', name: 'codex/gpt', model: 'gpt', short: 'gpt' },
    { label: 'pi-qwen', name: 'pi/local-qwen/Qwen', model: 'local-qwen/Qwen', short: 'Qwen' }
  ],
  tools: [
    tool('beta', 'Beta', ['qp'], ['QP2']),
    tool('gamma', 'gamma suite', ['general', 'qp']),
    tool('alpha', 'Alpha', ['general', 'qp'], [], ['QP1'])
  ],
  prompts: [
    { id: 'general_docs-1', run: 'general_docs', text: '<file path="SKILL.md">\nv1\n</file>\n' },
    { id: 'normalisation-1', run: 'normalisation', text: '<file path="SKILL.md">\nv1\n</file>\n' },
    { id: 'normalisation-2', run: 'normalisation', text: '<file path="SKILL.md">\nv2\n</file>\n' },
    { id: 'ui-1', run: 'ui', text: '<file path="SKILL.md">\nv1\n</file>\n' }
  ],
  reviews: [
    review('alpha', 'normalisation', 'codex-gpt', [verdict('QP1.0', 'Y'), verdict('QP1.1', 'N', true)], {
      features: [finding('median centring', 'found'), finding('robust z-score', 'found', { proposed: true, name: 'robscale' })],
      defects: [{ summary: 'Docs say mean.', evidence: 'https://example.org/code#L2', standard: null }, { summary: 'Drops NA silently.', evidence: 'https://example.org/code#L9', standard: 'QP1.1' }],
      adversaries: [{ label: 'pi-qwen', model: 'local-qwen/Qwen', report: 'reviews/alpha/normalisation/codex-gpt/adversary/pi-qwen/adversary.md', findings: ['QP1.1'] }]
    }),
    review('alpha', 'normalisation', 'pi-qwen', [verdict('QP1.0', 'Y'), verdict('QP1.1', 'Y')], { features: [finding('median centring', 'unclear')], prompt: 'normalisation-2' }),
    review('beta', 'normalisation', 'codex-gpt', [verdict('QP1.0', 'N'), verdict('QP1.1', 'NA')], { features: [finding('median centring', 'not found')] }),
    review('beta', 'normalisation', 'pi-qwen', [verdict('QP1.0', 'N'), verdict('QP1.1', 'Y')], { features: [finding('median centring', 'found')] }),
    review('alpha', 'ui', 'codex-gpt', [verdict('QP2.0', 'Y')]),
    review('beta', 'ui', 'codex-gpt', [verdict('QP2.0', 'Y', true)]),
    review('alpha', 'general_docs', 'codex-gpt', [verdict('G1.0', 'Y'), verdict('G1.1', 'NA'), verdict('G2.0', 'N')]),
    review('alpha', 'general_docs', 'pi-qwen', [verdict('G1.0', 'N'), verdict('G1.1', 'NA'), verdict('G2.0', 'N')])
  ],
  // beta's verdicts on QP2, which its entry excludes, are left out of its scores.
  scores: [
    score(null, 'alpha', null, 5, 4, 2),
    score(null, 'alpha', 'general', 1, 3, 2),
    score(null, 'alpha', 'qp', 4, 1, 0),
    score(null, 'alpha', 'qp', 3, 1, 0, 'QP1'),
    score(null, 'alpha', 'qp', 1, 0, 0, 'QP2'),
    score(null, 'beta', null, 1, 2, 1),
    score(null, 'beta', 'qp', 1, 2, 1),
    score(null, 'beta', 'qp', 1, 2, 1, 'QP1'),
    score('pi-qwen', 'alpha', null, 2, 2, 1),
    score('pi-qwen', 'alpha', 'general', 0, 2, 1),
    score('pi-qwen', 'alpha', 'qp', 2, 0, 0),
    score('pi-qwen', 'beta', null, 1, 1, 0),
    score('pi-qwen', 'beta', 'qp', 1, 1, 0)
  ]
}

import { html, nothing } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { heatmap, levelRange, SCORE_LEVELS, tiles } from '../projections/overview.js'
import type { Cell } from '../projections/overview.js'
import { reportPage } from '../links.js'
import { improvements } from '../projections/sets.js'
import { scoreBadge } from '../render/score.js'
import { routeHash } from '../routes.js'
import type { Coverage, ScopedExport } from '../types.js'

import { presentation } from '../directory.js'

function score (cell: Cell, href: string, coverage?: Coverage, total = false): TemplateResult {
  const count = coverage ? html`<small class="coverage" title="${coverage.checks} adversary checks">${coverage.completed}/${coverage.expected} reviews</small>` : nothing
  switch (cell.kind) {
    case 'score': return html`<td class="score-cell">${scoreBadge(cell, href, total)}${count}</td>`
    case 'out': return html`<td class="out-of-scope" title="The tool entry does not review this chapter">Out of scope</td>`
    case 'missing': return html`<td class="missing" title="No eligible score yet">—${count}</td>`
  }
}

function standardCount (count: number): string {
  return `${count.toLocaleString('en')} ${count === 1 ? 'standard' : 'standards'}`
}

function references (data: ScopedExport, model: string | null, selected?: string): TemplateResult | typeof nothing {
  const refs = data.comparison.members.filter(m => m.role === 'reference')
  const members = data.comparison.members.filter(m => m.role === 'member')
  const member = members.find(m => m.tool === selected)?.tool ?? members[0]?.tool
  if (!refs.length || !member) return nothing
  const title = (id: string) => data.tools.find(t => t.id === id)?.title ?? id
  const flags = model ? improvements(data, member, model) : []
  return html`<section class="benchmark">
    <h3>Potential improvements</h3>
    <nav class="segments" aria-label="Member to compare">
      ${members.map(m => html`<a aria-current=${String(m.tool === member)}
        href=${routeHash({ view: 'overview', member: m.tool, model })}>${title(m.tool)}</a>`)}
    </nav>
    <p>A standard appears here when the same reviewer gives ${title(member)} N and every reference Y.
      See the original reviews for ${refs.map((ref, i) => html`${i === 0 ? '' : i === refs.length - 1 ? ' and ' : ', '}${ref.review_url
        ? html`<a href=${ref.review_url}>${title(ref.tool)}</a>` : title(ref.tool)}`)}.</p>
    ${!model ? html`Choose one reviewer above to compare verdicts.` : !flags.length
      ? html`No standards meet this rule with the available reviews.`
      : flags.map(({ standard, evidence }) => html`<details>
          <summary>${standard.code} ${standard.label}${evidence.some(e => e.verdict.disputed) ? ' · disputed' : ''}</summary>
          ${evidence.map(({ tool, review, verdict }) => html`<p>
            <a href=${reportPage(review.report)}>${tool.title}</a> <strong>${verdict.verdict}</strong> ${verdict.reason}
            ${verdict.disputed ? review.adversaries.map(check => html`<a href=${reportPage(check.report)}>Disputed by ${check.model}</a>`) : nothing}
          </p>`)}
        </details>`)}
  </section>`
}

/** Tiles, the model picker and the heatmap of the share of standards met per tool and chapter. */
export function overviewView (data: ScopedExport, model: string | null, member?: string): TemplateResult {
  const coverage = data.comparison.coverage.filter(c => c.model === model)
  const overall = coverage.filter(c => c.chapter === null)
  const count = (tool: string, chapter: string | null) => coverage.find(c => c.tool === tool && c.chapter === chapter)
  const map = heatmap(data, model)
  const legend = Array.from({ length: SCORE_LEVELS }, (_, level) => html`<span class="score" data-level=${level}>${levelRange(level)}</span>`)
  return html`
    <section class="overview">
      <p class="tagline">${presentation.get(data.comparison.id)?.question ?? data.comparison.question}</p>
      <p>Each score shows the share of standards met, Y / (Y + N + NA), with the Y · N · NA counts underneath.
        Coverage counts eligible reviews out of those expected. Select a chapter to inspect the evidence.</p>
      <div class="tiles">
        ${tiles(data).map(tile => html`<div><span>${tile.label}</span><strong>${tile.value.toLocaleString('en')}</strong></div>`)}
      </div>
      <nav class="segments" aria-label="Reviewer models">
        <a href=${routeHash({ view: 'overview', model: null, member })} aria-current=${String(model === null)}>All models</a>
        ${data.reviewers.map(item => html`<a href=${routeHash({ view: 'overview', model: item.label, member })} aria-current=${String(model === item.label)}
          title=${`${item.harness}/${item.model}`}>${item.model.split('/').at(-1)}</a>`)}
      </nav>
      <p class="legend">${overall.reduce((n, c) => n + c.completed, 0)}/${overall.reduce((n, c) => n + c.expected, 0)} reviews
        · ${overall.reduce((n, c) => n + c.checks, 0)} adversary checks · Share of standards met ${legend}</p>
      <div class="table-scroll">
        <table class="heatmap">
          <thead>
            <tr>
              <th scope="col">Tool</th>
              <th scope="col"><span class="chapter-label">Overall</span>
                <span class="chapter-title">${map.columns.length === 1 ? 'One chapter' : `All ${map.columns.length} chapters`}</span>
                <small>${standardCount(map.standards)}</small></th>
              ${map.columns.map(column => html`<th scope="col">
                <a class="chapter-label" href=${routeHash({ view: 'comparison', chapter: column.chapter, section: null, tool: null })}
                  title=${`Sections: ${column.sections.join(' · ')}`}>${column.label}</a>
                <span class="chapter-title">${column.title}</span>
                <small>${column.source} · ${standardCount(column.standards)}</small></th>`)}
              ${model === null ? html`<th scope="col">Cited by</th>` : nothing}
            </tr>
          </thead>
          <tbody>
            ${map.rows.map(row => html`
              <tr>
                <th scope="row">
                  <a href=${routeHash({ view: 'tools', tool: row.tool.id })}>${row.tool.title}</a>
                  ${model === null && row.models > 0 ? html`<span class="models">${row.models} ${row.models === 1 ? 'model' : 'models'}</span>` : nothing}
                </th>
                ${score(row.overall, routeHash({ view: 'tools', tool: row.tool.id }), count(row.tool.id, null), true)}
                ${row.chapters.map((cell, index) => score(cell, routeHash({ view: 'comparison', chapter: map.columns[index]?.chapter ?? '', section: null, tool: row.tool.id }), count(row.tool.id, map.columns[index]?.chapter ?? null)))}
                ${model === null
                  ? html`<td class="citations">${row.citations.length === 0
                    ? '—'
                    : row.citations.map((citation, index) => html`${index > 0 ? ' + ' : ''}<a href="https://doi.org/${citation.doi}" title=${citation.doi}>${citation.count.toLocaleString('en')}</a>`)}</td>`
                  : nothing}
              </tr>`)}
          </tbody>
        </table>
      </div>
      ${references(data, model, member)}
      ${data.issues.length ? html`<details class="note"><summary>${data.issues.length} excluded review records</summary>
        <ul>${data.issues.map(issue => html`<li><code>${issue.path}</code> — ${issue.reason}</li>`)}</ul>
      </details>` : nothing}
      <details class="note">
        <summary>How the score is computed</summary>
        <p>A chapter's score is the share Y / (Y + N + NA) of the verdicts on its standards over all its runs, as
          rOpenSci computes it; <em>Overall</em> takes the verdicts of every chapter the tool is reviewed in. For
          example, Y Y N for one standard gives 2/3; NA counts in the denominator. The counts under each share are
          Y · N · NA. <em>All models</em> pools the verdicts of every model; a single model ranks tools by its own
          share.</p>
        <p>Tools reviewed by more models have more verdicts, so compare shares, not counts. Each column heading
          gives the chapter's full title, the source of its standards and how many it has; hover a chapter's name to
          see its sections.</p>
        <p>Verdicts on the sections a tool's entry excludes are left out of its scores; the Comparison still shows them,
          marked as excluded. Chapters a tool is not reviewed in are out of scope and skipped reviews contribute no
          votes. Disputed Y verdicts still count. An em dash (—) marks missing data. Citation counts come from
          OpenAlex.</p>
      </details>
    </section>
  `
}

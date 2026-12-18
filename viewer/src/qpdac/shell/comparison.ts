import { html, nothing } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { reportPage, standardSource } from '../links.js'
import { chapterView, sectionView, SYMBOLS } from '../projections/comparison.js'
import type { ChapterDefect, ChapterView, Consensus, FeatureMark, Mark, SectionView, ToolRow } from '../projections/comparison.js'
import type { Cell } from '../projections/overview.js'
import { sourceText } from '../render/chapter-markdown.js'
import { featureClassMark, featureLabel } from '../render/feature-class.js'
import { scoreBadge } from '../render/score.js'
import { routeHash } from '../routes.js'
import type { Export, Tool, VerdictValue } from '../types.js'

const DISPUTED = '†'

/** The key of a tool's opened reasons for a standard. */
export function openKey (tool: string, standard: string): string {
  return `${tool} ${standard}`
}

function verdictClass (verdict: VerdictValue): string {
  return `verdict-${verdict === 'NA' ? 'nc' : verdict === 'Y' ? 'met' : 'unmet'}`
}

function mark (item: Mark): TemplateResult {
  if (item.kind === 'missing') return html`<span class="mark missing" title="${item.model.short}: no review yet">—</span>`
  return html`<span class="mark ${verdictClass(item.verdict)}"
    title="${item.model.short}: ${item.verdict}${item.disputed ? ', disputed by an adversary review' : ''}">${item.symbol}${item.disputed ? DISPUTED : ''}</span>`
}

/** The majority verdict and how many models give it: filled when all agree, outlined when most do, or "split". */
function consensusChip (agreed: Consensus | null): TemplateResult | typeof nothing {
  if (agreed === null) return nothing
  const models = (count: number): string => `${count} ${count === 1 ? 'model' : 'models'}`
  if (agreed.kind === 'split') {
    const counts = agreed.counts.map(count => `${SYMBOLS[count.verdict]} ${count.votes}`)
    return html`<span class="consensus split-verdict" data-agreement="split"
      title="No majority among ${models(agreed.total)}: ${counts.join(', ')}">split <small>${counts.join(' · ')}</small></span>`
  }
  return html`<span class="consensus ${verdictClass(agreed.verdict)}" data-agreement=${agreed.unanimous ? 'all' : 'most'}
    title="${agreed.votes} of ${models(agreed.total)}: ${agreed.verdict}">${SYMBOLS[agreed.verdict]} <small>${agreed.votes}/${agreed.total}</small></span>`
}

function featureMark (item: FeatureMark): TemplateResult {
  switch (item.kind) {
    case 'missing': return html`<span class="mark missing" title="${item.model.short}: no review yet">—</span>`
    case 'found': return html`<a class="mark found" href=${item.evidence} target="_blank"
      title="${item.model.short}: found${item.falseClaim ? ', a false claim according to an adversary review' : ''}"><code>${item.name}</code>${item.falseClaim ? DISPUTED : ''}</a>`
    default: return html`<a class="mark absent" href=${reportPage(item.report)} target="_blank"
      title="${item.model.short}: ${item.kind}${item.note ? ` (${item.note})` : ''}">${item.kind === 'unclear' ? '?' : 'no'}</a>`
  }
}

function score (cell: Cell): TemplateResult {
  return cell.kind === 'score' ? scoreBadge(cell, null) : html`<span class="missing" title="No score yet">—</span>`
}

function toolCell (tool: Tool, excluded: boolean, section: string | null): TemplateResult {
  return html`<th scope="row" class="tool"><a href=${routeHash({ view: 'tools', tool: tool.id })}>${tool.title}</a>
    ${excluded ? html`<span class="excluded-label" title="${tool.title}'s entry leaves ${section ?? 'this section'} out of its scores">excluded</span>` : nothing}</th>`
}

/** One defect: tool, run, model's report, the standard it names, summary and evidence. */
function defectItem (defect: ChapterDefect): TemplateResult {
  return html`<li><strong>${defect.tool.title}</strong>, ${defect.run},
    <a href=${reportPage(defect.report)} target="_blank">${defect.model.short}</a>: ${defect.standard ? `${defect.standard} ` : ''}${defect.summary}
    ${/^https?:\/\/\S+$/.test(defect.evidence) ? html`(<a href=${defect.evidence} target="_blank">evidence</a>)` : html`(evidence: ${defect.evidence})`}</li>`
}

/** The chapter at a glance: one row per tool, its chapter score and its score in each section. */
function allSections (data: Export, view: ChapterView, chosen: string | null): TemplateResult {
  const { chapter } = view
  return html`
    <div class="table-scroll">
      <table class="matrix transposed">
        <thead><tr>
          <th scope="col" class="tool">Tool</th>
          <th scope="col" class="pinned-score">${chapter.short_title}</th>
          ${view.sections.map(summary => html`<th scope="col" title=${sourceText(data.chapters, summary.section)}>
            <a href=${routeHash({ view: 'comparison', chapter: chapter.id, section: summary.section.id, tool: chosen })}>${summary.section.id}</a>
            <small>${summary.section.title} · ${summary.standards}</small></th>`)}
        </tr></thead>
        <tbody>${view.tools.map(({ tool, score: chapterScore }, index) => html`
          <tr class=${tool.id === chosen ? 'chosen' : ''}>
            ${toolCell(tool, false, null)}
            <td class="pinned-score">${score(chapterScore)}</td>
            ${view.sections.map(summary => {
              const cell = summary.cells[index]
              return html`<td class=${cell?.excluded ? 'excluded' : ''}>${cell?.excluded
                ? html`<span class="excluded-label" title="${tool.title}'s entry leaves ${summary.section.id} out of its scores">excluded</span>`
                : score(cell?.score ?? { kind: 'missing' })}</td>`
            })}
          </tr>`)}
        </tbody>
      </table>
    </div>

    ${view.proposed.length > 0
      ? html`<details class="note"><summary>Features proposed by the reviews: ${view.proposed.length}</summary>
          <div class="table-scroll">
            <table class="matrix transposed features">
              <thead><tr><th scope="col" class="tool">Tool</th>${view.proposed.map(label => html`<th scope="col">${label}</th>`)}</tr></thead>
              <tbody>${view.proposedRows.map(row => html`<tr>${toolCell(row.tool, false, null)}
                ${row.marks.map(marks => html`<td>${marks.map(featureMark)}</td>`)}</tr>`)}</tbody>
            </table>
          </div></details>`
      : nothing}

    <details class="note">
      <summary>Defects noticed: ${view.defects.length}</summary>
      <p>Places where a tool's code contradicts its own documentation, or where code outside the documented entry points a
        standard concerns breaks it. Reviews judge the documented design, so a defect never changes a verdict; one that names
        a standard is also listed with that tool's reasons for it.</p>
      ${view.defects.length === 0 ? nothing : html`<ul class="defects">${view.defects.map(defectItem)}</ul>`}
    </details>
  `
}

/** A tool's row of a section, and beneath it the reasons for the standards opened in it. */
function toolRows (data: Export, view: SectionView, row: ToolRow, chosen: string | null, open: ReadonlySet<string>,
  toggle: (tool: string, standard: string) => void): TemplateResult {
  const { tool } = row
  const opened = view.standards.flatMap((standard, index) => open.has(openKey(tool.id, standard.code)) ? [index] : [])
  return html`
    <tr class=${tool.id === chosen ? 'chosen' : ''}>
      ${toolCell(tool, row.excluded, view.section.id)}
      <td class="pinned-score">${row.excluded ? nothing : score(row.score)}</td>
      ${row.marks.map((marks, index) => {
        const code = view.standards[index]?.code ?? ''
        const shown = open.has(openKey(tool.id, code))
        return html`<td class=${row.excluded ? 'excluded' : ''}>
          <button class="cell-toggle" aria-expanded=${String(shown)} @click=${() => { toggle(tool.id, code) }}
            title="${tool.title}, ${code}: show the reasons">${consensusChip(row.consensus[index] ?? null)}<span
            class="marks-line">${marks.map(mark)}</span></button></td>`
      })}
    </tr>
    ${opened.length > 0
      ? html`<tr class="reasons-row"><td colspan=${view.standards.length + 2}>
          ${opened.map(index => {
            const standard = view.standards[index]
            if (!standard) return nothing
            const reasons = row.reasons[index] ?? []
            const defects = row.defects[index] ?? []
            return html`<div class="reasons" data-reasons=${openKey(tool.id, standard.code)}>
              <p><strong>${tool.title}</strong>, <a href=${standardSource(data.chapters, standard)}>${standard.code}</a> ${standard.label}</p>
              ${reasons.length === 0
                ? html`<p>No verdicts yet.</p>`
                : html`<ul>${reasons.map(reason => html`<li><a href=${reportPage(reason.report)} target="_blank">${reason.model.short}</a>:
                    ${reason.verdict}${reason.disputed ? DISPUTED : ''} ${reason.reason}</li>`)}</ul>`}
              ${defects.length === 0 ? nothing : html`<p>Defects noticed that name ${standard.code}:</p><ul class="defects">${defects.map(defectItem)}</ul>`}
            </div>`
          })}
        </td></tr>`
      : nothing}`
}

/** One section: one row per tool, one column per standard, then one column per feature row. */
function oneSection (data: Export, view: SectionView, chosen: string | null, open: ReadonlySet<string>,
  toggle: (tool: string, standard: string) => void): TemplateResult {
  const { section } = view
  return html`
    <p class="model-order">Each cell leads with the majority verdict and how many models give it; beneath it, one verdict per model, in this order:
      ${view.models.map((model, index) => html`<span title=${model.name}>${index + 1}. ${model.short}</span>`)}</p>
    <div class="table-scroll">
      <table class="matrix transposed">
        <thead><tr>
          <th scope="col" class="tool">Tool</th>
          <th scope="col" class="pinned-score" title=${sourceText(data.chapters, section)}>
            <a href=${standardSource(data.chapters, section)}>${section.id}</a></th>
          ${view.standards.map(standard => html`<th scope="col" title=${sourceText(data.chapters, standard)}>
            <a href=${standardSource(data.chapters, standard)}>${standard.code}</a>
            <small>${standard.label}</small></th>`)}
        </tr></thead>
        <tbody>${view.rows.map(row => toolRows(data, view, row, chosen, open, toggle))}</tbody>
      </table>
    </div>
    ${view.features.length > 0
      ? html`<h4>Features of ${section.id}</h4>
          <div class="table-scroll">
            <table class="matrix transposed features">
              <thead><tr><th scope="col" class="tool">Tool</th>${view.features.map(entry => html`<th scope="col">${featureLabel(entry)}</th>`)}</tr></thead>
              <tbody>${view.rows.map(row => html`<tr class=${row.tool.id === chosen ? 'chosen' : ''}>
                ${toolCell(row.tool, row.excluded, section.id)}
                ${row.features.map(marks => html`<td class=${row.excluded ? 'excluded' : ''}>${marks.map(featureMark)}</td>`)}</tr>`)}</tbody>
            </table>
          </div>`
      : nothing}
  `
}

/** One chapter: its sections as subtabs, "All sections" first; tools as rows, one answer per model in each cell. */
export function comparisonView (data: Export, chapterId: string, sectionId: string | null, chosen: string | null,
  open: ReadonlySet<string>, toggle: (tool: string, standard: string) => void): TemplateResult {
  const view = chapterView(data, chapterId)
  const { chapter } = view
  const chapterText = standardSource(data.chapters, chapter)
  const section = sectionId !== null && chapter.sections.includes(sectionId) ? sectionId : null
  return html`
    <nav class="tabs subtabs" role="tablist" aria-label="Chapters">
      ${data.chapters.map(item => html`<a role="tab" href=${routeHash({ view: 'comparison', chapter: item.id, section: null, tool: chosen })}
        aria-selected=${String(item.id === chapter.id)} title=${item.title}>${item.short_title}</a>`)}
    </nav>
    <nav class="tabs subtabs sections" role="tablist" aria-label="Sections">
      <a role="tab" href=${routeHash({ view: 'comparison', chapter: chapter.id, section: null, tool: chosen })}
        aria-selected=${String(section === null)}>All sections</a>
      ${view.sections.map(({ section: item }) => html`<a role="tab"
        href=${routeHash({ view: 'comparison', chapter: chapter.id, section: item.id, tool: chosen })}
        aria-selected=${String(item.id === section)} title=${item.title}>${item.id} ${item.title}</a>`)}
    </nav>
    <section class="chapter">
      <p>${chapter.source === 'rOpenSci'
        ? html`Standards from <a href=${data.standards_source.url} target="_blank">rOpenSci's statistical software standards</a>,
            in <a href=${chapterText}>our version</a>.`
        : html`QPDA's own standards: <a href=${chapterText}>their text</a>.`}</p>
      ${view.notReviewed.length > 0 ? html`<p class="out-of-scope-line">Not reviewed in this chapter · ${view.notReviewed.map(tool => tool.title).join(', ')}</p>` : nothing}
      <details class="note">
        <summary>How to read the tables</summary>
        <table class="marks">
          <tbody>
            <tr><td>%</td><td>score: Y / (Y + N + NA) over the standards and all models</td></tr>
            <tr><td>${consensusChip({ kind: 'agreed', verdict: 'Y', votes: 4, total: 4, unanimous: true })}</td>
              <td>majority verdict and how many models give it: filled when all models agree</td></tr>
            <tr><td>${consensusChip({ kind: 'agreed', verdict: 'Y', votes: 3, total: 4, unanimous: false })}</td>
              <td>outlined when most, but not all, models agree</td></tr>
            <tr><td>${consensusChip({ kind: 'split', counts: [{ verdict: 'Y', votes: 2 }, { verdict: 'N', votes: 2 }], total: 4 })}</td>
              <td>no verdict has a majority; read the reasons</td></tr>
            <tr><td>${SYMBOLS.Y}</td><td>standard met; click the cell for the reasons and the reports</td></tr>
            <tr><td>${SYMBOLS.N}</td><td>standard not met</td></tr>
            <tr><td>${SYMBOLS.NA}</td><td>not applicable: the stage is delegated elsewhere or absent from the tool</td></tr>
            <tr><td><code>name</code></td><td>feature found; the name opens the code</td></tr>
            <tr><td>no</td><td>feature not found</td></tr>
            <tr><td>?</td><td>the reviewer could not decide</td></tr>
            <tr><td>${DISPUTED}</td><td>an adversary review disputes the answer</td></tr>
            <tr><td><span class="excluded-label">excluded</span></td><td>the tool's entry leaves the section out of its scores; the verdicts are still shown</td></tr>
            <tr><td>${featureClassMark('disputed')}</td><td>The method depends on assumptions that often fail. Hover over its name for details.</td></tr>
            <tr><td>${featureClassMark('unsafe')}</td><td>The method breaks the test's error control unless the tool accounts for it.</td></tr>
            <tr><td>—</td><td>no review yet</td></tr>
          </tbody>
        </table>
      </details>
      ${section === null
        ? allSections(data, view, chosen)
        : oneSection(data, sectionView(data, chapter.id, section), chosen, open, toggle)}
    </section>
  `
}

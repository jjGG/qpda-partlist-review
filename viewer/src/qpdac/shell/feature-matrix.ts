import { html, nothing, render } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { checkDetails, checkSummary } from '../render/feature-check.js'
import { reportPage } from '../links.js'
import { featureCell } from '../projections/catalog.js'
import type { CatalogFeature, CatalogSection, FeatureCell, FeatureEvidence } from '../projections/catalog.js'
import { featureHint, featureLabel, referenceLinks } from '../render/feature-class.js'
import type { Export, Feature, Section, Tool } from '../types.js'

const marks = { found: '✓', 'not found': '·', unclear: '?', missing: '—', 'out of scope': 'N/A' }

function reviewEvidence ({ reviewer, review, finding, links, check }: FeatureEvidence): TemplateResult {
  return html`<li>
    <strong>${reviewer}</strong> · ${finding.status}
    ${finding.false_claim ? html`<strong class="challenge">Challenged by a cross-check</strong>` : nothing}
    ${finding.implementation ? html`<p>${finding.implementation}</p>` : nothing}
    ${finding.note ? html`<p>${finding.note}</p>` : nothing}
    <div class="finding-links">
      <a href=${reportPage(review.report)} target="_blank">Report</a>
      ${(links ?? [finding.evidence, finding.documentation]).map((url, i) => /^https?:\/\/\S+$/.test(url)
        ? html`<a href=${url} target="_blank">${links && finding.status === 'not found'
          ? `Search [${i + 1}]` : ['Source', 'Documentation'][i] ?? 'Test'}</a>` : nothing)}
      ${review.adversaries.map(check => html`<a href=${reportPage(check.report)} target="_blank">Cross-check</a>`)}
    </div>
    ${checkDetails(check)}
  </li>`
}

function showEvidence (event: Event, tool: Tool, feature: Feature, cell: FeatureCell): void {
  const trigger = event.currentTarget as HTMLButtonElement
  const dialog = trigger.closest('.catalog')!.querySelector('dialog')!
  render(html`
    <form method="dialog"><button autofocus>Close</button></form>
    <h2 id="finding-title">${tool.title} · ${feature.label}</h2>
    ${feature.description ? html`<p>${feature.description}</p>` : nothing}
    ${feature.caution ? html`<p class="challenge">${feature.caution}${referenceLinks(feature.references)}</p>` : nothing}
    <ul>${cell.evidence.map(reviewEvidence)}</ul>
  `, dialog)
  dialog.showModal()
}

function matrixEntry (data: Export, section: Section, entry: CatalogFeature, tool: Tool): TemplateResult {
  const { feature } = entry
  const cell = featureCell(data, section, feature, tool)
  const mark = marks[cell.status]
  const uncertain = cell.evidence.some(e => e.check?.verdict === 'insufficient evidence')
  const label = `${tool.title}, ${feature.label}, ${cell.status}${cell.contested ? ', disputed finding' : ''}${uncertain ? ', insufficient evidence' : ''}`
  const findings = html`<strong class="finding-header">${tool.title}</strong>
    ${cell.evidence.map(({ reviewer, finding, check }) => html`<span class="detail-line"><b>${reviewer}</b> ${finding.status}
      ${finding.false_claim ? ' · Challenged by a cross-check' : nothing}
      ${finding.implementation ? html`<span class="finding-detail">${finding.implementation}</span>` : nothing}
      ${finding.note ? html`<span class="finding-detail">${finding.note}</span>` : nothing}
      ${check !== undefined ? html`<span class="finding-detail">${checkSummary(check)}</span>` : nothing}</span>`)}
    <span class="detail-line">Select the cell for reports and sources.</span>`
  return html`<td data-status=${cell.status} class=${cell.contested ? 'contested' : ''}>
    ${cell.evidence.length
      ? featureHint(entry, html`<button type="button" aria-haspopup="dialog" aria-label=${label}
          @click=${(event: Event) => { showEvidence(event, tool, feature, cell) }}>${mark}${cell.contested ? html`<sup>!</sup>` : nothing}${uncertain ? html`<sup>?</sup>` : nothing}</button>`, findings)
      : html`<span title=${cell.status} aria-label=${cell.status}>${mark}</span>`}
  </td>`
}

/** Features stay in catalog order. A section's score exclusions never hide its findings. */
export function featureMatrix (data: Export, groups: CatalogSection[]): TemplateResult {
  return html`
    <div class="feature-key" id="feature-key">
      <span><b>✓</b> Found by at least one reviewer</span>
      <span><b>·</b> Not found</span>
      <span><b>?</b> Unclear</span>
      <span><b>—</b> Unchecked</span>
      <span><b>N/A</b> Out of scope</span>
      <span class="disputed">Disputed method</span>
      <span class="unsafe">Unsafe method</span>
      <span><b class="challenge">!</b> Conflicting findings or challenged evidence</span>
      <span><b><sup>?</sup></b> Insufficient evidence in a static check</span>
      <span>Hover over a feature for its definition or a cell for reviewer findings. Select a cell for evidence.</span>
    </div>
    <div class="feature-grid" role="region" aria-label="Features by tool" tabindex="0">
      <table aria-label="Feature matrix" aria-describedby="feature-key">
        <thead><tr>
          <th scope="col">Feature</th>
          ${data.tools.map(tool => html`<th scope="col">${tool.title}</th>`)}
        </tr></thead>
        ${groups.map(({ section, features }) => html`<tbody>
          <tr class="feature-group"><th scope="rowgroup" colspan=${data.tools.length + 1}>
            <span>${section.id} · ${section.title}</span></th></tr>
          ${features.map(entry => html`<tr class=${entry.feature.class}>
            <th scope="row">${featureLabel(entry)}</th>
            ${data.tools.map(tool => matrixEntry(data, section, entry, tool))}
          </tr>`)}
        </tbody>`)}
      </table>
    </div>
    <dialog class="feature-evidence" aria-labelledby="finding-title"></dialog>
  `
}

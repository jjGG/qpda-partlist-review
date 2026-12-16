import { html, nothing } from '../../shared/lit.js'
import { reportPage } from '../links.js'
import { proposals, queryWords, searchText } from '../projections/catalog.js'
import type { Export, FeatureScan } from '../types.js'

function evidence (scan: FeatureScan, urls: string) {
  return html`<a href=${reportPage(scan.report)} target="_blank">Report</a>
    ${urls.split(/\s+/).filter(link => /^https:\/\//.test(link)).map((link, index) =>
      html` · <a href=${link} target="_blank">Evidence ${index + 1}</a>`)}`
}

/** Show discovery even for a set that has yet to adopt its first feature. */
export function scanDetails (data: Export, query: string) {
  const scans = data.feature_scans ?? []
  if (!scans.length) return nothing
  const words = queryWords(query)
  const interfaces = scans.flatMap(scan => scan.tables.public_api
    .filter(row => words.every(word => searchText([scan.tool, row.component, row.language, row.call, row.clarity, row.interface].join(' ')).includes(word)))
    .map(row => ({ scan, row })))
  const groups = proposals(data, query)
  const reviewer = (scan: FeatureScan) => data.reviewers.find(r => r.label === scan.label)?.model ?? scan.label
  return html`
    <details class="catalog-section">
      <summary>Public interfaces · ${interfaces.length} ${interfaces.length === 1 ? 'finding' : 'findings'} from ${scans.length} ${scans.length === 1 ? 'scan' : 'scans'}</summary>
      <div class="table-scroll"><table class="plain">
        <thead><tr><th>Tool</th><th>Component</th><th>Interface</th><th>Supported call</th><th>Clarity</th><th>Reviewer</th></tr></thead>
        <tbody>${interfaces.map(({ scan, row }) => html`<tr>
          <th scope="row">${scan.tool}</th><td>${row.component} · ${row.language}</td>
          <td>${row.interface}</td><td><code>${row.call}</code></td><td>${row.clarity}</td>
          <td>${reviewer(scan)}<br>${evidence(scan, row.evidence)}</td>
        </tr>`)}</tbody>
      </table></div>
    </details>
    <details class="catalog-section" ?open=${!Object.keys(data.featureScope ?? {}).length}>
      <summary>Proposed features · ${groups.length}</summary>
      <p>Review the evidence and merge equivalent capabilities before adding a row to the comparison.</p>
      ${groups.map(group => html`<details>
        <summary>${group[0].row.label} · ${[...new Set(group.map(item => item.scan.tool))].join(', ')}</summary>
        <ul>${group.map(({ scan, row }) => html`<li>
          <strong>${scan.tool}</strong> · ${reviewer(scan)} · <code>${row.call}</code>
          <p>${row.scope}</p>${row.difference !== 'none' ? html`<p>${row.difference}</p>` : nothing}
          ${evidence(scan, row.evidence)}
        </li>`)}</ul>
      </details>`)}
    </details>
  `
}

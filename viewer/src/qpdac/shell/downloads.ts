import { html, nothing, until } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { ROUNDS } from '../links.js'
import type { ScopedExport } from '../types.js'

interface Version {
  generated: string
  current: boolean
  zip: string
  json: string
  bytes: number
  sha256: string
  reviews: number
  checks: number
}

/** A dated link always points to the same data, independent of the installed viewer. */
function versionRow (item: Version, set: string): TemplateResult {
  return html`
    <tr>
      <th scope="row">
        <time datetime=${item.generated}>${item.generated.slice(0, 19).replace('T', ' ')}</time>
        ${item.current ? html`<span class="current-version">Current</span>` : nothing}
      </th>
      <td>${item.reviews}</td>
      <td>${item.checks}</td>
      <td>
        <a class="evidence-download" href=${ROUNDS + encodeURIComponent(item.zip)}
          download="${set}-${item.zip}">ZIP · ${(item.bytes / 1e6).toFixed(1)} MB</a>
        <a href=${ROUNDS + encodeURIComponent(item.json)} download="${set}-${item.json}">JSON</a>
      </td>
      <td><details><summary><code>${item.sha256.slice(0, 12)}</code></summary>
        <code class="checksum">${item.sha256}</code></details></td>
    </tr>
  `
}

async function versions (set: string): Promise<TemplateResult> {
  const response = await fetch(`${ROUNDS}versions.json`, { cache: 'no-cache' })
  if (!response.ok) throw new Error('Cannot load versions')
  const entries: Version[] = await response.json()
  if (!entries.length) return html`<p>No versions have been published for this comparison yet.</p>`
  return html`
    <div class="table-scroll">
      <table class="plain">
        <thead><tr><th>Version (UTC)</th><th>Reviews</th><th>Adversary checks</th><th>Downloads</th><th>ZIP SHA-256</th></tr></thead>
        <tbody>${entries.map(entry => versionRow(entry, set))}</tbody>
      </table>
    </div>
  `
}

/** The comparison picker selects an independent history of published review data. */
export function downloadsView (data: ScopedExport): TemplateResult {
  const history = versions(data.comparison.id).catch(() =>
    html`<p>Could not load versions. <a href=${ROUNDS}>Browse the review archives</a>.</p>`)
  return html`
    <section class="downloads">
      <h2>${data.comparison.title}</h2>
      <p>Each version preserves the prompts and results together. Updating the viewer leaves these files unchanged.</p>
      ${until(history, 'Loading versions…')}
      <p><strong>ZIP</strong> includes the comparison data, review reports, adversary checks, run records and sessions.
        Older reports may include the prompt in the report itself.</p>
      <p><strong>JSON</strong> contains the comparison data for analysis. It is the same file included in the ZIP.</p>
    </section>
  `
}

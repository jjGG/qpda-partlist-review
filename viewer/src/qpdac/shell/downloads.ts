import { html, nothing, until } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { downloadGroups, releaseFilename } from '../links.js'
import type { DownloadGroup } from '../links.js'
import type { ScopedExport } from '../types.js'

interface Release {
  release: number
  generated: string
  current: boolean
  zip: string
  json: string
  bytes: number
  sha256: string
  reviews: number
  checks: number
}

function releaseRow (item: Release, set: DownloadGroup): TemplateResult {
  const name = `${set.title}, release ${item.release}`
  return html`
    <tr>
      <th scope="row">
        Release ${item.release}
        ${item.current ? html`<span class="current-version">Current</span>` : nothing}
      </th>
      <td><time datetime=${item.generated}>${item.generated.slice(0, 19).replace('T', ' ')}</time></td>
      <td>${item.reviews}</td>
      <td>${item.checks}</td>
      <td>
        <a class="evidence-download" href=${set.folder + encodeURIComponent(item.zip)}
          aria-label="ZIP for ${name}"
          download=${releaseFilename(set, item.release, item.generated, 'zip')}>ZIP · ${(item.bytes / 1e6).toFixed(1)} MB</a>
        <a href=${set.folder + encodeURIComponent(item.json)} aria-label="JSON for ${name}"
          download=${releaseFilename(set, item.release, item.generated, 'json')}>JSON</a>
      </td>
      <td><details><summary><code>${item.sha256.slice(0, 12)}</code></summary>
        <code class="checksum">${item.sha256}</code></details></td>
    </tr>
  `
}

async function releaseTable (set: DownloadGroup): Promise<TemplateResult> {
  const response = await fetch(`${set.folder}versions.json`, { cache: 'no-cache' })
  if (!response.ok) throw new Error('Cannot load releases')
  const entries: Release[] = await response.json()
  if (!entries.length) return html`<p>No releases yet.</p>`
  return html`
    <div class="table-scroll">
      <table class="plain" aria-labelledby="releases-${set.id}">
        <thead><tr><th>Release</th><th>Exported (UTC)</th><th>Reviews</th><th>Adversary checks</th><th>Downloads</th><th>ZIP SHA-256</th></tr></thead>
        <tbody>${entries.map(entry => releaseRow(entry, set))}</tbody>
      </table>
    </div>
  `
}

function comparisonDownloads (set: DownloadGroup): TemplateResult {
  const releases = releaseTable(set).catch(() =>
    html`<p>Could not load releases. <a href=${set.folder}>Browse the ${set.title} archives</a>.</p>`)
  return html`
    <section>
      <h2 id="releases-${set.id}">${set.title} <code>${set.id}</code></h2>
      ${until(releases, 'Loading releases…')}
    </section>
  `
}

/** Each comparison has its own release numbers. A missing index only affects its own table. */
export function downloadsView (data: ScopedExport): TemplateResult {
  return html`
    <div class="downloads">
      ${downloadGroups(data).map(comparisonDownloads)}
      <p><strong>ZIP</strong> includes the comparison data, prompts, reports, adversary checks, run records and sessions.
        Older reports may include the prompt in the report itself.</p>
      <p><strong>JSON</strong> contains the same comparison data as the JSON file in the ZIP.</p>
    </div>
  `
}

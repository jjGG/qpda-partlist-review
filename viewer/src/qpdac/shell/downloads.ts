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
  scans?: number
  checks: number
  tools: string[]
  supplementary?: Array<{ tool: string; title: string; model: string; report: string }>
}

function releaseRow (item: Release, set: DownloadGroup): TemplateResult {
  const name = `${set.title}, release ${item.release}`
  const extra = item.supplementary ?? []
  return html`
    <tr>
      <th scope="row">
        Release ${item.release}
        ${item.current ? html`<span class="current-version">Current</span>` : nothing}
      </th>
      <td><time datetime=${item.generated}>${item.generated.slice(0, 19).replace('T', ' ')}</time></td>
      <td><details class="release-tools"><summary>${item.tools.length} tools</summary>
        <ul>${item.tools.map(tool => html`<li>${tool}</li>`)}</ul>
      </details></td>
      <td>${item.reviews}
        ${extra.length ? html`<details class="release-tools">
          <summary>${extra.length} supplementary</summary>
          <p>These reports are in the ZIP and excluded from scores.</p>
          ${item.current ? html`<ul>${extra.map(row => html`<li>
            <a href=${set.folder + '../docs/' + row.report.replace(/\.md$/, '/')}>
              ${row.tool} · ${row.title} · ${row.model}
            </a>
          </li>`)}</ul>` : nothing}
        </details>` : nothing}
      </td>
      <td>${item.checks}</td>
      <td>${item.scans ?? 0}</td>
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
        <thead><tr><th>Release</th><th>Exported (UTC)</th><th>Tools</th><th>Reviews</th><th>Adversary checks</th><th>Feature scans</th><th>Downloads</th><th>ZIP SHA-256</th></tr></thead>
        <tbody>${entries.map(entry => releaseRow(entry, set))}</tbody>
      </table>
    </div>
  `
}

function installViewer (): TemplateResult {
  return html`
    <section class="viewer-install">
      <h2>Run the viewer locally</h2>
      <p>Save one or more data ZIPs from the tables above in an empty folder. Keep the filenames unchanged.
        Open a terminal in that folder and choose one method.</p>
      <div class="install-methods">
        <div>
          <h3>From the viewer ZIP</h3>
          <p><a href="qpdac-viewer.zip" download="qpdac-viewer.zip">Download the viewer ZIP</a>
            into the same folder. Python 3.9 or later runs it directly. Leave all ZIPs compressed.</p>
          <pre><code>python3 qpdac-viewer.zip *-release-*.zip</code></pre>
        </div>
        <div>
          <h3>From GitHub</h3>
          <p>Install Git and <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a>.
            The repository includes the built viewer. The first run installs the <code>qpdac</code> CLI.</p>
          <pre><code>git clone https://github.com/wolski/qpda-partlist-review.git
cd qpda-partlist-review
uv run --frozen --no-dev qpdac view ../*-release-*.zip</code></pre>
        </div>
      </div>
      <p>Open <a href="http://127.0.0.1:8102/">MethodMark Home</a> to see one card per comparison.
        Each card opens the newest release you loaded. Choose <strong>Local releases</strong> for older versions.
        The viewer reads the archives offline. Press <kbd>Ctrl+C</kbd> in the terminal to stop.</p>
    </section>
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
      <p><strong>ZIP</strong> includes the comparison, prompts, reports, checks, run records and any shared sessions.
        <strong>JSON</strong> is the comparison data alone.</p>
      ${installViewer()}
    </div>
  `
}

import { html, nothing, until } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { exportUrl } from '../data.js'
import { ROUNDS } from '../links.js'
import type { ScopedExport } from '../types.js'

const archive = 'qpdac-site.zip'

/** The extracted site has all the public files except its own ZIP. */
async function siteDownload (): Promise<TemplateResult> {
  const response = await fetch(archive, { method: 'HEAD' }).catch(() => null)
  if (response?.status === 404) return html`<p>The ZIP is unavailable on this copy of the site.</p>`
  const bytes = Number(response?.headers.get('Content-Length'))
  return html`
    <a class="site-download" href=${archive} download>
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
        stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>
      </svg>
      Download full site (ZIP)
    </a>
    ${bytes > 0 ? html`<small>${Math.ceil(bytes / 1e6)} MB</small>` : nothing}
  `
}

/** The complete site is shared by all sets. Only the data links follow the picker. */
export function downloadsView (data: ScopedExport): TemplateResult {
  return html`
    <section class="downloads">
      <h2>Full QPDAC site</h2>
      <p>Get every published comparison, including the viewer, reports, prompts, session files and documentation.</p>
      <div class="download-action">${until(siteDownload(), 'Checking download size…')}</div>
      <h3>Open the site locally</h3>
      <p>Unzip the download. In the folder containing <code>site</code>, run this command with Python 3.</p>
      <pre><code>python3 -m http.server 8102 --bind 127.0.0.1 --directory site</code></pre>
      <p>Open <a href="http://127.0.0.1:8102/" target="_blank" rel="noopener">http://127.0.0.1:8102/</a>.
        Press <kbd>Ctrl</kbd> + <kbd>C</kbd> in the terminal to stop the server.</p>
      <h3>${data.comparison.title}</h3>
      <p><a href=${exportUrl()} download="qpdac-${data.comparison.id}.json">Download comparison data (JSON)</a></p>
      <p><a href=${ROUNDS}>Browse archived review rounds</a></p>
    </section>
  `
}

import { html } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { repositoryFile } from '../links.js'
import { configTable, tableLabel } from '../projections/tables.js'
import { routeHash } from '../routes.js'
import type { Export } from '../types.js'

/** The tables of config/, one subtab each; the composition root mounts the chosen table in the host. */
export function tablesView (data: Export, id: string): TemplateResult {
  const table = configTable(data, id)
  return html`
    <nav class="tabs subtabs" data-level="3" role="tablist" aria-label="Tables">
      ${data.tables.map(item => html`<a role="tab" href=${routeHash({ view: 'tables', table: item.id })}
        aria-selected=${String(item.id === id)}>${tableLabel(item)}</a>`)}
    </nav>
    <section class="tables">
      ${table
        ? html`<p>${table.rows.length.toLocaleString('en')} rows of
            <a href=${repositoryFile(data.repository, data.build.commit, table.path)} target="_blank" rel="noopener">${table.path}</a>,
            the only source of this data. Type in a column heading to filter.</p>
          <div class="table-host" data-host=${`table-${table.id}`}></div>`
        : html`<p>The export has no table ${id}.</p>`}
    </section>
  `
}

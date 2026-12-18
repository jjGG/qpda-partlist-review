import { html, nothing } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { guidePage, reportPage, runFile } from '../links.js'
import { promptsView as promptsProjection } from '../projections/prompts.js'
import { routeHash } from '../routes.js'
import type { Export } from '../types.js'

/** One run's prompts: which version each review was sent, and the chosen review's prompt as sent. */
export function promptsView (data: Export, runId: string, toolId: string | null, modelLabel: string | null): TemplateResult {
  const view = promptsProjection(data, runId, toolId, modelLabel)
  const { run, chosen } = view
  return html`
    <nav class="tabs subtabs" data-level="3" role="tablist" aria-label="Runs">
      ${data.runs.map(item => html`<a role="tab" href=${routeHash({ view: 'prompts', run: item.id, tool: toolId, model: modelLabel })}
        aria-selected=${String(item.id === run.id)} title=${item.sections.join(', ')}>${item.title}</a>`)}
    </nav>
    <section class="prompts">
      <p>The exact text each review of this run was sent as its first message, and the only instructions it had. The task
        names the tool and its repositories; the rest is the review skill, the run's standards and the report template.
        <a href=${guidePage('decisions')}>Why a fixed prompt</a>.</p>
      ${chosen === null
        ? html`<p>No review of this run yet.</p>`
        : html`
          ${view.versions.length > 1
            ? html`<p class="out-of-scope-line">The skill or the standards changed between this run's reviews: they were sent
                ${view.versions.length} versions of the text after the task, numbered in the grid.</p>`
            : nothing}
          <div class="table-scroll">
            <table class="matrix prompt-grid">
              <thead><tr><th scope="col">Tool</th>${view.models.map(model => html`<th scope="col" title=${model.name}>${model.short}</th>`)}</tr></thead>
              <tbody>${view.rows.map(row => html`<tr>
                <th scope="row">${row.tool.title}</th>
                ${row.cells.map((cell, index) => html`<td>${cell === null
                  ? html`<span class="missing" title="No review yet">—</span>`
                  : html`<a href=${routeHash({ view: 'prompts', run: run.id, tool: row.tool.id, model: view.models[index]?.label ?? null })}
                      aria-current=${String(cell.review === chosen.review)}>version ${cell.version}</a>`}</td>`)}
              </tr>`)}</tbody>
            </table>
          </div>
          <p><strong>${chosen.tool.title}</strong>, ${run.title}, ${chosen.model.short}: version ${chosen.version} ·
            <a href=${runFile(chosen.review.report, 'prompt.txt')} target="_blank">prompt.txt</a> ·
            <a href=${reportPage(chosen.review.report)} target="_blank">report</a></p>
          <pre class="prompt-text">${chosen.text}</pre>`}
    </section>
  `
}

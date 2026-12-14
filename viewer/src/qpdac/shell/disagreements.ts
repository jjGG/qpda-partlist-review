import { html } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'

/** The standards the reviewers disagree on, in a sortable table the composition root mounts in the host. */
export function disagreementsView (): TemplateResult {
  return html`
    <section class="disagreements">
      <p>Each row represents one standard. <strong>Tools affected</strong> counts each tool once if reviewers gave
        different verdicts or a cross-check challenged a verdict. Select a tool to compare the reviewers’ reasons
        or a standard code to read its wording.</p>
      <div class="table-host" data-host="disagreements"></div>
    </section>
  `
}

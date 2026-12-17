import { html } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { comparisonTabs } from '../projections/navigation.js'
import type { ScopedExport } from '../types.js'

const descriptions = new Map([
  ['qpda', 'Quantitative Proteomics Downstream Analysis Comparison. Compare tools for processing proteomics quantification tables and testing for differential expression.'],
  ['data_import', 'Compare tools for reading scientific files and bringing the data into analysis workflows.'],
  ['ropensci_stats', 'Compare R packages for exploratory data analysis, regression, and unsupervised learning.']
])

export function homeView (data: ScopedExport): TemplateResult {
  return html`
    <section class="home" aria-label="MethodMark comparisons">
      <p class="home-lead">MethodMark reviews scientific software against published standards.</p>
      <p>Explore the comparisons to see which standards each tool meets and follow the verdicts back to the reviewed code.</p>
      <ul class="comparison-cards" role="list">
        ${comparisonTabs(data, { view: 'home' }).map(({ set, label, href }) => html`
          <li>
            <a href=${href} aria-labelledby=${`home-${set.id}-title`} aria-describedby=${`home-${set.id}-description`}>
              <strong id=${`home-${set.id}-title`}>${label}</strong>
              <span id=${`home-${set.id}-description`}>${descriptions.get(set.id) ?? set.question}</span>
            </a>
          </li>
        `)}
      </ul>
    </section>
  `
}

import { html } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { comparisonTabs } from '../projections/navigation.js'
import { presentation } from '../directory.js'
import type { Directory } from '../directory.js'

export function homeView (data: Directory): TemplateResult {
  return html`
    <section class="home" aria-label="MethodMark comparisons">
      <p class="home-lead">MethodMark reviews scientific software against published standards.</p>
      <p>Explore the comparisons to see which standards each tool meets and follow the verdicts back to the reviewed code.</p>
      <ul class="comparison-cards" role="list">
        ${comparisonTabs(data, { view: 'home' }).map(({ set, label, href }) => html`
          <li>
            <a href=${href} aria-labelledby=${`home-${set.id}-title`} aria-describedby=${`home-${set.id}-description`}>
              <strong id=${`home-${set.id}-title`}>${label}</strong>
              <span id=${`home-${set.id}-description`}>${presentation.get(set.id)?.description ?? set.question ?? 'Open comparison'}</span>
            </a>
          </li>
        `)}
      </ul>
    </section>
  `
}

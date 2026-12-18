import { html, nothing } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { homeTopics } from '../projections/navigation.js'
import type { Topic } from '../projections/navigation.js'
import type { Directory, Flow } from '../directory.js'

const DATA_ICON = html`<svg aria-hidden="true" focusable="false" viewBox="0 0 40 40"><rect x="2" y="4" width="36" height="32"
  rx="3" fill="#e6f1fb" stroke="#378add"/><path d="M2 13h36M2 22h36M2 31h36M14 4v32M26 4v32" stroke="#378add"/></svg>`

const RESULT_ICON = html`<svg aria-hidden="true" focusable="false" viewBox="0 0 40 40"><path d="M4 36h32M4 36V4"
  stroke="#9fb6cf" stroke-width="1.6"/><circle cx="11" cy="30" r="2.4" fill="#85b7eb"/><circle cx="17" cy="26" r="2.4"
  fill="#85b7eb"/><circle cx="23" cy="19" r="2.4" fill="#378add"/><circle cx="31" cy="10" r="2.6" fill="#b5d4f4"/></svg>`

function flowView ({ from, tools, to }: Flow): TemplateResult {
  return html`
    <span class="flow">
      <span class="step">${DATA_ICON}<span>${from}</span></span>
      <span class="arrow" aria-hidden="true">›</span>
      <span class="tools"><span class="card">${tools}</span></span>
      <span class="arrow" aria-hidden="true">›</span>
      <span class="step">${RESULT_ICON}<span>${to}</span></span>
    </span>`
}

function banner (topic: Topic): TemplateResult {
  const titleId = `home-${topic.id}-title`
  const descriptionId = `home-${topic.id}-description`
  return html`
    <li>
      <a class="topic" href=${topic.href} aria-labelledby=${titleId} aria-describedby=${descriptionId}>
        <span id=${titleId}>
          ${topic.label === topic.title ? nothing : html`<span class="kicker">${topic.label}</span>`}
          <strong>${topic.title}</strong>
        </span>
        <span class="description" id=${descriptionId}>${topic.description}</span>
        ${topic.flow ? flowView(topic.flow) : nothing}
        <span class="open">Open comparison ›</span>
      </a>
    </li>`
}

export function homeView (data: Directory): TemplateResult {
  return html`
    <section class="home" aria-label="MethodMark comparisons">
      <p class="home-lead">MethodMark reviews scientific software against published standards.</p>
      <p>Explore the comparisons to see which standards each tool meets and follow the verdicts back to the reviewed code.</p>
      <ul class="topic-banners" role="list">${homeTopics(data).map(banner)}</ul>
    </section>
  `
}

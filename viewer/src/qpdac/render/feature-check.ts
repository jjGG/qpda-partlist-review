import { html, nothing } from '../../shared/lit.js'
import { reportPage, runFile } from '../links.js'
import type { FeatureEvidence } from '../projections/catalog.js'

type Check = FeatureEvidence['check']

export function checkSummary (check: Check): string {
  if (!check) return 'Unchecked'
  return [check.verdict, check.checker, check.relationship, check.reason, check.correction].filter(Boolean).join(' · ')
}

export function checkDetails (check: Check) {
  if (check === undefined) return nothing
  if (!check) return html`<p>Unchecked</p>`
  return html`<p><strong class=${check.verdict === 'confirmed' ? '' : 'challenge'}>${check.verdict}</strong>
    · ${check.checker} · ${check.relationship}<br>${check.reason}
    ${check.correction ? html`<br><b>Suggested correction</b> · ${check.correction}` : nothing}</p>
    <p><a href=${reportPage(check.report)} target="_blank">Static check</a> ·
      <a href=${runFile(check.report, 'structural.json')} target="_blank">Function ranges</a>
      ${check.evidence.split(/\s+/).filter(url => /^https?:\/\//.test(url)).map((url, i) =>
        html` · <a href=${url} target="_blank">Source ${i + 1}</a>`)}</p>`
}

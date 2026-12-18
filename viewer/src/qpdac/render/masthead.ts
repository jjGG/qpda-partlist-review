import { html, nothing, svg } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'

/** Checklist lines of the picture: line length and whether the standard is ticked. */
export const CHECKLIST: ReadonlyArray<readonly [number, boolean]> = [[52, true], [40, true], [58, false], [34, true]]

/** Tool cards of the picture, best first: the share of the score bar filled and its colour. */
export const TOOL_CARDS: ReadonlyArray<readonly [number, string]> = [
  [0.92, '#85b7eb'], [0.74, '#378add'], [0.6, '#378add'], [0.47, '#185fa5'],
  [0.38, '#185fa5'], [0.3, '#2e5378'], [0.22, '#2e5378']
]

function checklistLine ([width, ticked]: readonly [number, boolean], index: number) {
  const y = 4 + index * 9
  return svg`<rect x="2" y=${y} width="6" height="6" rx="1.5" fill=${ticked ? '#378add' : '#2e5378'}/>
    ${ticked ? svg`<path d=${`M3.2 ${y + 3.2} l1.6 1.6 l2.6 -3`} stroke="#ffffff" stroke-width="1.1" fill="none"/>` : nothing}
    <rect x="13" y=${y + 2} width=${width} height="2.4" rx="1.2" fill="#4f7aa6"/>`
}

function toolCard ([share, colour]: readonly [number, string], index: number) {
  const x = 124 + index * 62
  return svg`<rect x=${x} y="7" width="54" height="28" rx="4" fill="#16324f" stroke="#2e5378"/>
    <circle cx=${x + 9} cy="15" r="3.2" fill=${colour}/>
    <rect x=${x + 16} y="13.5" width="30" height="3" rx="1.5" fill="#2e5378"/>
    <rect x=${x + 7} y="24" width="40" height="5" rx="2.5" fill="#0f2236"/>
    <rect x=${x + 7} y="24" width=${(40 * share).toFixed(1)} height="5" rx="2.5" fill=${colour}/>`
}

/**
 * The masthead's picture: a checklist of standards is applied to many tools, which are then ranked
 * side by side. It is decorative and carries no text, so it suits every comparison set.
 */
export function mastheadPicture (): TemplateResult {
  return html`<svg class="masthead-picture" aria-hidden="true" focusable="false" viewBox="0 0 560 40"
    preserveAspectRatio="xMidYMid meet">
    ${CHECKLIST.map(checklistLine)}
    <path d="M84 20 L112 20" stroke="#4f7aa6" stroke-width="1.4" stroke-dasharray="3 4"/>
    <path d="M107 16 L112 20 L107 24" stroke="#85b7eb" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
    ${TOOL_CARDS.map(toolCard)}
    <path d="M168 6 l3.5 3.5 l7 -7.5" stroke="#ef9f27" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>`
}

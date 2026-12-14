import { html, nothing, render } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { featureDetails } from '../projections/catalog.js'
import type { CatalogFeature } from '../projections/catalog.js'
import type { FeatureClass } from '../types.js'

/** Keep the explanation inside the window, including on the last visible table row. */
export function cautionPosition (
  anchor: Pick<DOMRect, 'left' | 'right' | 'top' | 'bottom'>,
  tip: Pick<DOMRect, 'width' | 'height'>,
  viewport: Pick<Window, 'innerWidth' | 'innerHeight'>
): { left: number; top: number; maxHeight?: number } {
  const left = Math.max(8, Math.min(anchor.left, viewport.innerWidth - tip.width - 8))
  const below = viewport.innerHeight - anchor.bottom - 8
  const above = anchor.top - 8
  if (tip.height <= below) return { left, top: anchor.bottom }
  if (tip.height <= above) return { left, top: anchor.top - tip.height }
  // Long findings can fit beside the cell. On narrow screens, scroll the longer side.
  const top = Math.max(8, Math.min(anchor.top, viewport.innerHeight - tip.height - 8))
  if (anchor.left >= tip.width + 8) return { left: anchor.left - tip.width, top }
  if (anchor.right + tip.width + 8 <= viewport.innerWidth) return { left: anchor.right, top }
  return below >= above ? { left, top: anchor.bottom, maxHeight: below } : { left, top: 8, maxHeight: above }
}

function showDetails (event: Event, entry: CatalogFeature, extra?: TemplateResult): void {
  const trigger = event.currentTarget as HTMLElement
  const tip = trigger.querySelector<HTMLElement>('[role="tooltip"]')!
  if (tip.matches(':popover-open')) return
  render(html`
    <strong>${entry.feature.label}</strong>
    <span class="feature-standing">${entry.feature.class}</span>
    ${featureDetails(entry).map(([name, text]) => html`<span class="detail-line"><b>${name}</b> ${text}</span>`)}
    ${extra}
  `, tip)
  tip.showPopover()
  tip.style.maxHeight = ''
  const { left, top, maxHeight } = cautionPosition(trigger.getBoundingClientRect(), tip.getBoundingClientRect(), window)
  if (maxHeight !== undefined) tip.style.maxHeight = `${maxHeight}px`
  tip.style.left = `${left}px`
  tip.style.top = `${top}px`
  // The top layer escapes the scrolling table. Dismiss when its anchor moves.
  const dismiss = (e: Event): void => { if (e.target !== tip) tip.hidePopover() }
  window.addEventListener('scroll', dismiss, true)
  window.addEventListener('resize', dismiss)
  tip.onbeforetoggle = () => {
    window.removeEventListener('scroll', dismiss, true)
    window.removeEventListener('resize', dismiss)
  }
}

function hideDetails (event: Event): void {
  const trigger = event.currentTarget as HTMLElement
  if (!trigger.matches(':hover, :focus-visible, :has(:focus-visible)')) trigger.querySelector<HTMLElement>('[role="tooltip"]')!.hidePopover()
}

export function featureClassMark (featureClass: FeatureClass): TemplateResult | typeof nothing {
  return featureClass === 'standard' ? nothing : html`<span class="feature-class ${featureClass}">${featureClass}</span>`
}

/** The matrix cell already has a focusable button. Only standalone labels need a tab stop. */
export function featureHint (entry: CatalogFeature, content: TemplateResult, extra?: TemplateResult): TemplateResult {
  const show = (event: Event): void => showDetails(event, entry, extra)
  const description = extra ? nothing : featureDetails(entry).map(([name, text]) => `${name} · ${text}`).join('\n')
  return html`<span class="feature-hint" tabindex=${extra ? nothing : '0'} aria-description=${description}
    @mouseenter=${show} @mouseleave=${hideDetails} @focusin=${show} @focusout=${hideDetails}
    >${content}<span class="feature-caution" popover="auto" role="tooltip"></span></span>`
}

export function featureLabel (entry: CatalogFeature): TemplateResult {
  return featureHint(entry, html`${entry.feature.label}${featureClassMark(entry.feature.class)}`)
}

/** The DOI links behind a caution. */
export function referenceLinks (references: string[]): TemplateResult[] {
  return references.map(doi => html` <a href="https://doi.org/${doi}" target="_blank">${doi}</a>`)
}

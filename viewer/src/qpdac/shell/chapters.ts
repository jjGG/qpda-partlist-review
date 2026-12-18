import { html, unsafeHTML } from '../../shared/lit.js'
import type { TemplateResult } from '../../shared/lit.js'
import { chapterHtml } from '../render/chapter-markdown.js'
import { routeHash } from '../routes.js'
import type { Export } from '../types.js'

/** One chapter document, rendered, with a subtab per chapter. */
export function chaptersView (data: Export, id: string): TemplateResult {
  const chapter = data.chapters.find(item => item.id === id)
  return html`
    <nav class="tabs subtabs" data-level="3" role="tablist" aria-label="Chapters">
      ${data.chapters.map(item => html`<a role="tab" href=${routeHash({ view: 'chapters', chapter: item.id, line: null })}
        aria-selected=${String(item.id === id)}>${item.short_title}</a>`)}
    </nav>
    <article class="chapter-text">
      ${chapter
        ? unsafeHTML(chapterHtml(chapter.text, data.repository, data.build.commit))
        : html`<p>The export has no chapter ${id}.</p>`}
    </article>
  `
}

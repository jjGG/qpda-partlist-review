import { siteFolder } from './routes.js'
import type { Export } from './types.js'

// The export as `qpdac export` writes it, read as one file beside the viewer.

/** The structure version of the export this viewer reads. */
export const EXPORT_FORMAT = 10

/** The export: in `data/` beside the viewer, or the file `?data=` names. */
export function exportUrl (): string {
  const named = new URLSearchParams(window.location.search).get('data')
  return new URL(named ?? `${siteFolder()}data/qpdac.json`, document.baseURI).href
}

/** Load the export at `url` and check its structure version. */
export async function loadExport (url: string): Promise<Export> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(`Cannot read ${url}: ${response.status} ${response.statusText}`)
  const data = await response.json() as Export
  if (data.format !== EXPORT_FORMAT) {
    throw new Error(`Export format ${String(data.format)}; this viewer reads format ${EXPORT_FORMAT}: rerun qpdac export`)
  }
  return data
}

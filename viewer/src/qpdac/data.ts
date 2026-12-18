import type { Export } from './types.js'
import type { PublishedSet } from './directory.js'

export const EXPORT_FORMAT = 11

/** A standalone export can be opened directly instead of selecting a catalog entry. */
export function exportUrl (set?: PublishedSet): string {
  const named = new URLSearchParams(window.location.search).get('data')
  return new URL(named ?? `${set?.folder ?? ''}data/qpdac.json`, document.baseURI).href
}

export async function loadExport (url: string, set?: PublishedSet): Promise<Export> {
  const response = await fetch(url, { cache: 'no-cache' })
  if (!response.ok) throw new Error(`Cannot read ${url}: ${response.status} ${response.statusText}`)
  const bytes = await response.arrayBuffer()
  if (set && globalThis.crypto?.subtle) {
    const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))
    if (Array.from(hash, n => n.toString(16).padStart(2, '0')).join('') !== set.sha256) {
      throw new Error(`Unexpected export checksum for ${set.title}`)
    }
  }
  const data = JSON.parse(new TextDecoder().decode(bytes)) as Export
  if (![10, EXPORT_FORMAT].includes(data.format) || (set && data.format !== set.format)) {
    throw new Error(`Export format ${String(data.format)} is incompatible with this viewer`)
  }
  if (set && !data.sets.some(s => s.id === set.id)) throw new Error(`Missing comparison ${set.id}`)
  return data
}

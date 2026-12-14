import type { CellComponent, ColumnDefinition, Options, Tabulator } from '../../shared/tabulator.js'
import { TabulatorFull } from '../../shared/tabulator.js'
import { reportPage, standardSource } from '../links.js'
import type { DisagreementRow } from '../projections/disagreements.js'
import type { ReviewRow } from '../projections/reviews.js'
import { tableRows } from '../projections/tables.js'
import { routeHash } from '../routes.js'
import type { Chapter, ConfigTable } from '../types.js'

// The table boundary follows the apb-studio viewers: TabulatorFull is pinned behind one
// module, construction waits for tableBuilt, and the caller owns the handle.

const DEFAULTS: Options = {
  layout: 'fitDataFill',
  placeholder: 'No reviews',
  maxHeight: '75vh',
  columnDefaults: { headerHozAlign: 'left', resizable: true }
}

const listFilter = { headerFilter: 'list', headerFilterParams: { valuesLookup: 'all', clearable: true } } as const

const COLUMNS: ColumnDefinition[] = [
  { title: 'Tool', field: 'tool', ...listFilter },
  { title: 'Run', field: 'run', ...listFilter },
  { title: 'Model', field: 'model', ...listFilter },
  { title: 'Harness', field: 'harness', headerFilter: 'input', maxWidth: 240, tooltip: true },
  { title: 'Y', field: 'y', hozAlign: 'right', headerTooltip: 'Standards met' },
  { title: 'N', field: 'n', hozAlign: 'right', headerTooltip: 'Standards not met' },
  { title: 'NA', field: 'na', hozAlign: 'right', headerTooltip: 'Not applicable: the stage is delegated elsewhere or absent from the tool' },
  { title: 'Checked by', field: 'checkedBy', headerFilter: 'input', maxWidth: 420, tooltip: true },
  {
    title: 'Report',
    field: 'report',
    headerSort: false,
    formatter: 'link',
    formatterParams: { label: 'report', url: (cell: CellComponent) => reportPage(String(cell.getValue())), target: '_blank' }
  }
]

const DISAGREEMENT_COLUMNS: ColumnDefinition[] = [
  {
    title: 'Tools affected',
    field: 'count',
    frozen: true,
    width: 148,
    sorter: 'number',
    headerSortStartingDir: 'desc',
    hozAlign: 'center',
    vertAlign: 'middle',
    cssClass: 'disagreement-count',
    headerTooltip: 'Each tool counts once per standard, even if several reviewers disagree.'
  },
  {
    title: 'Standard',
    field: 'code',
    headerFilter: 'input',
    formatter: 'link',
    formatterParams: { urlField: 'source' },
    headerTooltip: 'Opens the standard\'s text'
  },
  { title: 'Label', field: 'label', headerFilter: 'input', formatter: 'textarea', width: 260 },
  {
    title: 'View reasons by tool',
    field: 'tools',
    headerFilter: 'input',
    variableHeight: true,
    minWidth: 250,
    widthGrow: 2,
    formatter: (cell: CellComponent) => {
      const row = cell.getRow().getData() as DisagreementRow
      const list = document.createElement('div')
      list.className = 'disagreement-links'
      for (const item of row.links) {
        const link = document.createElement('a')
        link.href = item.href
        link.textContent = item.title
        list.append(link)
      }
      return list
    }
  },
  {
    title: 'Chapter',
    field: 'chapter',
    ...listFilter,
    formatter: 'link',
    formatterParams: { url: (cell: CellComponent) => routeHash({ view: 'comparison', chapter: String(cell.getRow().getData().chapterId), section: null, tool: null }) }
  },
  {
    title: 'Section',
    field: 'section',
    ...listFilter,
    width: 200,
    tooltip: true,
    formatter: 'link',
    formatterParams: {
      url: (cell: CellComponent) => {
        const row = cell.getRow().getData()
        return routeHash({ view: 'comparison', chapter: String(row.chapterId), section: String(row.sectionId), tool: null })
      }
    }
  }
]

/** Columns of the tables whose cells are sentences: wrapped instead of cut. */
const PROSE = new Set(['title', 'description', 'caution'])

async function build (host: HTMLElement, options: Options): Promise<Tabulator> {
  const table = new TabulatorFull(host, { ...DEFAULTS, ...options })
  await new Promise<void>(resolve => table.on('tableBuilt', resolve))
  return table
}

/** Mount the review list in `host`. */
export async function mountReviews (host: HTMLElement, rows: ReviewRow[]): Promise<Tabulator> {
  return await build(host, { data: rows, columns: COLUMNS })
}

/** Mount the standards the reviewers disagree on in `host`. */
export async function mountDisagreements (host: HTMLElement, rows: DisagreementRow[]): Promise<Tabulator> {
  return await build(host, {
    data: rows, columns: DISAGREEMENT_COLUMNS, placeholder: 'No disagreements',
    layout: 'fitColumns', initialSort: [{ column: 'count', dir: 'desc' }]
  })
}

/** Mount a table of config/ in `host`: its columns as in the file, each with a text filter; a
 * `location` opens its line in the Chapters view. */
export async function mountConfigTable (host: HTMLElement, table: ConfigTable, chapters: Chapter[]): Promise<Tabulator> {
  const columns: ColumnDefinition[] = table.columns.map(column => ({
    title: column,
    field: column,
    headerFilter: 'input',
    ...(PROSE.has(column) ? { formatter: 'textarea', width: 420 } : { maxWidth: 320, tooltip: true }),
    ...(column === 'location'
      ? { formatter: 'link', formatterParams: { url: (cell: CellComponent) => standardSource(chapters, { location: String(cell.getValue()) }) } }
      : {})
  }))
  return await build(host, { data: tableRows(table), columns, placeholder: 'No rows' })
}

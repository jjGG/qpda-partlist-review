// Loaded explicitly with --no-builtin-tools. No shell or model-selected write path.
import { execFileSync } from 'node:child_process'
import { readFileSync, readdirSync, realpathSync, statSync, writeFileSync, existsSync } from 'node:fs'
import { join, resolve, sep } from 'node:path'

const string = {type: 'string'}
const object = (properties, required = Object.keys(properties)) =>
  ({type: 'object', properties, required, additionalProperties: false})
const rows = file => readFileSync(file, 'utf8').trim().split('\n').map(line => JSON.parse(line))
const result = text => ({content: [{type: 'text', text: text.slice(0, 30000) || '(empty)'}], details: {}})

function inspect(root, {path, search, start = 1, limit = 120}) {
  const base = realpathSync(root)
  const file = realpathSync(resolve(base, path))
  const src = join(base, 'src')
  if (file !== src && !file.startsWith(src + sep) &&
      !['claims.jsonl', 'scan.md', 'structural.json', 'adversary.md'].some(name => file === join(base, name)))
    throw new Error('Read only src/ or the named task files')
  const lines = []
  let count = 0
  function add(line) {
    if (++count >= start) lines.push(line)
  }
  function visit(current) {
    const stat = statSync(current)
    if (stat.isDirectory()) {
      for (const child of readdirSync(current, {withFileTypes: true})) {
        if (child.isSymbolicLink() || child.name === '.git') continue
        if (search) visit(join(current, child.name))
        else add(child.name + (child.isDirectory() ? '/' : ''))
        if (lines.length >= limit) break
      }
    } else if (stat.isFile() && stat.size <= 8 * 1024 * 1024) {
      const body = readFileSync(current, 'utf8')
      if (body.includes('\0')) return
      for (const [i, line] of body.split('\n').entries()) {
        if (!search || line.toLowerCase().includes(search.toLowerCase()))
          add(current.slice(base.length + 1) + ':' + (i + 1) + ' ' + line.slice(0, 5000))
        if (lines.length >= limit) break
      }
    }
  }
  visit(file)
  return lines.join('\n')
}

export default function register(pi) {
  function tool(name, description, parameters, run) {
    pi.registerTool({name, label: name, description, parameters,
      async execute(_id, args, _signal, _update, ctx) {
        return result(run(ctx.cwd, args))
      }})
  }
  const number = {type: 'integer', minimum: 1, maximum: 1000000}
  tool('inspect', 'Read a file or list a directory. Optional case-insensitive literal search recursively. Start at line or result number, default 1.',
    object({path: string, search: string, start: number, limit: {...number, maximum: 300}}, ['path']), inspect)
  const row = object({claim: string, verdict: {type: 'string', enum: ['confirmed', 'contradicted', 'insufficient evidence']},
    reason: string, correction: string, evidence: string})
  tool('record', 'Save or replace one or more verdicts for this scan.',
    object({rows: {type: 'array', items: row, minItems: 1}}), (root, args) => {
      const file = join(root, 'adversary.md')
      const claims = new Set(rows(join(root, 'claims.jsonl')).map(item => item.claim))
      const saved = new Map(existsSync(file) ? rows(file).map(item => [item.claim, item]) : [])
      for (const item of args.rows) {
        if (!claims.has(item.claim)) throw new Error('Unknown claim ' + item.claim)
        saved.set(item.claim, item)
      }
      writeFileSync(file, Array.from(saved.values(), item => JSON.stringify(item)).join('\n') + '\n')
      return saved.size + '/' + claims.size + ' recorded'
    })
  tool('check_draft', 'Validate the saved draft. Repair failures and repeat.', object({}), root => {
    try {
      return execFileSync('qpdac', ['check-draft'], {cwd: root, encoding: 'utf8', stdio: ['ignore','pipe','pipe']})
    } catch (error) {
      return 'Validation failed\n' + (error.stderr || error.message)
    }
  })
}

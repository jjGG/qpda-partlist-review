import { mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

// Copy the built viewer into the Python package's web root, which `qpdac publish` copies to
// the site root. With --check, fail when the packaged bundle differs from a fresh build.

const viewer = fileURLToPath(new URL('../', import.meta.url))
const distribution = resolve(viewer, 'dist')
const manifest = JSON.parse(await readFile(resolve(distribution, '.vite/manifest.json'), 'utf8'))
const check = process.argv.includes('--check')
const destination = resolve(viewer, '../src/qpda_partlist_review/viewer/web')
const entry = 'qpdac/index.html'

function assetsFor (name, seen = new Set()) {
  if (seen.has(name)) return new Set()
  seen.add(name)
  const chunk = manifest[name]
  if (!chunk) throw new Error(`Build manifest is missing ${name}`)
  const assets = new Set([chunk.file, ...(chunk.css ?? []), ...(chunk.assets ?? [])])
  for (const dependency of [...(chunk.imports ?? []), ...(chunk.dynamicImports ?? [])]) {
    for (const asset of assetsFor(dependency, seen)) assets.add(asset)
  }
  return assets
}

async function filesUnder (directory, prefix = '') {
  const files = []
  for (const item of await readdir(directory, { withFileTypes: true })) {
    const path = prefix + item.name
    if (item.isDirectory()) files.push(...await filesUnder(resolve(directory, item.name), `${path}/`))
    else files.push(path)
  }
  return files
}

const files = new Map()
for (const asset of assetsFor(entry)) {
  if (asset !== entry) files.set(asset, await readFile(resolve(distribution, asset)))
}
const index = await readFile(resolve(distribution, entry), 'utf8')
files.set('index.html', Buffer.from(index.replaceAll('../assets/', './assets/')))

if (check) {
  const packaged = await filesUnder(destination).catch(() => [])
  const stale = packaged.filter(path => !files.has(path))
  for (const [path, expected] of files) {
    if (!packaged.includes(path) || !expected.equals(await readFile(resolve(destination, path)))) stale.push(path)
  }
  if (stale.length) throw new Error(`Viewer bundle is stale: ${stale.join(', ')}; run make build-web`)
  console.log(`Viewer bundle matches the TypeScript sources (${files.size} files)`)
} else {
  await rm(destination, { recursive: true, force: true })
  for (const [path, content] of files) {
    const target = resolve(destination, path)
    await mkdir(dirname(target), { recursive: true })
    await writeFile(target, content)
  }
  console.log(`Packaged the viewer (${files.size} files)`)
}

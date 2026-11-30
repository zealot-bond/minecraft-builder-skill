#!/usr/bin/env node
/**
 * `lit studio` — Interactive Browser Litematica Studio Server.
 *
 * Opens any `.litematic`, `.schem`, or `.nbt` in an interactive WebGL orbit viewer
 * with 3D X/Y/Z coordinate rulers, Sub-Region wireframes, Survival Material List HUD,
 * CCVaults quick link, and 1-click `.litematic` / `.schem` downloads!
 */

import { execFileSync } from 'node:child_process'
import { createReadStream, existsSync, mkdtempSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const viewerRoot = path.join(scriptDir, 'renderer_page')

function parseArgs(argv) {
  let file = null
  let port = 4173
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--port') port = parseInt(argv[++i], 10)
    else if (!argv[i].startsWith('-') && !file) file = argv[i]
  }
  if (!file) throw new Error('Usage: node scripts/studio_server.mjs <build.litematic|.schem|.nbt> [--port 4173]')
  return { file: path.resolve(file), port }
}

async function resolveDefaultPackRoot() {
  const indexUrl = await import.meta.resolve('@mattzh72/lodestone')
  const indexPath = fileURLToPath(indexUrl)
  return path.join(path.resolve(path.dirname(indexPath), '..'), 'assets', 'default-pack')
}

async function main() {
  const { file, port } = parseArgs(process.argv.slice(2))
  if (!existsSync(file)) throw new Error(`File not found: ${file}`)

  const tmpDir = mkdtempSync(path.join(os.tmpdir(), 'lit-studio-'))
  const nbtPath = path.join(tmpDir, 'build.nbt')
  const litPath = path.join(tmpDir, 'export.litematic')
  const schPath = path.join(tmpDir, 'export.schem')
  const metaPath = path.join(tmpDir, 'meta.json')

  const pyBin = process.platform === 'win32' ? 'python' : 'python3'
  execFileSync(pyBin, ['-c', `
import json, sys
sys.path.insert(0, ${JSON.stringify(scriptDir)})
from litkit import load_schematic, spatial_map, compute_material_list
proj = load_schematic(${JSON.stringify(file)})
proj.save_nbt(${JSON.stringify(nbtPath)})
proj.save_litematic(${JSON.stringify(litPath)})
proj.save_schem(${JSON.stringify(schPath)})
meta = spatial_map(proj)
meta["materials"] = compute_material_list(proj)
with open(${JSON.stringify(metaPath)}, "w", encoding="utf-8") as f:
    json.dump(meta, f)
`], { stdio: 'inherit' })

  const defaultPackRoot = await resolveDefaultPackRoot()
  const server = await createServer({
    root: viewerRoot,
    server: { host: '127.0.0.1', port, strictPort: false },
    plugins: [
      {
        name: 'lit-studio-routes',
        configureServer(srv) {
          srv.middlewares.use((req, res, next) => {
            const url = (req.url || '').split('?')[0]
            const map = {
              '/__mc_render__/build.nbt': [nbtPath, 'application/octet-stream'],
              '/__mc_render__/export.litematic': [litPath, 'application/octet-stream'],
              '/__mc_render__/export.schem': [schPath, 'application/octet-stream'],
              '/__mc_render__/meta.json': [metaPath, 'application/json'],
            }
            if (map[url]) {
              res.statusCode = 200
              res.setHeader('Content-Type', map[url][1])
              createReadStream(map[url][0]).pipe(res)
              return
            }
            if (url.startsWith('/__mc_render__/default-pack/')) {
              const rel = url.slice('/__mc_render__/default-pack/'.length)
              const fp = path.resolve(defaultPackRoot, rel)
              if (fp.startsWith(defaultPackRoot) && existsSync(fp)) {
                res.statusCode = 200
                res.setHeader('Content-Type', fp.endsWith('.json') ? 'application/json' : (fp.endsWith('.png') ? 'image/png' : 'application/octet-stream'))
                createReadStream(fp).pipe(res)
                return
              }
            }
            next()
          })
        },
      },
    ],
  })

  await server.listen()
  const actualPort = server.httpServer.address().port
  console.log(`\nLitematica Web Studio running at: http://127.0.0.1:${actualPort}/index.html?studio=1\nPress Ctrl+C to stop.`)
}

main().catch(err => {
  console.error(err?.stack || String(err))
  process.exit(1)
})

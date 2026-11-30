#!/usr/bin/env node
/**
 * Litematica 26.3 HD Studio Photography Rig (`render_textured.mjs`).
 *
 * Accepts `.litematic`, `.schem` (v2/v3), or `.nbt` directly!
 * Modes:
 *   --rig full     24+ HD shots: 8 establishing/aerial/night views + 4 player eye-level walkthrough
 *                  views + automatic 2-angle close-ups of EVERY Litematica SubRegion structure!
 *   --rig asset    4 tight close-up inspection views (front, side, back, top) of a single asset/building
 *   --shots ...    Custom shot list (hero,top,ne,nw,se,sw,low_se,low_nw,night,eye_n,eye_s,eye_e,eye_w,closeups)
 *   --cameras json Optional JSON file of extra `{name, position, target, fov, lighting}` cameras
 */

import { execFileSync, spawn } from 'node:child_process'
import { createReadStream, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const viewerRoot = path.join(scriptDir, 'renderer_page')

function findPlaywrightChromes() {
  const found = []
  const pwDirs = [
    path.join(os.homedir(), '.cache', 'ms-playwright'),
    path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright'),
    process.env.LOCALAPPDATA ? path.join(process.env.LOCALAPPDATA, 'ms-playwright') : null,
  ].filter(Boolean)

  const relCandidates = [
    ['chrome-linux', 'chrome'],
    ['chrome-linux64', 'chrome'],
    ['chrome-linux', 'headless_shell'],
    ['chrome-headless-shell-linux64', 'chrome-headless-shell'],
    ['chrome-mac', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'],
    ['chrome-win', 'chrome.exe'],
    ['chrome-win64', 'chrome.exe'],
  ]

  for (const pwDir of pwDirs) {
    if (!existsSync(pwDir)) continue
    try {
      const entries = readdirSync(pwDir).sort().reverse()
      // Always prefer full `chromium-*` binaries over `chromium_headless_shell-*`!
      const ordered = [
        ...entries.filter(e => e.startsWith('chromium-')),
        ...entries.filter(e => e.startsWith('chromium_headless_shell-')),
      ]
      for (const e of ordered) {
        for (const rel of relCandidates) {
          const p = path.join(pwDir, e, ...rel)
          if (existsSync(p)) found.push(p)
        }
      }
    } catch {}
  }
  return found
}

function pickChrome() {
  const candidates = [
    process.env.CHROME,
    ...findPlaywrightChromes(),
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/brave-browser',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  ].filter(Boolean)
  for (const c of candidates) {
    if (existsSync(c)) return c
  }
  throw new Error('No Chromium binary found. Set CHROME=/path/to/chrome or install Playwright chromium.')
}

function parseArgs(argv) {
  const opt = {
    input: null,
    outdir: 'renders',
    rig: null,
    shots: 'hero,top,ne,nw,se,sw,night',
    width: 1440,
    height: 920,
    prefix: null,
    grid: false,
    bboxes: false,
    cutaway: null,
    groundY: 6,
    camerasFile: null,
    caption: false,
  }
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i]
    if (a === '--nbt' || a === '--input') opt.input = argv[++i]
    else if (a === '--outdir') opt.outdir = argv[++i]
    else if (a === '--rig') opt.rig = argv[++i]
    else if (a === '--shots') opt.shots = argv[++i]
    else if (a === '--width') opt.width = parseInt(argv[++i], 10)
    else if (a === '--height') opt.height = parseInt(argv[++i], 10)
    else if (a === '--prefix') opt.prefix = argv[++i]
    else if (a === '--grid') opt.grid = true
    else if (a === '--no-grid') opt.grid = false
    else if (a === '--bboxes') opt.bboxes = true
    else if (a === '--cutaway') opt.cutaway = argv[++i]
    else if (a === '--ground-y') opt.groundY = parseFloat(argv[++i])
    else if (a === '--cameras') opt.camerasFile = argv[++i]
    else if (a === '--caption') opt.caption = true
    else if (!a.startsWith('-') && !opt.input) opt.input = a
  }
  if (!opt.input) {
    throw new Error('Usage: node scripts/render_textured.mjs <build.litematic|.schem|.nbt> [--rig full|asset] [--outdir renders]')
  }
  return opt
}

function prepareRenderableNbt(inputPath, cutawaySpec, tmpDir) {
  const outNbt = path.join(tmpDir, 'prepared.nbt')
  const outMeta = path.join(tmpDir, 'meta.json')
  const pyCode = `
import json, sys
sys.path.insert(0, ${JSON.stringify(scriptDir)})
from litkit import load_schematic, spatial_map, compute_material_list, LitematicaProject

proj = load_schematic(${JSON.stringify(path.resolve(inputPath))})
meta = spatial_map(proj)
meta["materials"] = compute_material_list(proj)[:40]

cut = ${JSON.stringify(cutawaySpec || '')}.strip()
if cut:
    ax, rng = cut.split(":", 1)
    ax = ax.strip().lower()
    lo_s, hi_s = rng.split("..", 1)
    lo = int(lo_s) if lo_s.strip() else 0
    flat = proj.flatten()
    hi = int(hi_s) if hi_s.strip() else (flat.sx if ax=='x' else (flat.sy if ax=='y' else flat.sz)) - 1
    cproj = LitematicaProject(name=proj.name, author=proj.author, mc_version=proj.data_version)
    creg = cproj.create_region("cutaway", flat.sx, flat.sy, flat.sz)
    for y in range(flat.sy):
        for z in range(flat.sz):
            for x in range(flat.sx):
                coord = x if ax == "x" else (y if ax == "y" else z)
                if lo <= coord <= hi:
                    nm, pr = flat.get_state(x, y, z)
                    if nm != "minecraft:air":
                        creg.set(x, y, z, (nm, pr))
    cproj.save_nbt(${JSON.stringify(outNbt)})
else:
    proj.save_nbt(${JSON.stringify(outNbt)})

with open(${JSON.stringify(outMeta)}, "w", encoding="utf-8") as f:
    json.dump(meta, f)
`
  const pyBin = process.platform === 'win32' ? 'python' : 'python3'
  execFileSync(pyBin, ['-c', pyCode], { stdio: 'inherit' })
  return { nbtPath: outNbt, metaPath: outMeta }
}

async function resolveDefaultPackRoot() {
  const indexUrl = await import.meta.resolve('@mattzh72/lodestone')
  const indexPath = fileURLToPath(indexUrl)
  return path.join(path.resolve(path.dirname(indexPath), '..'), 'assets', 'default-pack')
}

function buildShotPlan(opt, size, meta) {
  const [sx, sy, sz] = size
  const cx = sx * 0.5
  const cz = sz * 0.5
  const gy = opt.groundY
  const span = Math.max(sx, sz)
  const targetMid = [cx, Math.min(sy * 0.42, gy + 18), cz]
  const dist = Math.max(24, span * 1.18)
  const elev = Math.max(14, span * 0.52)

  const shots = []

  // Mode 1: Asset Close-Up Inspection Rig (4 crisp angles around a single building/tree/prop)
  if (opt.rig === 'asset') {
    const aspan = Math.max(sx, sy * 1.05, sz)
    const adist = Math.max(12, aspan * 1.45)
    const atgt = [cx, sy * 0.46, cz]
    shots.push(
      { name: '01_front_34', position: [cx + adist * 0.72, sy * 0.62 + 4, cz + adist * 0.76], target: atgt, fov: 44, lighting: 'day' },
      { name: '02_side_golden', position: [cx - adist * 0.78, sy * 0.58 + 4, cz + adist * 0.68], target: atgt, fov: 44, lighting: 'golden' },
      { name: '03_rear_34', position: [cx - adist * 0.72, sy * 0.65 + 4, cz - adist * 0.76], target: atgt, fov: 44, lighting: 'day' },
      { name: '04_top_down', position: [cx + 0.01, sy + adist * 0.95, cz + aspan * 0.18], target: [cx, sy * 0.35, cz], fov: 45, lighting: 'day' },
    )
    return shots
  }

  // Mode 2: Full 24+ Studio Photography Rig!
  const requested = opt.rig === 'full'
    ? [
        'hero', 'hero_day', 'top', 'ne', 'nw', 'se', 'sw', 'low_se', 'low_nw', 'night',
        'eye_n', 'eye_s', 'eye_e', 'eye_w', 'closeups',
      ]
    : opt.shots.split(',').map(s => s.trim().toLowerCase()).filter(Boolean)

  for (const s of requested) {
    if (s === 'hero') {
      shots.push({ name: '01_hero_golden', position: [cx + dist * 0.76, targetMid[1] + elev * 0.76, cz + dist * 0.80], target: targetMid, fov: 46, lighting: 'golden' })
    } else if (s === 'hero_day') {
      shots.push({ name: '02_hero_day', position: [cx + dist * 0.74, targetMid[1] + elev * 0.66, cz + dist * 0.78], target: targetMid, fov: 46, lighting: 'day' })
    } else if (s === 'top') {
      shots.push({ name: '03_aerial_top', position: [cx + 0.01, Math.max(sy + 26, span * 1.40), cz + span * 0.16], target: [cx, gy + 4, cz], fov: 46, lighting: 'day' })
    } else if (s === 'ne') {
      shots.push({ name: '04_aerial_ne', position: [cx + dist * 0.78, targetMid[1] + elev * 0.72, cz - dist * 0.78], target: targetMid, fov: 46, lighting: 'day' })
    } else if (s === 'nw') {
      shots.push({ name: '05_aerial_nw', position: [cx - dist * 0.78, targetMid[1] + elev * 0.72, cz - dist * 0.78], target: targetMid, fov: 46, lighting: 'day' })
    } else if (s === 'se') {
      shots.push({ name: '06_aerial_se', position: [cx + dist * 0.78, targetMid[1] + elev * 0.72, cz + dist * 0.78], target: targetMid, fov: 46, lighting: 'day' })
    } else if (s === 'sw') {
      shots.push({ name: '07_aerial_sw', position: [cx - dist * 0.78, targetMid[1] + elev * 0.72, cz + dist * 0.78], target: targetMid, fov: 46, lighting: 'day' })
    } else if (s === 'low_se') {
      shots.push({ name: '08_low_cinematic_se', position: [cx + span * 0.56, gy + 14, cz + span * 0.56], target: [cx, gy + 16, cz], fov: 52, lighting: 'golden' })
    } else if (s === 'low_nw') {
      shots.push({ name: '09_low_cinematic_nw', position: [cx - span * 0.56, gy + 14, cz - span * 0.56], target: [cx, gy + 16, cz], fov: 52, lighting: 'day' })
    } else if (s === 'night') {
      shots.push({ name: '10_night_glow', position: [cx + dist * 0.74, targetMid[1] + elev * 0.68, cz + dist * 0.78], target: targetMid, fov: 46, lighting: 'night' })
    } else if (s === 'eye_n') {
      shots.push({ name: '11_eye_spawn_north', position: [cx, gy + 2.2, cz + 2], target: [cx, gy + 5.5, cz - 28], fov: 66, lighting: 'day' })
    } else if (s === 'eye_s') {
      shots.push({ name: '12_eye_spawn_south', position: [cx, gy + 2.2, cz - 2], target: [cx, gy + 5.5, cz + 28], fov: 66, lighting: 'day' })
    } else if (s === 'eye_e') {
      shots.push({ name: '13_eye_spawn_east', position: [cx - 2, gy + 2.2, cz], target: [cx + 28, gy + 5.5, cz], fov: 66, lighting: 'day' })
    } else if (s === 'eye_w') {
      shots.push({ name: '14_eye_spawn_west', position: [cx + 2, gy + 2.2, cz], target: [cx - 28, gy + 5.5, cz], fov: 66, lighting: 'day' })
    } else if (s === 'closeups' && meta?.regions) {
      let cIdx = 15
      for (const reg of meta.regions) {
        const nm = reg.name
        // Skip full-map base terrain/cloud layers for per-structure closeups
        if (nm.includes('ground') || nm.includes('terrain') || nm.includes('cloud') || nm === 'main') continue
        const [ox, oy, oz] = reg.origin
        const [rsx, rsy, rsz] = reg.size
        const rcx = ox + rsx * 0.5
        const rcy = oy + rsy * 0.45
        const rcz = oz + rsz * 0.5
        const rspan = Math.max(rsx, rsy * 0.9, rsz)
        const rdist = Math.max(14, rspan * 1.38)
        // Aim from the spawn center side toward the structure so we see its front facade!
        let vx = cx - rcx
        let vz = cz - rcz
        const vlen = Math.hypot(vx, vz) || 1
        vx /= vlen; vz /= vlen
        const px1 = rcx + vx * rdist * 0.90 - vz * rdist * 0.40
        const pz1 = rcz + vz * rdist * 0.90 + vx * rdist * 0.40
        const px2 = rcx + vx * rdist * 0.55 + vz * rdist * 0.78
        const pz2 = rcz + vz * rdist * 0.55 - vx * rdist * 0.78
        const slug = nm.replace(/[^a-z0-9_]+/gi, '_').toLowerCase()
        shots.push({
          name: `${String(cIdx++).padStart(2, '0')}_closeup_${slug}_a`,
          position: [px1, rcy + Math.max(6, rsy * 0.45), pz1],
          target: [rcx, rcy, rcz],
          fov: 45,
          lighting: 'day',
        })
        shots.push({
          name: `${String(cIdx++).padStart(2, '0')}_closeup_${slug}_b`,
          position: [px2, rcy + Math.max(5, rsy * 0.35), pz2],
          target: [rcx, rcy, rcz],
          fov: 45,
          lighting: 'golden',
        })
      }
    }
  }

  if (opt.camerasFile && existsSync(opt.camerasFile)) {
    const extra = JSON.parse(readFileSync(opt.camerasFile, 'utf-8'))
    for (const cam of extra) shots.push(cam)
  }

  return shots
}

class CdpSession {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl)
    this.nextId = 1
    this.pending = new Map()
  }
  async connect() {
    await new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve, { once: true })
      this.ws.addEventListener('error', reject, { once: true })
    })
    this.ws.addEventListener('message', ev => {
      const msg = JSON.parse(typeof ev.data === 'string' ? ev.data : ev.data.toString())
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id)
        this.pending.delete(msg.id)
        if (msg.error) reject(new Error(JSON.stringify(msg.error)))
        else resolve(msg.result)
      }
    })
  }
  send(method, params = {}) {
    const id = this.nextId++
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject })
      this.ws.send(JSON.stringify({ id, method, params }))
    })
  }
  async evalAsync(expression) {
    const res = await this.send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true,
    })
    if (res.exceptionDetails) {
      throw new Error(`Renderer JS error: ${res.exceptionDetails.text || JSON.stringify(res.exceptionDetails)}`)
    }
    return res.result?.value
  }
  close() {
    try { this.ws.close() } catch {}
  }
}

async function launchHeadlessChrome(chromeBin, width, height, tmpDir) {
  const isHeadlessShell = path.basename(chromeBin).includes('headless')
  const userDataDir = path.join(tmpDir, 'chrome-profile')
  mkdirSync(userDataDir, { recursive: true })
  const args = [
    ...(isHeadlessShell ? [] : ['--headless=new']),
    `--user-data-dir=${userDataDir}`,
    '--no-first-run',
    '--no-default-browser-check',
    '--no-sandbox',
    '--disable-setuid-sandbox',
    '--disable-dev-shm-usage',
    '--disable-background-networking',
    '--disable-sync',
    '--password-store=basic',
    '--use-mock-keychain',
    '--use-gl=angle',
    '--use-angle=swiftshader',
    '--enable-unsafe-swiftshader',
    '--enable-webgl',
    '--ignore-gpu-blocklist',
    `--window-size=${width},${height}`,
    '--remote-debugging-port=0',
    'about:blank',
  ]
  const proc = spawn(chromeBin, args, {
    stdio: ['ignore', 'ignore', 'pipe'],
    env: { ...process.env, DBUS_SESSION_BUS_ADDRESS: '/dev/null' },
  })
  let stderrBuf = ''
  const wsUrl = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`Timed out waiting for Chrome DevTools (${chromeBin}):\n${stderrBuf}`)), 45000)
    proc.stderr.on('data', chunk => {
      stderrBuf += chunk.toString()
      const m = stderrBuf.match(/DevTools listening on (ws:\/\/[^\s]+)/)
      if (m) {
        clearTimeout(timer)
        resolve(m[1])
      }
    })
    proc.once('exit', code => {
      clearTimeout(timer)
      reject(new Error(`Chrome exited early (${code}):\n${stderrBuf}`))
    })
  })
  return { proc, wsUrl }
}

async function main() {
  const opt = parseArgs(process.argv.slice(2))
  const inputPath = path.resolve(opt.input)
  if (!existsSync(inputPath)) throw new Error(`File not found: ${inputPath}`)
  mkdirSync(opt.outdir, { recursive: true })

  const tmpDir = mkdtempSync(path.join(os.tmpdir(), 'lit-render-'))
  let server = null
  let chrome = null
  let pageSession = null

  try {
    const { nbtPath, metaPath } = prepareRenderableNbt(inputPath, opt.cutaway, tmpDir)
    const meta = JSON.parse(readFileSync(metaPath, 'utf-8'))
    const defaultPackRoot = await resolveDefaultPackRoot()
    const chromeBin = pickChrome()

    server = await createServer({
      root: viewerRoot,
      logLevel: 'error',
      server: { host: '127.0.0.1', port: 0, strictPort: false },
      plugins: [
        {
          name: 'lit-render-assets',
          configureServer(srv) {
            srv.middlewares.use((req, res, next) => {
              const url = (req.url || '').split('?')[0]
              if (url === '/__mc_render__/build.nbt') {
                res.statusCode = 200
                res.setHeader('Content-Type', 'application/octet-stream')
                createReadStream(nbtPath).pipe(res)
                return
              }
              if (url === '/__mc_render__/meta.json') {
                res.statusCode = 200
                res.setHeader('Content-Type', 'application/json')
                createReadStream(metaPath).pipe(res)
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
    const port = server.httpServer.address().port
    const pageUrl = `http://127.0.0.1:${port}/index.html`

    chrome = await launchHeadlessChrome(chromeBin, opt.width, opt.height, tmpDir)
    const browserSession = new CdpSession(chrome.wsUrl)
    await browserSession.connect()
    const { targetInfos } = await browserSession.send('Target.getTargets')
    const pageTarget = targetInfos.find(t => t.type === 'page')
    browserSession.close()

    const wsOrigin = new URL(chrome.wsUrl).origin
    pageSession = new CdpSession(`${wsOrigin}/devtools/page/${pageTarget.targetId}`)
    await pageSession.connect()
    await pageSession.send('Page.enable')
    await pageSession.send('Runtime.enable')
    await pageSession.send('Emulation.setDeviceMetricsOverride', {
      width: opt.width,
      height: opt.height,
      deviceScaleFactor: 1,
      mobile: false,
    })
    await pageSession.send('Page.navigate', { url: pageUrl })

    let state = null
    for (let i = 0; i < 160; i++) {
      state = await pageSession.evalAsync(`
        window.__MC_RENDER__
          ? { ready: window.__MC_RENDER__.ready, error: window.__MC_RENDER__.error, size: window.__MC_RENDER__.size, blocks: window.__MC_RENDER__.blocks }
          : null
      `)
      if (state?.error) throw new Error(`WebGL error: ${state.error}`)
      if (state?.ready) break
      await sleep(250)
    }
    if (!state?.ready) throw new Error('Timed out waiting for WebGL structure mesh')

    const shots = buildShotPlan(opt, state.size, meta)
    const written = []
    let untextured = []

    for (const shot of shots) {
      const cfg = {
        ...shot,
        width: opt.width,
        height: opt.height,
        grid: opt.grid,
        bboxes: opt.bboxes,
        caption: opt.caption ? `${meta.name || 'Build'}  |  ${shot.name}` : '',
      }
      const res = await pageSession.evalAsync(`window.__MC_RENDER__.renderShot(${JSON.stringify(cfg)})`)
      untextured = res.untextured || []
      const b64 = res.dataUrl.replace(/^data:image\/png;base64,/, '')
      const fname = opt.prefix ? `${opt.prefix}-${shot.name}.png` : `${shot.name}.png`
      const outPath = path.join(opt.outdir, fname)
      writeFileSync(outPath, Buffer.from(b64, 'base64'))
      written.push({ shot: shot.name, path: path.resolve(outPath) })
    }

    console.log(JSON.stringify({
      ok: true,
      input: inputPath,
      size: state.size,
      blocks: state.blocks,
      shot_count: written.length,
      untextured,
      renders: written,
    }, null, 2))
  } finally {
    if (pageSession) pageSession.close()
    if (chrome?.proc) { try { chrome.proc.kill('SIGKILL') } catch {} }
    if (server) {
      await Promise.race([server.close().catch(() => {}), sleep(400)])
    }
    try { rmSync(tmpDir, { recursive: true, force: true }) } catch {}
  }
}

main()
  .then(() => process.exit(0))
  .catch(err => {
    console.error(err?.stack || String(err))
    process.exit(1)
  })

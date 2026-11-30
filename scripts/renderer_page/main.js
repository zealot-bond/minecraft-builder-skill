import { mat4, vec3, vec4 } from 'gl-matrix'
import {
  NbtFile,
  NbtString,
  Structure,
  ThreeStructureRenderer,
  loadDefaultPackResources,
} from '@mattzh72/lodestone'

const missingBlocks = new Set()
const origWarn = console.warn.bind(console)
console.warn = (...args) => {
  const msg = args.map(String).join(' ')
  if (msg === 'parent minecraft:builtin/entity does not exist!') return
  const m = msg.match(/minecraft:[a-z0-9_]+/g)
  if (m && (msg.toLowerCase().includes('missing') || msg.toLowerCase().includes('not exist') || msg.toLowerCase().includes('unknown'))) {
    for (const id of m) missingBlocks.add(id)
  }
  origWarn(...args)
}

// Vibrant, shader-inspired Minecraft daylight / golden-hour / night studio presets
const LIGHTING = {
  day: {
    direction: vec3.fromValues(0.48, 0.84, 0.36),
    color: [1.0, 0.98, 0.92],
    ambientColor: [0.68, 0.80, 1.0],
    fillColor: [0.46, 0.58, 0.78],
    rimColor: [1.0, 0.96, 0.86],
    intensity: 1.42,
    ambientIntensity: 0.72,
    fillIntensity: 0.38,
    rimIntensity: 0.42,
    exposure: 1.14,
    sky: {
      zenithColor: [0.18, 0.48, 0.94],
      horizonColor: [0.66, 0.86, 1.0],
      groundColor: [0.28, 0.38, 0.48],
      sunGlowColor: [1.0, 0.96, 0.82],
      sunGlowIntensity: 0.35,
      sunGlowExponent: 18,
      stars: { enabled: false },
    },
    fog: { color: [0.72, 0.88, 1.0], density: 0.00004, heightFalloff: 0.0012 },
    shadow: { enabled: true, intensity: 0.48, softness: 0.65 },
    emissive: { range: 16, intensity: 0.95, tint: [1.0, 0.92, 0.74] },
  },
  golden: {
    direction: vec3.fromValues(0.66, 0.38, 0.46),
    color: [1.0, 0.84, 0.62],
    ambientColor: [0.66, 0.68, 0.90],
    fillColor: [0.44, 0.48, 0.72],
    rimColor: [1.0, 0.78, 0.52],
    intensity: 1.38,
    ambientIntensity: 0.64,
    fillIntensity: 0.34,
    rimIntensity: 0.52,
    exposure: 1.12,
    sky: {
      zenithColor: [0.16, 0.32, 0.72],
      horizonColor: [0.98, 0.74, 0.58],
      groundColor: [0.22, 0.20, 0.28],
      sunGlowColor: [1.0, 0.82, 0.55],
      sunGlowIntensity: 0.55,
      sunGlowExponent: 12,
      stars: { enabled: false },
    },
    fog: { color: [0.94, 0.78, 0.70], density: 0.00005, heightFalloff: 0.0012 },
    shadow: { enabled: true, intensity: 0.50, softness: 0.70 },
    emissive: { range: 18, intensity: 1.25, tint: [1.0, 0.88, 0.66] },
  },
  night: {
    direction: vec3.fromValues(-0.34, 0.56, -0.44),
    color: [0.58, 0.72, 1.0],
    ambientColor: [0.34, 0.44, 0.74],
    fillColor: [0.16, 0.22, 0.42],
    rimColor: [0.52, 0.68, 1.0],
    intensity: 0.36,
    ambientIntensity: 0.52,
    fillIntensity: 0.24,
    rimIntensity: 0.46,
    exposure: 1.06,
    sky: {
      zenithColor: [0.015, 0.028, 0.085],
      horizonColor: [0.055, 0.095, 0.22],
      groundColor: [0.02, 0.025, 0.045],
      sunGlowColor: [0.52, 0.66, 1.0],
      sunGlowIntensity: 0.26,
      sunGlowExponent: 18,
      stars: { enabled: true, density: 0.82, brightness: 0.98 },
    },
    fog: { color: [0.04, 0.06, 0.13], density: 0.00004, heightFalloff: 0.0008 },
    shadow: { enabled: true, intensity: 0.28, softness: 0.78 },
    emissive: { range: 24, intensity: 1.95, tint: [1.0, 0.88, 0.64] },
  },
}

const PACK_ALIASES = {
  'minecraft:iron_chain': 'minecraft:chain',
  'minecraft:copper_chain': 'minecraft:chain',
  'minecraft:exposed_copper_chain': 'minecraft:chain',
  'minecraft:weathered_copper_chain': 'minecraft:chain',
  'minecraft:oxidized_copper_chain': 'minecraft:chain',
  'minecraft:waxed_copper_chain': 'minecraft:chain',
  'minecraft:waxed_exposed_copper_chain': 'minecraft:chain',
  'minecraft:waxed_weathered_copper_chain': 'minecraft:chain',
  'minecraft:waxed_oxidized_copper_chain': 'minecraft:chain',
  'minecraft:copper_lantern': 'minecraft:lantern',
  'minecraft:exposed_copper_lantern': 'minecraft:lantern',
  'minecraft:weathered_copper_lantern': 'minecraft:soul_lantern',
  'minecraft:oxidized_copper_lantern': 'minecraft:soul_lantern',
  'minecraft:waxed_copper_lantern': 'minecraft:lantern',
  'minecraft:waxed_exposed_copper_lantern': 'minecraft:lantern',
  'minecraft:waxed_weathered_copper_lantern': 'minecraft:soul_lantern',
  'minecraft:waxed_oxidized_copper_lantern': 'minecraft:soul_lantern',
  'minecraft:copper_bars': 'minecraft:iron_bars',
  'minecraft:exposed_copper_bars': 'minecraft:iron_bars',
  'minecraft:weathered_copper_bars': 'minecraft:iron_bars',
  'minecraft:oxidized_copper_bars': 'minecraft:iron_bars',
  'minecraft:waxed_copper_bars': 'minecraft:iron_bars',
  'minecraft:waxed_exposed_copper_bars': 'minecraft:iron_bars',
  'minecraft:waxed_weathered_copper_bars': 'minecraft:iron_bars',
  'minecraft:waxed_oxidized_copper_bars': 'minecraft:iron_bars',
  'minecraft:pale_oak_planks': 'minecraft:birch_planks',
  'minecraft:pale_oak_stairs': 'minecraft:birch_stairs',
  'minecraft:pale_oak_slab': 'minecraft:birch_slab',
  'minecraft:pale_oak_fence': 'minecraft:birch_fence',
  'minecraft:pale_oak_fence_gate': 'minecraft:birch_fence_gate',
  'minecraft:pale_oak_door': 'minecraft:birch_door',
  'minecraft:pale_oak_trapdoor': 'minecraft:birch_trapdoor',
  'minecraft:pale_oak_log': 'minecraft:birch_log',
  'minecraft:stripped_pale_oak_log': 'minecraft:stripped_birch_log',
  'minecraft:pale_oak_wood': 'minecraft:birch_wood',
  'minecraft:stripped_pale_oak_wood': 'minecraft:stripped_birch_wood',
  'minecraft:pale_oak_leaves': 'minecraft:azalea_leaves',
  'minecraft:pale_moss_block': 'minecraft:moss_block',
  'minecraft:pale_moss_carpet': 'minecraft:moss_carpet',
  'minecraft:pale_hanging_moss': 'minecraft:hanging_roots',
  'minecraft:resin_bricks': 'minecraft:red_nether_bricks',
  'minecraft:resin_brick_stairs': 'minecraft:red_nether_brick_stairs',
  'minecraft:resin_brick_slab': 'minecraft:red_nether_brick_slab',
  'minecraft:resin_brick_wall': 'minecraft:red_nether_brick_wall',
  'minecraft:chiseled_resin_bricks': 'minecraft:chiseled_red_sandstone',
  'minecraft:wildflowers': 'minecraft:pink_petals',
  'minecraft:leaf_litter': 'minecraft:pink_petals',
  'minecraft:bush': 'minecraft:fern',
  'minecraft:firefly_bush': 'minecraft:flowering_azalea',
  'minecraft:short_dry_grass': 'minecraft:dead_bush',
  'minecraft:tall_dry_grass': 'minecraft:tall_grass',
  'minecraft:cactus_flower': 'minecraft:pink_tulip',
  'minecraft:grass': 'minecraft:short_grass',
}

function normalizePaletteForPack(rootCompound, resources) {
  const unmapped = []
  try {
    const palList = rootCompound.getList?.('palette')
    const items = palList?.items ?? []
    for (const entry of items) {
      const nameStr = entry.getString?.('Name')
      if (!nameStr) continue
      const mapped = PACK_ALIASES[nameStr] ?? nameStr
      if (mapped !== nameStr && entry.set) {
        entry.set('Name', new NbtString(mapped))
      }
      const shortId = mapped.replace(/^minecraft:/, '')
      if (resources?.getBlockDefinition && !resources.getBlockDefinition(mapped) && !resources.getBlockDefinition(shortId) && shortId !== 'air') {
        unmapped.push(nameStr)
      }
    }
  } catch (err) {
    console.warn('Palette alias check warning:', err)
  }
  return [...new Set(unmapped)]
}

function projectPoint(mvp, x, y, z, width, height) {
  const v = vec4.fromValues(x, y, z, 1.0)
  vec4.transformMat4(v, v, mvp)
  if (v[3] <= 0.05) return null
  const ndcX = v[0] / v[3]
  const ndcY = v[1] / v[3]
  if (ndcX < -1.4 || ndcX > 1.4 || ndcY < -1.4 || ndcY > 1.4) return null
  return [
    (ndcX * 0.5 + 0.5) * width,
    (1.0 - (ndcY * 0.5 + 0.5)) * height,
  ]
}

function drawLine3D(ctx, mvp, p1, p2, width, height) {
  const s1 = projectPoint(mvp, p1[0], p1[1], p1[2], width, height)
  const s2 = projectPoint(mvp, p2[0], p2[1], p2[2], width, height)
  if (!s1 || !s2) return
  ctx.beginPath()
  ctx.moveTo(s1[0], s1[1])
  ctx.lineTo(s2[0], s2[1])
  ctx.stroke()
}

function drawCoordinateOverlay(hudCanvas, cam, size, meta, opts = {}) {
  const w = hudCanvas.width
  const h = hudCanvas.height
  const ctx = hudCanvas.getContext('2d')
  ctx.clearRect(0, 0, w, h)

  if (!opts.grid && !opts.bboxes && !opts.caption) return

  const proj = mat4.create()
  const view = mat4.create()
  const mvp = mat4.create()
  mat4.perspective(proj, (cam.fov * Math.PI) / 180.0, w / Math.max(1, h), 0.1, 3000.0)
  mat4.lookAt(view, cam.position, cam.target, [0, 1, 0])
  mat4.multiply(mvp, proj, view)

  const [sx, sy, sz] = size
  ctx.font = 'bold 12px ui-monospace, SFMono-Regular, Menlo, monospace'

  if (opts.grid) {
    const step = Math.max(5, Math.ceil(Math.max(sx, sz) / 12 / 5) * 5)
    ctx.lineWidth = 1
    ctx.strokeStyle = 'rgba(130, 175, 235, 0.25)'
    for (let x = 0; x <= sx; x += step) drawLine3D(ctx, mvp, [x, 0, 0], [x, 0, sz], w, h)
    for (let z = 0; z <= sz; z += step) drawLine3D(ctx, mvp, [0, 0, z], [sx, 0, z], w, h)

    ctx.lineWidth = 2.2
    ctx.strokeStyle = 'rgba(255, 95, 95, 0.90)'
    drawLine3D(ctx, mvp, [0, 0, 0], [sx, 0, 0], w, h)
    ctx.strokeStyle = 'rgba(90, 235, 130, 0.90)'
    drawLine3D(ctx, mvp, [0, 0, 0], [0, sy, 0], w, h)
    ctx.strokeStyle = 'rgba(80, 200, 255, 0.90)'
    drawLine3D(ctx, mvp, [0, 0, 0], [0, 0, sz], w, h)

    const drawBadge = (pt3, label, color) => {
      const sp = projectPoint(mvp, pt3[0], pt3[1], pt3[2], w, h)
      if (!sp) return
      const tw = ctx.measureText(label).width
      ctx.fillStyle = 'rgba(13, 17, 23, 0.78)'
      ctx.fillRect(sp[0] - 3, sp[1] - 11, tw + 6, 15)
      ctx.fillStyle = color
      ctx.fillText(label, sp[0], sp[1])
    }
    drawBadge([0, 0, 0], '(0,0,0)', '#ffffff')
    for (let x = step; x <= sx; x += step) drawBadge([x, 0, 0], `X${x}`, '#ff8080')
    for (let y = step; y <= sy; y += step) drawBadge([0, y, 0], `Y${y}`, '#7ee787')
    for (let z = step; z <= sz; z += step) drawBadge([0, 0, z], `Z${z}`, '#79c0ff')
  }

  if (opts.bboxes && meta?.regions) {
    const palette = ['#f0883e', '#a371f7', '#3fb950', '#58a6ff', '#f778ba', '#d29922']
    meta.regions.forEach((reg, idx) => {
      const col = palette[idx % palette.length]
      const [ox, oy, oz] = reg.origin
      const [rsx, rsy, rsz] = reg.size
      const x1 = ox, y1 = oy, z1 = oz
      const x2 = ox + rsx, y2 = oy + rsy, z2 = oz + rsz
      ctx.strokeStyle = col
      ctx.lineWidth = 1.6
      const edges = [
        [[x1,y1,z1],[x2,y1,z1]], [[x2,y1,z1],[x2,y1,z2]], [[x2,y1,z2],[x1,y1,z2]], [[x1,y1,z2],[x1,y1,z1]],
        [[x1,y2,z1],[x2,y2,z1]], [[x2,y2,z1],[x2,y2,z2]], [[x2,y2,z2],[x1,y2,z2]], [[x1,y2,z2],[x1,y2,z1]],
        [[x1,y1,z1],[x1,y2,z1]], [[x2,y1,z1],[x2,y2,z1]], [[x2,y1,z2],[x2,y2,z2]], [[x1,y1,z2],[x1,y2,z2]],
      ]
      for (const [a, b] of edges) drawLine3D(ctx, mvp, a, b, w, h)
      const lblPt = projectPoint(mvp, (x1 + x2) * 0.5, y2 + 0.4, (z1 + z2) * 0.5, w, h)
      if (lblPt) {
        const txt = `[${reg.name}] ${rsx}x${rsy}x${rsz}`
        const tw = ctx.measureText(txt).width
        ctx.fillStyle = 'rgba(13, 17, 23, 0.82)'
        ctx.fillRect(lblPt[0] - tw / 2 - 4, lblPt[1] - 11, tw + 8, 15)
        ctx.fillStyle = col
        ctx.fillText(txt, lblPt[0] - tw / 2, lblPt[1])
      }
    })
  }

  if (opts.caption) {
    const info = opts.caption
    const tw = ctx.measureText(info).width
    ctx.fillStyle = 'rgba(13, 17, 23, 0.72)'
    ctx.fillRect(14, 14, tw + 18, 24)
    ctx.fillStyle = '#e6edf3'
    ctx.fillText(info, 23, 30)
  }
}

async function init() {
  const canvas = document.getElementById('render-canvas')
  const hudCanvas = document.getElementById('hud-canvas')

  const [nbtResp, metaResp, pack] = await Promise.all([
    fetch('/__mc_render__/build.nbt'),
    fetch('/__mc_render__/meta.json').then(r => (r.ok ? r.json() : null)).catch(() => null),
    loadDefaultPackResources({
      baseUrl: new URL('/__mc_render__/default-pack/', window.location.href).toString(),
    }),
  ])
  if (!nbtResp.ok) throw new Error(`NBT fetch failed: ${nbtResp.status}`)
  const bytes = new Uint8Array(await nbtResp.arrayBuffer())
  const nbt = NbtFile.read(bytes)
  const unmapped = normalizePaletteForPack(nbt.root, pack.resources)
  const structure = Structure.fromNbt(nbt.root)
  const size = structure.getSize()
  const blockCount = structure.getBlocks().length

  const renderer = new ThreeStructureRenderer(canvas, structure, pack.resources, {
    chunkSize: 16,
    drawDistance: 2000,
    useInvisibleBlockBuffer: false,
    preserveDrawingBuffer: true,
    antialias: true,
    asyncBuild: false,
    sunlight: LIGHTING.day,
  })

  const syncSize = (w, h) => {
    canvas.style.width = `${w}px`
    canvas.style.height = `${h}px`
    hudCanvas.width = w
    hudCanvas.height = h
    renderer.setViewport(0, 0, w, h, 1.0)
  }

  syncSize(window.innerWidth, window.innerHeight)
  await renderer.whenReady()

  let currentLighting = 'day'
  let currentVp = `${window.innerWidth}x${window.innerHeight}`

  const params = new URLSearchParams(window.location.search)
  if (params.get('studio') === '1') {
    setupInteractiveStudio(canvas, hudCanvas, renderer, size, metaResp)
  }

  window.__MC_RENDER__ = {
    ready: true,
    size: [...size],
    blocks: blockCount,
    meta: metaResp,
    untextured: () => [...new Set([...unmapped, ...missingBlocks])],
    renderShot: async ({ position, target, fov = 48, lighting = 'day', width, height, grid = false, bboxes = false, caption = '' }) => {
      const w = width || window.innerWidth
      const h = height || window.innerHeight
      const vp = `${w}x${h}`
      if (vp !== currentVp) {
        syncSize(w, h)
        currentVp = vp
      }
      const nextLighting = LIGHTING[lighting] ? lighting : 'day'
      if (nextLighting !== currentLighting) {
        renderer.setSunlight(LIGHTING[nextLighting])
        currentLighting = nextLighting
      }
      renderer.setCamera({
        position: vec3.fromValues(position[0], position[1], position[2]),
        target: vec3.fromValues(target[0], target[1], target[2]),
        up: vec3.fromValues(0, 1, 0),
        fov,
      })
      renderer.drawStructure()
      await new Promise(r => setTimeout(r, 15))

      drawCoordinateOverlay(hudCanvas, { position, target, fov }, size, metaResp, { grid, bboxes, caption })

      const outCanvas = document.createElement('canvas')
      outCanvas.width = w
      outCanvas.height = h
      const octx = outCanvas.getContext('2d')
      octx.drawImage(canvas, 0, 0, w, h)
      octx.drawImage(hudCanvas, 0, 0, w, h)

      return {
        dataUrl: outCanvas.toDataURL('image/png'),
        untextured: [...new Set([...unmapped, ...missingBlocks])],
      }
    },
  }
}

function setupInteractiveStudio(canvas, hudCanvas, renderer, size, meta) {
  const panel = document.getElementById('studio-panel')
  panel.style.display = 'block'
  canvas.style.pointerEvents = 'auto'

  const [sx, sy, sz] = size
  let yaw = 0.78
  let pitch = 0.45
  let dist = Math.max(24, Math.max(sx, sz) * 1.25)
  const target = [sx * 0.5, sy * 0.35, sz * 0.5]
  let showGrid = false
  let showBboxes = false
  let lighting = 'day'
  renderer.setSunlight(LIGHTING[lighting])

  const redraw = () => {
    const pos = [
      target[0] + dist * Math.cos(pitch) * Math.cos(yaw),
      target[1] + dist * Math.sin(pitch),
      target[2] + dist * Math.cos(pitch) * Math.sin(yaw),
    ]
    renderer.setCamera({
      position: vec3.fromValues(pos[0], pos[1], pos[2]),
      target: vec3.fromValues(target[0], target[1], target[2]),
      up: vec3.fromValues(0, 1, 0),
      fov: 48,
    })
    renderer.drawStructure()
    drawCoordinateOverlay(hudCanvas, { position: pos, target, fov: 48 }, size, meta, { grid: showGrid, bboxes: showBboxes })
  }

  let dragging = false
  let lx = 0, ly = 0
  window.addEventListener('mousedown', e => {
    if (panel.contains(e.target)) return
    dragging = true; lx = e.clientX; ly = e.clientY
  })
  window.addEventListener('mouseup', () => { dragging = false })
  window.addEventListener('mousemove', e => {
    if (!dragging) return
    yaw += (e.clientX - lx) * 0.007
    pitch = Math.max(-1.2, Math.min(1.45, pitch + (e.clientY - ly) * 0.007))
    lx = e.clientX; ly = e.clientY
    redraw()
  })
  window.addEventListener('wheel', e => {
    if (panel.contains(e.target)) return
    dist = Math.max(6, Math.min(800, dist * (1 + e.deltaY * 0.001)))
    redraw()
  })
  window.addEventListener('resize', () => {
    hudCanvas.width = window.innerWidth
    hudCanvas.height = window.innerHeight
    renderer.setViewport(0, 0, window.innerWidth, window.innerHeight, 1.0)
    redraw()
  })

  const mats = (meta?.materials || []).slice(0, 30)
  panel.innerHTML = `
    <h2>Litematica Studio 26.3</h2>
    <div style="color:#8b949e;margin-bottom:8px;">${meta?.name || 'Schematic'} (${sx}×${sy}×${sz} · ${meta?.total_blocks || 0} blocks)</div>
    <div class="studio-row">
      <label><input type="checkbox" id="chk-grid" /> 3D Coord Rulers</label>
      <label><input type="checkbox" id="chk-bbox" /> SubRegions (${meta?.region_count || 1})</label>
    </div>
    <div class="studio-row">
      <span>Lighting:</span>
      <select id="sel-light" style="background:#21262d;color:#e6edf3;border:1px solid #30363d;border-radius:4px;padding:3px;">
        <option value="day" selected>Daylight</option>
        <option value="golden">Golden Hour</option>
        <option value="night">Night Glow</option>
      </select>
    </div>
    <div class="studio-row" style="margin-top:10px;">
      <a class="studio-btn" href="/__mc_render__/export.litematic" download>Download .litematic</a>
      <a class="studio-btn secondary" href="/__mc_render__/export.schem" download>Download .schem</a>
      <a class="studio-btn secondary" href="https://ccvaults.com/" target="_blank" rel="noreferrer">CCVaults</a>
    </div>
    <div class="mat-list">
      <div style="font-weight:bold;color:#79c0ff;margin-bottom:4px;">Material List (Stacks / Shulkers)</div>
      ${mats.map(m => `<div class="mat-item"><span>${m.short}</span><span style="color:#8b949e">${m.formatted_stacks} (${m.shulker_boxes} SB)</span></div>`).join('')}
    </div>
  `
  document.getElementById('chk-grid').addEventListener('change', e => { showGrid = e.target.checked; redraw() })
  document.getElementById('chk-bbox').addEventListener('change', e => { showBboxes = e.target.checked; redraw() })
  document.getElementById('sel-light').addEventListener('change', e => {
    lighting = e.target.value
    renderer.setSunlight(LIGHTING[lighting])
    redraw()
  })
  redraw()
}

init().catch(err => {
  console.error(err)
  window.__MC_RENDER__ = { ready: false, error: String(err?.stack || err) }
})

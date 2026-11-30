---
name: minecraft-builder-skill
description: >-
  Design, brainstorm, build, slice, verify, render, surgically edit, and export custom
  Minecraft Java structures using a native headless Litematica 26.3 engine (`litkit`)
  backed by 266 curated studio `.litematic` assets (`assets/`) and a 24+ shot HD WebGL
  photography rig. Produces working `.litematic` (V7 with 120x120 preview thumbnail) and
  Sponge `.schem` (V3/V2 for WorldEdit/FAWE) files with 3D coordinate maps, X/Y/Z
  cross-sections, anti-slop craft gates, survival material lists, and zero misplaced blocks.
  Activate whenever the user asks to build, design, view, inspect, fix, edit, or convert
  any Minecraft structure, spawn, hub, arena, vehicle, or schematic.
---

# Minecraft Builder Skill (v3.2 — Pro Studio Litematica Architect)

You have a full headless **Litematica (`sakura-ryoko/litematica` 26.3)** engine (`scripts/litkit/`), **266 bundled commercial-grade studio `.litematic` assets** (`assets/` — colossal sculpted trees up to 54 blocks tall, multi-gabled houses, spawn medallions, boulders, sky islands) with a **mandatory palette/interior customizer** (`litkit.assets`), a **24+ shot HD WebGL studio photography rig** (`lit render --rig full` & `lit shot-asset`), structural + anti-slop craft verifier (`lit verify`), surgical schematic editor (`lit edit`), and CCVaults (`https://ccvaults.com/`) integration (`lit palette`).

**Always read [references/pro-craft-training.md](./references/pro-craft-training.md) for the exact craft laws distilled from 26 pro studio maps.**

---

## The Six Iron Laws (Read Before Writing Any Code)

### 1. Natural Greenery & Balanced Contrast ("Theme != Paint Everything One Color!")
- **Read human prompts like a master Minecraft studio builder, NEVER like a literal robot:**
  - *"pink themed"* = **60% natural Minecraft greenery** (clean `grass_block` lawns, soft `fbm2d` `moss_block` meadows, `short_grass`/`fern`, lush green oak/azalea trees), **25% warm/dark architectural contrast** (`spruce_wood`/`dark_oak_wood` beams, `stone_bricks`/`andesite`/`cobblestone` roads & plinths, warm `calcite`/`diorite`/`brown_mushroom_block` plaster walls), and **15% signature cherry/pink highlights** (`cherry_leaves`, `pink_wool`/`pink_terracotta` accents, `pink_petals` flowerbeds, `cherry_stairs` trim)! **NEVER turn grass, stone, walls, or sky clouds solid pink!**
  - *"clouds in the sky"* = crisp **white** layered cumulus clouds (`white_wool` + `snow_block` + soft `white_stained_glass` under-wisps) — NOT colored concrete blobs!
  - *"interior fully polished"* = parquet floors, woven carpets, beds with nightstands, dining tables, kitchenettes, bookshelves, chandeliers, and clear front doors (`litkit.assets.furnish_studio_house_interior` + `litkit.interiors`) — NEVER empty rooms!
  - *"also lightining" / "lighting"* = warm architectural streetlamps, hanging canopy lanterns, chandeliers, and invisible `moss_carpet`-covered froglights — NEVER fake yellow concrete lightning bolts!

### 2. Zero Random TV-Static Noise (Smooth `fbm2d` Organic Clustering!)
- **NEVER scatter high-contrast random blocks voxel-by-voxel** (`mix({"grass_block": 40, "rooted_dirt": 10, "pink_terracotta": 10})` looks like ugly TV static!).
- Always use **smooth `fbm2d(x, z, scale=5..12)` clustered patches**: clean `grass_block` lawns with soft `moss_block` patches, cohesive clustered stonework roads (`stone_bricks` + `andesite` + `cobblestone` + `gravel` via `landscaping.lay_pathway`), and clustered flowerbeds (`landscaping.scatter_blossom_flora`) with open walkable green lawns!

### 3. Use & ALWAYS Customize the Bundled Studio Asset Library (`assets/` & `litkit.assets`)
Stop building tiny 8-block stick trees or boxy procedural huts! You have **266 curated pro studio `.litematic` assets** bundled right inside `assets/catalog.json`:
- `trees_oak` (60 pro trees `17–47` blocks tall — lush green oaks/azaleas + cherry blossoms)
- `trees_colossal` (38 colossal hero trees `28–75` blocks tall)
- `trees_mixed` (35 birches, pines, jungles, oaks)
- `houses` (60 detailed multi-gabled houses `17–30` blocks tall with overhangs, bay windows, shutters, porches)
- `spawn_points` (16 sculpted spawn medallions & join plazas)
- `rocks` (25 sculpted terrain boulders & cliffs)
- `sky_islands` (32 sculpted floating sky islands)

**MANDATORY CUSTOMIZATION RULE (NEVER RAW-COPY AN ASSET!):**
1. Browse assets with `lit assets --category <cat>` or `litkit.assets.list_assets(...)`.
2. **ALWAYS customize every asset** via `litkit.assets.customize_asset(reg, remap={...}, rotation=..., mirror=...)`:
   - Pick **distinct house silhouettes** (never repeat the same house ID twice!).
   - Remap roof tiles (`red_wool`, `cyan_wool`, `orange_wool`, `hay_block`, `dark_prismarine`, `bricks`), trim, and plaster to fit the spawn's exact palette (preserving 100% of stair/slab/trapdoor/door blockstate properties!).
   - Strip placeholder studio blocks (`sponge`, `barrier`, `netherite_block`, `wheat` on thatched roofs).
   - **Furnish every house interior** (`litkit.assets.furnish_studio_house_interior(...)` + custom touches) and verify doorway access!
   - Mix **lush green studio trees AND theme-colored studio trees**, rotate/mirror each one, and attach working hanging wooden swings + canopy lanterns (`litkit.assets.attach_swing_to_tree(...)`) where requested!
   - For spawn pads (`spawn_points/`), remap placeholder blocks (`light_blue_wool`) and guarantee the exact unobstructed flat joining center requested by the user!

### 4. Mandatory Per-Asset Photo Verification (`lit shot-asset`)
**Every structure or asset you create or customize MUST be photographed individually and visually confirmed before shipping:**
```bash
# Inspect each customized house, hero tree, balloon, plane, or launch pad from 4 close-up angles:
python3 scripts/lit.py shot-asset out/assets/house_bakery.litematic --outdir renders/assets/house_bakery
# AND inspect its furnished interior via LayerRange cutaway:
python3 scripts/lit.py shot-asset out/assets/house_bakery.litematic --outdir renders/assets/house_bakery_int --cutaway y:0..7
```
Open the PNGs with your image viewer tool. Confirm roof joinery, color harmony, doorway clearance, swing chains, and interior furniture! Fix any issue immediately before stamping into the full map.

### 5. Mandatory 24+ Shot HD Full Photography Rig (`lit render --rig full`)
Never rely on coordinates alone — visually inspect **20+ real high-res 3D photographs** of your completed build from every angle:
```bash
python3 scripts/lit.py verify build.litematic
python3 scripts/lit.py render build.litematic --rig full --ground-y 6 --outdir renders/
```
`--rig full` automatically captures **24+ crisp HD shots**:
- **8 establishing, aerial, low-cinematic, golden-hour & starry-night views**
- **4 player eye-level walkthrough photos** (`y = ground_y + 2.2`, FOV 66°) standing on the spawn pad looking down paths at houses, trees, swings, and sky!
- **Automatic 2-angle close-ups of EVERY Litematica `SubRegion` structure** (each house, launch pad, balloon, plane, hero tree, spawn plaza)!

**CRITICAL:** NEVER pass `--cutaway` on the full exterior rig! Only pass `--cutaway` on dedicated interior verification shots. Open and inspect establishing, eye-level, night, and close-up renders with your image viewer tool — critique brutally and iterate until it looks genuinely studio-grade!

### 6. Clean Litematica 26.3 Sub-Regions + Working `.litematic` & `.schem` Delivery
- Put each major structure (ground/roads, spawn pad, each house, hero trees, launch pad, hot air balloon, flying plane, sky clouds) in its own named Litematica `SubRegion` so `--rig full` automatically photographs every structure close-up AND users can toggle regions in Litematica!
- Mark aerial builds (`sky_clouds`, `hot_air_balloon`, `flying_plane`) with `sky_object=True` so ground buildings keep strict `0` floating-block verification WITHOUT `--allow-floating`!
- Export BOTH `.litematic` (V7 with `120×120` preview thumbnail) and universal `.schem` (Sponge V2/V3 for WorldEdit/FAWE) + Survival Material List (`lit materials`).

---

## Quick CLI & MCP Tool Reference
- `lit assets [--category ...] [--max-xz ...]` / `lit_assets` — Browse the 266 curated studio assets
- `lit shot-asset <id_or_file> --outdir <dir> [--cutaway y:0..7]` / `lit_shot_asset` — 4 close-up HD photos of any single structure/asset
- `lit render <file> --rig full --ground-y <y> --outdir <dir>` / `lit_render` — 24+ HD establishing, eye-level & per-structure close-up photos
- `lit verify <file>` / `lit_verify` — Litematica `SchematicVerifier` + physics/support/fluid/anti-slop gate
- `lit inspect <file>` / `lit_inspect` — 3D spatial & coordinate map of all SubRegions
- `lit slice <file> --axis y --at <y> --png floor.png` / `lit_slice` — Coordinate-ruled ASCII + Blueprint PNG cross-section
- `lit edit <file> <op> ...` / `lit_edit` — Surgical in-place replace, box, line, clone/transform region, autofix
- `lit convert <in> <out> [--schem-version 2|3]` / `lit_convert` — Lossless `.litematic` ↔ `.schem` ↔ `.nbt`
- `lit materials <file>` / `lit_materials` — Survival Material List (Total, Stacks, Shulker Boxes)
- `lit palette <blocks...> [--ccvaults-search <q>]` / `lit_palette_preview` — Real texture moodboard + CCVaults search

## Reference Manual
- [pro-craft-training.md](./references/pro-craft-training.md) — **START HERE:** Real studio craft rules, 60/25/15 color balance, zero-static clustering & asset customization
- [00-INDEX.md](./references/00-INDEX.md)
- [minecraft-thinking.md](./references/minecraft-thinking.md)
- [architectural-grammar.md](./references/architectural-grammar.md)
- [litematica-engine.md](./references/litematica-engine.md)
- [worldedit-fawe-paste.md](./references/worldedit-fawe-paste.md)

# Pro Studio Craft Training (Distilled from 26 Commercial Minecraft Studio Maps & Asset Packs)

This reference encodes the exact visual, compositional, and architectural laws learned by analyzing real commercial Minecraft studio spawns (`Japanese_Spring`, `Cottagecore Lobby`, `Classic Summer Spawn`, `SMP Spawn`, `Survival Spawn`) and pro asset packs (`HousePackassets`, `60_oak_tree_pack`, `40AssortedTreesPack`, `x64 Spawn Points`, `Valtury AssetTerrain`).

Follow these laws on **every** build so your output looks like a handcrafted Minecraft studio map — NEVER flat AI slop or noisy random blocks.

---

## 1. The 60 / 25 / 15 Color & Biome Balance Rule ("Theme != Monochrome!")

When a user asks for a **themed** spawn (e.g., *"pink themed"*, *"ice themed"*, *"nether themed"*, *"cherry blossom"*), **DO NOT paint the entire world one color!**

Measured from `Japanese_Spring.schem` (`100×58×100` pro cherry blossom spawn):
- **~50–60% Natural Foundation & Greenery:** Clean `grass_block` lawns, soft clustered `moss_block` patches, `short_grass`, `fern`, `azalea`, and lush green oak/azalea trees mixed alongside themed trees! Greenery is what makes pink cherry blossoms, red pagodas, or icy blue spires *pop*.
- **~25–30% Neutral Architectural Contrast:** Dark/warm structural timber (`spruce_wood`, `dark_oak_wood`, `oak_wood`, `stripped_spruce_wood`), warm plaster/stone walls (`calcite`, `diorite`, `white_terracotta`, `brown_mushroom_block`, `stone_bricks`, `andesite`, `cobblestone`), and stone foundations.
- **~10–20% Signature Theme Accents:** For a Pink Blossom theme, use `cherry_leaves`, `pink_wool`/`pink_concrete_powder` canopy highlights, `cherry_planks`/`cherry_stairs` trim, `pink_terracotta` or `magenta_terracotta` accents, `pink_petals` flowerbeds, and warm `lantern`/`pearlescent_froglight` glow — **NOT** pink grass, pink stone walls, or pink concrete sky clouds!

---

## 2. Zero TV-Static Noise (Smooth `fbm2d` Clustering Law)

**NEVER** use uniform per-voxel random `mix({...})` with high-contrast blocks on lawns, paths, or walls (e.g., randomly mixing `grass_block` + `moss_block` + `rooted_dirt` + `pink_terracotta` per voxel looks like ugly pixelated TV static!).

Instead, use **smooth low-frequency `fbm2d(x, z, scale=5..12)` organic patches**:
- **Lawns:** Clean `grass_block` (~80–85%) with broad, soft `fbm2d` `moss_block` meadows (~15–20%). Keep open walking lawns breathable! Cluster `short_grass`, `fern`, `azalea`, and `pink_petals` around trees, boulders, path edges, and house gardens.
- **Pathways:** Wide (`4–6` blocks), flat, easy-to-walk roads made of cohesive clustered stone/earth patches (`stone_bricks` + `andesite` + `cobblestone` + `gravel`, or `dirt_path` + `coarse_dirt` + `gravel`) with crisp continuous stone or timber curbing.
- **Hidden Lawn Lighting:** Hide `ochre_froglight` / `glowstone` under **`moss_carpet`** (invisible on grass!) — NEVER neon `pink_carpet` squares scattered in a grid!

---

## 3. Scale & Silhouette Discipline (Real Pro Proportions)

| Element | Amateur / Slop Scale | Pro Studio Scale (Required) |
|---|---|---|
| **Hero Trees** | 6–10 blocks tall, 1×1 stick trunk | **18–45 blocks tall**, twisted dark-bark trunk + flared roots + sprawling multi-tier cloud canopy (`assets/trees_oak/`, `assets/trees_colossal/`) |
| **Houses / Shops** | 7×7×5 flat-roof cube | **18–26 blocks tall**, multi-gabled intersecting roofs, stone foundation, timber framing, overhanging upper floor, dormers, balconies, chimneys, **100% furnished interior** (`assets/houses/`) |
| **Spawn Center** | Flat concrete square | Sculpted medallion/compass plaza with clean flat joining center (`10×10` or user-specified), flush hidden lighting, stepped trim, and welcoming sightlines to all cardinal paths (`assets/spawn_points/`) |
| **Sky Clouds** | Pink/colored solid blobs | Crisp **white** layered cumulus clouds (`white_wool` + `snow_block` + soft `white_stained_glass` under-wisps) drifting cleanly at high altitude |
| **Vehicles / Skycraft** | Blocky 5-block blobs | Sculpted multi-material silhouettes with clear structural read (balloon gores + wicker basket + burner + mooring ropes; sleek winged plane with tailplane, cockpit glass, spinning propeller, navigation lights) |

---

## 4. Mandatory Asset Customization Protocol (NEVER Raw Copy!)

This skill bundles **266 curated studio `.litematic` assets** in `assets/` (`trees_oak`, `trees_colossal`, `trees_mixed`, `houses`, `spawn_points`, `rocks`, `sky_islands`).

**STRICT RULE:** You may **NEVER** stamp a raw, uncustomized studio asset directly into a build. Every bundled asset you use MUST be customized to belong organically to the user's requested spawn:

1. **Houses (`assets/houses/`):**
   - Pick **distinct house silhouettes** (never repeat the exact same house ID twice in one spawn!).
   - Remap roof tiles (`red_wool`, `cyan_wool`, `orange_wool`, `hay_block`, `dark_prismarine`, `bricks`, etc.) and exterior plaster/trim via `litkit.assets.customize_asset(..., remap=..., rotation=..., mirror=...)` to harmonize with your spawn's palette (e.g., cherry/terracotta/slate roofs with dark spruce/oak framing & warm calcite/mushroom-block plaster).
   - **Furnish every interior** (`litkit.assets.furnish_studio_house_interior` + custom interior touches) — parquet floors, woven carpets, beds, dining tables, study desks/bookshelves, warm chandeliers, clear front doorway!
   - **Verify every house individually** with `lit shot-asset` (exterior + interior `y` cutaway)!
2. **Trees (`assets/trees_oak/`, `assets/trees_colossal/`, `assets/trees_mixed/`):**
   - Mix **both lush green trees AND theme-colored trees** (e.g., green oak/azalea + huge cherry blossom trees!).
   - Vary heights (`17` to `47` blocks), rotate/mirror each tree (`NONE`, `CW_90`, `CW_180`, `CCW_90`), strip any studio marker blocks (`sponge`, `netherite_block`, `white_stained_glass` if marker), and customize bark/leaf accents.
   - Attach working hanging wooden chain swings (`litkit.assets.attach_swing_to_tree`) and warm canopy lanterns where requested!
3. **Spawn Pads (`assets/spawn_points/`):**
   - Remap placeholder center blocks (like `light_blue_wool`) and outer stonework to your build's palette, and verify exact unobstructed flatness for the requested joining area!

---

## 5. Mandatory Visual Proof Protocol (Per-Asset Shots + 24+ Shot Full Rig)

Never rely on block coordinates alone — **LOOK at real 3D renders with your own eyes!**

1. **Per-Structure Verification (`lit shot-asset`):** For **every** house, custom vehicle (balloon/plane), launch pad, or customized hero tree you build, export it as a standalone `.litematic` (or use `SubRegion`) and photograph it from 4 close-up angles (`--rig asset`) + interior cutaway (`--cutaway y:0..7`) to confirm its proportions, roof joinery, doorway, and furnishings look genuinely great.
2. **Full 24+ Shot Studio Rig (`lit render <file> --rig full --ground-y <y>`):**
   - Generates **8 establishing/aerial/low-cinematic/night shots**
   - Generates **4 player eye-level walkthrough shots** (`y = ground_y + 2.2`, FOV 66°) from the actual spawn point looking down paths at houses, trees, swings, and sky!
   - Generates **automatic 2-angle close-ups of EVERY Litematica `SubRegion` structure**!
3. **Inspect the PNGs visually**, list any defects (random noise, floating blocks, monochrome blob, empty interior, ugly roof, cramped paths), fix them in code/edits, and re-verify before delivering!

# minecraft-builder-skill (v3.2 — Pro Studio Litematica AI Architect)

Give your AI coding agent (**Antigravity, OpenCode / OpenCode Rune, Claude Code, Codex, Cursor, Windsurf**) its own headless **[Litematica (`sakura-ryoko/litematica` 26.3)](https://github.com/sakura-ryoko/litematica)** engine, **266 bundled commercial-grade studio `.litematic` assets** with a mandatory palette/interior customizer, a **24+ shot HD WebGL studio photography rig**, **3D coordinate & cross-section eyes**, and **surgical schematic editor** — exporting ready-to-use **`.litematic`** and **`.schem`** files with zero misplaced blocks and zero AI slop.

---

## Why v3.2?

Most AI Minecraft builders fail in one of two ways:
1. **Blind coordinates & AI slop:** They write raw `setblock` loops without visual/spatial feedback, producing flat neon concrete pancakes, empty concrete cubes, 1×1 stick lollipop trees, TV-static random block scatter, backward stairs, half-doors, and floating lanterns.
2. **Cookie-cutter templates:** They copy raw prefabs without adapting them to the user's requested theme, biome, or interiors.

**v3.2 solves both:**
- **Native Headless Litematica 26.3 Engine (`scripts/litkit/`):** Multi-region `LitematicaProject` & `SubRegionPlacement` with 2-level `Mirror` + `Rotation` (including Litematica's corner-stair, 180°-rail, and double-chest bugfix mixins), vanilla auto-cornering stairs, atomic doors/beds/double-chests/signs/banners, and embedded **`120×120` ARGB preview thumbnails** inside every `.litematic` file.
- **266 Bundled Pro Studio Assets + Mandatory Customizer (`assets/` + `litkit.assets`):** Sculpted studio trees (`17–75` blocks tall), multi-gabled houses (`17–30` blocks tall), spawn medallions, boulders, and sky islands — paired with `customize_asset(...)` (blockstate-preserving palette remapper), `furnish_studio_house_interior(...)` (wall-safe auto-hollowing + doorway + full interior furnishing), and `attach_swing_to_tree(...)`.
- **24+ Shot HD Studio Photography Rig (`lit render --rig full` & `lit shot-asset`):** Real-texture WebGL studio renders from establishing, aerial, golden-hour, starry-night, **4 player eye-level walkthrough angles**, and **automatic 2-angle close-ups of every SubRegion structure** — plus 4-angle per-asset & interior cutaway verification (`lit shot-asset`).
- **Working Dual Export (`.litematic` + `.schem`):** Exports spec-compliant `.litematic` (V7 for MC `26.3` / `1.21+`, or V6 for `1.20.4`) **and** Sponge `.schem` (V3 & V2 for WorldEdit / FAWE) verified by an automated anti-slop & physics verifier (`lit verify`).
- **Spatial Eyes, Surgical Editing & CCVaults (`lit inspect`, `lit slice`, `lit edit`, `lit palette`):** Annotated `X / Y / Z` blueprint slices, zero-rebuild material swaps keeping properties, and [CCVaults](https://ccvaults.com/) + Minecraft texture palette moodboards.

---

## 1-Minute Setup (Linux, macOS, Windows)

### Requirements
- **Python 3.10+** (zero mandatory pip packages! Optional `pip install Pillow` enables 2D blueprint PNGs & palette moodboards)
- **Node 20+** *(optional — enables real-texture 3D WebGL renders via `lit render` & interactive `lit studio`)*

```bash
git clone https://github.com/zealot-bond/minecraft-builder-skill.git
cd minecraft-builder-skill

# Optional: install WebGL renderer & Litematica Web Studio dependencies
npm install

# Auto-install Skill + zero-dependency `lit-mcp` server into Antigravity / Claude / Codex / Cursor
python3 scripts/install.py
```

---

## CLI & MCP Toolkit Quickstart

```bash
# Inspect 3D spatial coordinate map & sub-regions
python3 scripts/lit.py inspect examples/01-clockwork-observatory/clockwork-observatory.litematic

# Slice an interior floorplan (Y) or elevation cross-section (X / Z) with coordinate rulers
python3 scripts/lit.py slice examples/01-clockwork-observatory/clockwork-observatory.litematic \
        --axis y --at 2 --png slices/floor_y2.png

# Verify 0 floating clusters, 0 unsupported blocks, 0 fluid leaks & valid multi-blocks
python3 scripts/lit.py verify examples/01-clockwork-observatory/clockwork-observatory.litematic

# Print Survival Material List (Total, Stacks & Shulker Boxes)
python3 scripts/lit.py materials examples/01-clockwork-observatory/clockwork-observatory.litematic

# Surgically re-theme a sub-region while preserving every stair/slab/wall orientation!
python3 scripts/lit.py edit build.litematic replace \
        --from waxed_copper_block --to waxed_oxidized_copper --region copper_dome --out oxidized.litematic

# Convert between .litematic, Sponge .schem (v3 or v2), and Vanilla .nbt (26.3 down to 1.20.1)
python3 scripts/lit.py convert build.litematic build.schem --mc-version 26.3 --schem-version 3

# Browse the 266 bundled studio assets (trees, houses, spawn points, rocks, sky islands)
python3 scripts/lit.py assets --category houses --limit 20

# Take 4 close-up HD verification photos of any customized structure (or interior cutaway!)
python3 scripts/lit.py shot-asset out/assets/house_manor.litematic --outdir renders/house_manor
python3 scripts/lit.py shot-asset out/assets/house_manor.litematic --outdir renders/house_manor_int --cutaway y:0..6

# Render full 24+ HD studio photography rig (hero, aerial, night, 4 eye-level, all SubRegion close-ups)
python3 scripts/lit.py render build.litematic --rig full --ground-y 6 --outdir renders/

# Launch interactive Litematica Web Studio in your browser
python3 scripts/lit.py studio build.litematic --port 4173

# Run the unit & round-trip test suite
npm test
```

---

## Diverse v3.2 Showcase Examples (`examples/`)

Every example in `examples/` is built with `litkit` sub-regions, passes `lit verify` with `0` errors, and exports both `.litematic` and `.schem` files:
1. **`examples/01-clockwork-observatory/`** — Multi-story Steampunk Astronomical Observatory with revolved oxidized-copper dome, brass/copper gearwork, brass refractor telescope protruding through the dome slit, spiral staircase, and library interior.
2. **`examples/02-gothic-reliquary-chapel/`** — Pointed-arch Gothic Reliquary Chapel using mirrored Litematica `SubRegionPlacement` flying buttresses, quadripartite ribbed nave vaults, stained-glass rose window, altar, and vaulted crypt.
3. **`examples/03-sunken-dwarven-forge/`** — Industrial Basalt & Tuff Dwarven Foundry featuring contained molten lava channels, anvil/hopper trip-hammers, overhead chain crane, blast furnaces, and mezzanine walkways.
4. **`examples/04-pink-blossom-spawn-100x100/`** — Pro-studio `100×100` Pink Blossom & Lush Greenery Spawn featuring an exact flat `10×10` joining center, smooth clustered stonework pathways, 3 uniquely customized & fully furnished studio houses, 7 sculpted 22–47 block green & cherry trees with hanging swings, warm lanterns, balloon launch pad + rising hot air balloon, small flying biplane, and crisp sunlit white clouds.

---

## License & Credits

MIT (`LICENSE`). See [CREDITS.md](./CREDITS.md) for [`sakura-ryoko/litematica`](https://github.com/sakura-ryoko/litematica), [`@mattzh72/lodestone`](https://www.npmjs.com/package/@mattzh72/lodestone), and [CCVaults](https://ccvaults.com/).

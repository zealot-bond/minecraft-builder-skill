# Headless Litematica 26.3 Engine (`litkit` + `lit` CLI + `lit-mcp`)

`litkit` is ported directly from [`sakura-ryoko/litematica`](https://github.com/sakura-ryoko/litematica) (`26.3`, `MinecraftDataVersion = 5023`).

---

## 1. Supported Formats & Exact Spec Invariants

| Format | Extension | Specification Details |
|---|---|---|
| **Litematica V7 / V6** | `.litematic` | `Version = 7`, `SubVersion = 1` (`DataVersion = 5023` default; auto-switches to `Version = 6` for `<= 3700`). Preserves all named `Regions`, `BlockStatePalette[0] == minecraft:air`, spanning-64-bit `LitematicaBitArray` (`min 2 bits`), `TileEntities`, `Entities`, `PendingBlockTicks`, `PendingFluidTicks`, and embedded **`120×120` ARGB `PreviewImageData`** thumbnail! |
| **Sponge Schematic V3 & V2** | `.schem` | Flattens all enabled `SubRegionPlacement`s with `TAG_Short` `Width/Height/Length`, `Offset: [0,0,0]`, VarInt `Data`, `Blocks.BlockEntities` (`Id` + inner `Data.id`), and MC 26.3 bed TileEntity exclusion (`minecraft:bed` is no longer a BE in 26.3+). Zero warnings in both WorldEdit/FAWE and Litematica! |
| **Vanilla Structure** | `.nbt` | Standard Vanilla Structure Block format (`size`, `palette`, `blocks`, `entities`). |

### Supported `--mc-version` Targets
`26.3` (`5023`, default), `26.2` (`4903`), `26.1` (`4786`), `1.21.11` (`4671`), `1.21.8` (`4440`), `1.21.5` (`4325`), `1.21.4` (`4189`), `1.21.1` (`3955`), `1.20.4` (`3700`), `1.20.1` (`3465`).

---

## 2. SubRegions, Mirroring & Rotation (`SubRegionPlacement`)

Build modular wings, towers, buttresses, or bays once as a `SubRegion`, then place transformed instances:
```python
buttress_tpl = proj.create_region("buttress_bay", 5, 16, 4, position=(0, 0, 0), place=False)
# ... populate buttress_tpl ...

# Instantiate along both North and South nave walls with exact Litematica mirroring!
for i, bx in enumerate((6, 14, 22)):
    proj.place_instance(f"buttress_north_{i}", "buttress_bay", position=(bx, 0, 2), rotation="NONE", mirror="NONE")
    proj.place_instance(f"buttress_south_{i}", "buttress_bay", position=(bx, 0, 22), rotation="NONE", mirror="LEFT_RIGHT")
```
`litkit.transforms` includes all **3 Litematica vanilla bugfix mixins**:
1. `MixinStairsBlock`: accurate `inner_left`/`inner_right` & `outer_left`/`outer_right` corner stair mirroring on both X and Z axes.
2. `MixinRailBlocks`: prevents 180° rotation from flipping straight `north_south`/`east_west` rails by 90°.
3. `MixinChestBlock`: flips `left <-> right` double chest halves and door hinges cleanly on mirror.

---

## 3. CLI (`scripts/lit.py`) & MCP (`scripts/lit_mcp.py`) Quick Reference

```bash
# 1. 3D coordinate & sub-region map
python3 scripts/lit.py inspect build.litematic

# 2. Cross-section floorplans (Y) & elevations (X / Z) with directional stair/door arrows
python3 scripts/lit.py slice build.litematic --axis y --at 3 --png slices/y3.png
python3 scripts/lit.py slice build.litematic --axis z --at 12 --png slices/z12.png
python3 scripts/lit.py slice build.litematic --axis y --at 2 --overlay light --png slices/light_y2.png

# 3. Structural, multi-block, fluid & support verification
python3 scripts/lit.py verify build.litematic

# 4. Surgical in-place edits (no full rebuild required!)
python3 scripts/lit.py edit build.litematic replace --from stone_brick_stairs --to deepslate_tile_stairs --region roof
python3 scripts/lit.py edit build.litematic box --coords 4,1,4,8,4,8 --block air --region main_hall
python3 scripts/lit.py edit build.litematic autofix

# 5. Survival Material List (Total, Stacks, Shulker Boxes)
python3 scripts/lit.py materials build.litematic

# 6. Real-texture 3D renders with X/Y/Z coordinate rulers, sub-region wireframes & 3D cutaways
python3 scripts/lit.py render build.litematic --outdir renders/ --grid --bboxes
python3 scripts/lit.py render build.litematic --outdir renders/ --shots hero,top --cutaway y:0..10 --grid

# 7. Interactive Browser Litematica Studio
python3 scripts/lit.py studio build.litematic --port 4173
```

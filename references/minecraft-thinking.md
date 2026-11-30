# Thinking in Minecraft (Never IRL)

AI models fail at Minecraft architecture when they translate real-world buildings literally (`15cm` flat walls, `2.4m` ceilings, naming blocks by English nouns instead of pixel textures). Follow these rules so every build looks authored by an experienced Minecraft builder.

---

## 1. Minecraft Voxel Scale vs. Player Body
- **Player hitbox:** `0.6` wide × `1.8` tall, eye height `1.62` blocks.
- **Interior ceiling heights:** Never build `2`- or `3`-block ceilings. Small cozy rooms need **`4–5` blocks**; halls, workshops, and chapels need **`7–14+` blocks** so first-person FOV feels grand instead of cramped.
- **Staircase headroom:** Every step of a straight, L-turn, or spiral stair must have **`>= 3` passable blocks directly above it** (`arch.straight_staircase` and `arch.spiral_staircase` carve this automatically).
- **Odd vs. even spans:**
  - Use **odd widths** (`7, 9, 11, 15, 21`) when you want a crisp 1-block center ridge, keystone arch, spire finial, or single central door.
  - Use **even widths** (`8, 12, 16, 20`) when you want double doors, wide twin portals, or paired rib vaults.

## 2. Multi-Plane Wall Depth (`+1 / 0 / -1`)
Never leave an exterior or hall wall longer than `5` blocks on a single flat plane:
- **`+1` Proud Frame:** Corner pilasters, timber posts, stepped stone buttresses, window sills (upside-down stairs), lintels, and overhanging roof eaves (`overhang=1..2` with upside-down soffit stairs underneath!).
- **`0` Primary Wall Plane:** Dithered vertical gradient or weighted `arch.mix(...)` — never 100% one block.
- **`-1` Recessed Plane:** Stained glass panes (`0.5` inset), `*_wall` mullions (`0.25` inset between full blocks!), or sunken blind arches.

## 3. Block Choice by 16×16 Texture Value & Geometry (Not Item Name)
Think about **color temperature, pixel noise, and sub-block silhouette**:
- **Dark-to-Light Stone Gradients (ground moisture → sunlit upper wall):**
  `deepslate_tiles → deepslate_bricks → tuff_bricks → andesite → stone_bricks`
- **Warm Sunbaked / Industrial Masonry:**
  `mud_bricks → packed_mud → granite → bricks → terracotta`
- **Aged Patina & Metalwork:**
  `waxed_copper_block → waxed_exposed_copper → waxed_weathered_copper → waxed_oxidized_copper`
- **Creative Block Repurposing:**
  - `anvil` + `hopper` + `cauldron` + `grindstone` + `iron_chain`: heavy wrought-iron railings, machinery, counterweights, and chandeliers
  - `lectern`: angled wooden brackets / corbels under balconies and eaves
  - `campfire[lit=false]`: timber bridge decking, pergola rafters, and awning slats
  - `*_trapdoor`: window shutters (`open=true`), thin wainscot paneling, shelf brackets, and planter boxes
  - `note_block` / `loom` / `barrel` / `chiseled_bookshelf`: rich interior carpentry textures
  - Layered `*_stained_glass` (`black` / `gray` / `orange` / `cyan`): endless chasm or furnace glow depth effect

## 4. Visual Palette Verification (`lit palette`)
Before writing a build script, render your chosen blocks side-by-side:
```bash
python3 scripts/lit.py palette deepslate_tiles tuff_bricks stone_bricks spruce_planks waxed_copper_block waxed_oxidized_copper --out palette.png
```
Open `palette.png` with your image viewer tool to verify value contrast and color harmony before placing blocks. Need specific Minecraft item/block icons or renders? Query CCVaults (`https://ccvaults.com/`):
```bash
python3 scripts/lit.py palette --ccvaults-search copper
```

# <Build Name> — Minecraft Architect Blueprint

> Complete this blueprint **specifically for the user's request** before placing blocks.
> **Zero canned tropes:** Every room, silhouette element, and prop below must exist because
> the user asked for it or because it makes *this specific Minecraft build* unforgettable.

## 1. User Request Deconstruction
- **Core Subject & Purpose:** (e.g., Underground Dwarven Forge / Gothic Reliquary / Modern Cliff Villa / 1v1 Arena)
- **Target Minecraft Version:** `26.3` (`DataVersion = 5023`)
- **Enclosing Footprint & Height:** `<SX> × <SY> × <SZ>` blocks (Player = `1.8` blocks tall; interior ceilings `>= 4–6` blocks)
- **Explicit User Requirements:** (list every constraint or feature the user named)
- **Primary Vantage Points:** Exterior hero angle + key interior eye-level (`+1.62`) sightlines

## 2. Three Brainstormed Minecraft Concepts
1. **Concept A — <Name>:** Massing, silhouette hook, and how it reads in 1m³ blocks.
2. **Concept B — <Name>:** Alternative verticality, layout, or structural framing.
3. **Concept C — <Name>:** Boldest composition / interior-exterior interplay.
- **Selected Direction & Why:** ...

## 3. Minecraft Texture Palette & Sub-Block Detailing (`lit palette` Verified)
| Architectural Role | Primary & Gradient Blocks | Stairs / Slabs / Walls / Trapdoors / Joinery |
|---|---|---|
| Foundation / Plinth | | |
| Primary Wall Gradient (`0`) | | |
| Proud Structural Frame (`+1`) | | |
| Recessed Bays / Windows (`-1`) | | |
| Roof / Vault / Crown | | |
| Interior Floors & Trim | | |
| Lighting & Accent Hardware | | |

## 4. Litematica `SubRegion` Decomposition & Coordinate Map
| SubRegion Name | Origin `(x, y, z)` | Size `(sx, sy, sz)` | Role & Mirrored/Rotated Instances |
|---|---|---|---|
| `foundation` | `(0, 0, 0)` | | |
| `...` | | | |

## 5. Interior Circulation & Playability Plan
- **Entry & Threshold:** Door/portal coordinates & sightline upon entering
- **Vertical Circulation:** Staircases / lifts (`>= 3` blocks headroom verified via `lit slice`)
- **Lighting Plan:** Emissive sources keeping walkable interiors well-lit and atmospheric

## 6. Prompt-Specific Acceptance Checklist
- [ ] Matches 100% of user prompt with zero unrequested filler tropes
- [ ] `lit verify` reports `0` structural, multi-block, support, or fluid errors
- [ ] `lit slice` floorplans & elevations confirm clean room layout and stair headroom
- [ ] `lit render --grid` exterior, cutaway, and night renders inspected visually
- [ ] Working `<name>.litematic` + `<name>.schem` + Survival Material List exported

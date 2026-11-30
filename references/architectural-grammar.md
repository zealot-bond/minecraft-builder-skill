# Constructive Architectural & Organic Primitives (`litkit.arch` & `litkit.organics`)

Use these general-purpose geometry solvers inside your `SubRegion`s so stairs, roofs, vaults, arches, domes, and staircases connect cleanly without misplaced blocks.

---

## `litkit.arch`

- **`mix(weights, seed=101)`**: Coordinate-hashed weighted block selector, e.g. `arch.mix({"stone_bricks": 55, "andesite": 20, "cracked_stone_bricks": 15, "tuff_bricks": 10})`.
- **`gradient(stops, y_min, y_max, dither=0.35)`**: Smooth dithered vertical gradient across `stops`.
- **`wall_box(reg, x1, y1, z1, x2, y2, z2, wall_block, corner_pillar=..., top_beam=..., base_trim=..., proud_pillars=False)`**: Structural shell with optional proud (`+1`) corner pilasters.
- **`framed_window(reg, x, y, z, facing, width=1, height=3, glass=..., sill_stair=..., header_stair=..., shutter_trapdoor=...)`**: Glazed bay with proud sill, header, and optional open trapdoor shutters.
- **`column(reg, x, y1, y2, z, shaft=..., base_stair=..., capital_stair=...)`**
- **`buttress(reg, x, y_base, y_top, z, outward_dir, block=..., stair_block=..., depth=2)`**
- **`flying_buttress(reg, pier_xz, wall_xz, y_base, y_spring, y_wall_attach, ...)`**
- **`arch(reg, x1, z1, x2, z2, y_base, y_crown, block=..., stair_block=..., slab_block=..., style="pointed"|"semicircular"|"segmental")`**
- **`rib_vault(reg, x1, z1, x2, z2, y_spring, y_apex, rib_block=..., web_block=..., boss_block=..., lantern_hang=...)`**
- **`gable_roof(reg, x1, z1, x2, z2, y_eave, ridge_axis="z"|"x", stair_block=..., slab_block=..., ridge_block=..., trim_stair=..., trim_slab=..., gable_wall=..., overhang=1, pitch="low"|"standard"|"steep")`**: Automatically places upside-down soffit stairs under roof slopes so eaves never look jagged!
- **`hip_roof(reg, x1, z1, x2, z2, y_eave, stair_block=..., slab_block=..., cap_block=..., overhang=1)`**: 4-slope roof; `auto_connect()` corners all 4 diagonal ridges automatically.
- **`dome_roof(reg, cx, y_base, cz, radius, height=None, shell_block=..., rib_block=..., oculus_radius=0.0)`**
- **`cone_spire(reg, cx, y_base, cz, base_radius, height, block=..., finial_wall=..., finial_rod=...)`**
- **`floor_plate(reg, x1, y, z1, x2, z2, fill_block=..., border_block=...)`** & **`ceiling_beams(...)`**
- **`straight_staircase(reg, x_start, y_start, z_start, direction, rise, width=2, stair_block=..., soffit_stair=..., headroom=3)`**
- **`spiral_staircase(reg, cx, y_base, y_top, cz, radius=2, newel_block=..., slab_block=..., headroom=3)`**

## Atomic Multi-Block & BlockEntity Helpers on `SubRegion`

- `reg.set_door(x, y, z, "spruce_door", facing="north", hinge="left")`
- `reg.set_bed(x, y, z, color="red", facing="north")`
- `reg.set_double_chest(x, y, z, facing="north")`
- `reg.set_double_plant(x, y, z, "rose_bush")`
- `reg.set_sign(x, y, z, ["Line 1", "Line 2"], wood="spruce", wall_facing="south", glowing=True)`
- `reg.set_banner(x, y, z, color="cyan", wall_facing="north", patterns=[("rhombus", "gold")])`
- `reg.set_container(x, y, z, "barrel", facing="up", items=[(0, "coal", 64)])`
- `reg.add_item_frame(x, y, z, facing="south", item_id="clock", invisible=True)`
- `reg.auto_connect()` (called automatically on flatten/export!)

## `litkit.organics`

- **`spline_tube(reg, control_pts, r_start, r_end, block)`**: 6-connected tapered 3D Bézier tube (pipes, cables, roots, limbs, dragon ribs, arches).
- **`revolve_profile(reg, cx, y_base, cz, profile_yr, block, hollow=True)`**: Lathe any 2D `(dy, radius)` silhouette around Y (bells, telescopes, towers, furnaces, goblets).
- **`gear_wheel(reg, cx, cy, cz, plane="xy"|"zy"|"xz", radius=5, ...)`**: Mechanical clockwork gears.

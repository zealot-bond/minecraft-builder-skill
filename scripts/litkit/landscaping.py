"""High-Craft Minecraft Landscaping, Curved Pathways, Organic Swing Trees & Street Props (`litkit.landscaping`).

Gives AI builders tested, voxel-idiomatic generators for lush foundations, smooth pathways,
organic flared-root trees with cloud-layered canopies & hanging wooden swings, and warm
street lighting — never 1-block concrete pancakes or 1x1 lollipop stick trees.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .arch import BlockSelector, _eval_block, hash01, mix
from .organics import bezier_point, fbm2d, spline_tube
from .schematic import SubRegion


def sculpt_foundation_pad(
    reg: SubRegion,
    surface_y: int = 5,
    turf_mix: Optional[BlockSelector] = None,
    sub_block: str = "dirt",
    deep_block: Optional[BlockSelector] = None,
    rim_top_block: str = "stone_bricks",
    rim_wall_block: Optional[BlockSelector] = None,
    rim_slab: str = "spruce_slab",
    corner_terraces: bool = False,
) -> Set[Tuple[int, int]]:
    """Build a solid, clean natural foundation crust (`y = 0..surface_y`) across `reg`
    with an architectural bevelled perimeter plinth.
    Uses smooth `fbm2d` organic patches (lush `grass_block` + soft `moss_block` meadows)
    instead of noisy per-voxel checkerboard static!
    """
    sx, sz = reg.sx, reg.sz
    if turf_mix is None:
        def _natural_turf(x: int, y: int, z: int) -> str:
            n = (fbm2d(x, z, scale=11.0, octaves=2, seed=41) + 1.0) * 0.5
            return "moss_block" if n > 0.62 else "grass_block"
        turf_mix = _natural_turf
    if deep_block is None:
        def _clean_deep(x: int, y: int, z: int) -> str:
            n = (fbm2d(x + y * 2, z - y, scale=8.0, octaves=2, seed=42) + 1.0) * 0.5
            if n > 0.62:
                return "andesite"
            if n < 0.36:
                return "tuff"
            return "stone"
        deep_block = _clean_deep
    if rim_wall_block is None:
        def _clean_rim(x: int, y: int, z: int) -> str:
            n = (fbm2d(x, z, scale=9.0, octaves=2, seed=43) + 1.0) * 0.5
            if y == surface_y:
                return rim_top_block
            return "mossy_stone_bricks" if n > 0.64 else "stone_bricks"
        rim_wall_block = _clean_rim

    terrace_cols: Set[Tuple[int, int]] = set()

    for z in range(sz):
        for x in range(sx):
            d_edge = min(x, sx - 1 - x, z, sz - 1 - z)
            if d_edge == 0:
                # Outer bevelled plinth skirt (`y = 1..surface_y`)
                for y in range(1, surface_y):
                    reg.set(x, y, z, _eval_block(deep_block, x, y, z))
                reg.set(x, surface_y, z, rim_slab, type="bottom")
                continue
            if d_edge == 1:
                for y in range(0, surface_y + 1):
                    reg.set(x, y, z, _eval_block(rim_wall_block, x, y, z))
                reg.set(x, surface_y + 1, z, rim_slab, type="bottom")
                continue

            top_y = surface_y
            # Subtle 1-block raised garden flowerbed corners (`d_corner < 15`) if enabled
            if corner_terraces:
                dc = min(
                    math.hypot(x - 2, z - 2),
                    math.hypot(x - (sx - 3), z - 2),
                    math.hypot(x - 2, z - (sz - 3)),
                    math.hypot(x - (sx - 3), z - (sz - 3)),
                )
                n = fbm2d(x, z, scale=12.0, octaves=2, seed=91)
                if dc <= 11.5 + n * 1.8:
                    top_y = surface_y + 1
                    terrace_cols.add((x, z))

            for y in range(0, top_y + 1):
                if y == top_y:
                    reg.set(x, y, z, _eval_block(turf_mix, x, y, z))
                elif y >= top_y - 1:
                    reg.set(x, y, z, sub_block)
                else:
                    reg.set(x, y, z, _eval_block(deep_block, x, y, z))

    return terrace_cols


def lay_pathway(
    reg: SubRegion,
    control_pts_xz: Sequence[Tuple[float, float]],
    y: int,
    width: float = 4.6,
    pave_mix: Optional[BlockSelector] = None,
    edge_block: Optional[str] = "cobblestone",
) -> Set[Tuple[int, int]]:
    """Carve a flat, wide, smooth Bézier or straight pathway at `y` using organic `fbm2d`
    clustered stone/gravel patches (zero random polka-dot static!), returning paved `(x, z)` columns.
    """
    if pave_mix is None:
        def _natural_stone_path(x: int, y0: int, z: int) -> str:
            n = (fbm2d(x, z, scale=4.5, octaves=2, seed=77) + 1.0) * 0.5
            if n < 0.38:
                return "stone_bricks"
            if n < 0.60:
                return "andesite"
            if n < 0.78:
                return "cobblestone"
            return "gravel"
        pave_mix = _natural_stone_path
    pts3 = [(float(px), float(y), float(pz)) for px, pz in control_pts_xz]
    approx_len = sum(math.dist(pts3[i], pts3[i + 1]) for i in range(len(pts3) - 1))
    steps = max(24, int(math.ceil(approx_len * 3.5)))
    half_w = width * 0.5
    outer_r = int(math.ceil(half_w + 1.0))

    paved: Set[Tuple[int, int]] = set()
    border_ring: Set[Tuple[int, int]] = set()

    for s in range(steps + 1):
        px, _, pz = bezier_point(pts3, s / float(steps))
        ix0, iz0 = int(round(px)), int(round(pz))
        for dz in range(-outer_r, outer_r + 1):
            for dx in range(-outer_r, outer_r + 1):
                wx, wz = ix0 + dx, iz0 + dz
                if not (2 <= wx < reg.sx - 2 and 2 <= wz < reg.sz - 2):
                    continue
                d = math.hypot(wx - px, wz - pz)
                if d <= half_w:
                    paved.add((wx, wz))
                elif d <= half_w + 0.85:
                    border_ring.add((wx, wz))

    if edge_block:
        for wx, wz in border_ring - paved:
            reg.fill(wx, y + 1, wz, wx, y + 3, wz, "air")
            if edge_block.endswith("_wood") or edge_block.endswith("_log"):
                reg.set(wx, y, wz, edge_block, axis="y")
            else:
                reg.set(wx, y, wz, edge_block)

    for wx, wz in paved:
        reg.fill(wx, y + 1, wz, wx, y + 3, wz, "air")
        reg.set(wx, y, wz, _eval_block(pave_mix, wx, y, wz))

    return paved | (border_ring if edge_block else set())


def central_spawn_pad(
    reg: SubRegion,
    cx: int,
    cz: int,
    y: int,
    flat_size: int = 10,
) -> Set[Tuple[int, int]]:
    """Build an exact `flat_size x flat_size` (`10x10` default: `cx-5..cx+4, cz-5..cz+4`)
    100% flat, unobstructed joining plaza with an inlaid Sakura Compass Medallion and
    4 blossom lantern pillars *outside* the joining square!
    """
    x0 = cx - (flat_size // 2)
    z0 = cz - (flat_size // 2)
    x1 = x0 + flat_size - 1
    z1 = z0 + flat_size - 1
    reserved: Set[Tuple[int, int]] = set()

    # Outer decorative trim frame (`x0-2..x1+2, z0-2..z1+2`) flush at `y`
    for z in range(z0 - 2, z1 + 3):
        for x in range(x0 - 2, x1 + 3):
            reg.fill(x, y + 1, z, x, min(reg.sy - 1, y + 35), z, "air")
            reserved.add((x, z))
            in_core = (x0 <= x <= x1) and (z0 <= z <= z1)
            if not in_core:
                on_outer = x in (x0 - 2, x1 + 2) or z in (z0 - 2, z1 + 2)
                reg.set(x, y, z, "stripped_cherry_wood" if on_outer else "calcite", **({"axis": "y"} if on_outer else {}))
                continue

            # Inside exact 10x10 flat joining pad: inlaid compass star + flush froglight glow!
            dx = abs((x - x0) - (flat_size - 1) / 2.0)
            dz = abs((z - z0) - (flat_size - 1) / 2.0)
            if dx <= 0.6 and dz <= 0.6:
                reg.set(x, y - 1, z, "pearlescent_froglight", axis="y")
                reg.set(x, y, z, "pink_stained_glass")
            elif (dx <= 0.6 and dz <= 3.6) or (dz <= 0.6 and dx <= 3.6):
                reg.set(x, y, z, "pink_terracotta")
            elif abs(dx - dz) <= 0.6 and dx <= 2.6:
                reg.set(x, y, z, "cherry_planks")
            elif x in (x0, x1) or z in (z0, z1):
                reg.set(x, y, z, "smooth_quartz")
            else:
                reg.set(x, y, z, "calcite")

    # 4 Ornate Sakura Lantern Posts OUTSIDE the 10x10 pad at `(x0-2, z0-2)` corners
    for px, pz in ((x0 - 2, z0 - 2), (x1 + 2, z0 - 2), (x0 - 2, z1 + 2), (x1 + 2, z1 + 2)):
        sakura_streetlamp(reg, px, y + 1, pz)

    return reserved


def sakura_streetlamp(reg: SubRegion, x: int, y_base: int, z: int, wood: str = "cherry") -> None:
    """Delicate Japanese/Sakura garden lantern post (`4` blocks tall, warm `lantern` + `pearlescent_froglight`)."""
    reg.set(x, y_base, z, "diorite_wall" if wood == "cherry" else "stone_brick_wall")
    reg.set(x, y_base + 1, z, f"{wood}_fence")
    reg.set(x, y_base + 2, z, f"{wood}_fence")
    reg.set(x, y_base + 3, z, "pearlescent_froglight", axis="y")
    reg.set(x, y_base + 4, z, f"{wood}_slab", type="bottom")
    for dx, dz, fc in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")):
        reg.set_if_air(x + dx, y_base + 3, z + dz, f"{wood}_trapdoor", facing=fc, half="bottom", open="true")


def garden_bench(reg: SubRegion, x: int, y: int, z: int, axis: str = "x", wood: str = "cherry") -> None:
    """3-block wide cozy park bench with stair seats & trapdoor armrests."""
    if axis == "x":
        for dx in (-1, 0, 1):
            reg.set(x + dx, y, z, f"{wood}_stairs", facing="south", half="bottom")
        reg.set_if_air(x - 2, y, z, f"{wood}_trapdoor", facing="west", half="bottom", open="true")
        reg.set_if_air(x + 2, y, z, f"{wood}_trapdoor", facing="east", half="bottom", open="true")
    else:
        for dz in (-1, 0, 1):
            reg.set(x, y, z + dz, f"{wood}_stairs", facing="east", half="bottom")
        reg.set_if_air(x, y, z - 2, f"{wood}_trapdoor", facing="north", half="bottom", open="true")
        reg.set_if_air(x, y, z + 2, f"{wood}_trapdoor", facing="south", half="bottom", open="true")


def organic_tree(
    reg: SubRegion,
    tx: int,
    y_ground: int,
    tz: int,
    scale: float = 1.0,
    wood_block: str = "cherry_wood",
    leaf_primary: str = "cherry_leaves",
    leaf_accent: str = "flowering_azalea_leaves",
    glass_blossom: Optional[str] = "pink_stained_glass",
    swing_dir: Optional[str] = None,
    seed: int = 17,
) -> Dict[str, object]:
    """Sculpt a custom organic leaning cherry/oak tree with:
    - 4 asymmetric flared `cherry_wood` roots gripping the ground
    - Curved 6-connected tapered trunk & 5 radiating boughs (`spline_tube`)
    - Airy "Cluster & Subtract" pancake leaf clouds (`persistent=true`)
    - Optional horizontal swing limb + 5-wide hanging wooden chain swing in `swing_dir`!
    """
    trunk_h = int(round(9.5 * scale))
    lean_x = (hash01(tx, 1, tz, seed) - 0.5) * 2.4
    lean_z = (hash01(tx, 2, tz, seed) - 0.5) * 2.4

    # 1. Flared roots around `(tx, y_ground, tz)` (guarantees 0 lollipop sticks & grounded beauty!)
    root_angles = [0.2, 1.75, 3.3, 4.85]
    for ri, ang in enumerate(root_angles):
        r_len = 2.2 + (ri % 2) * 0.7
        rx_end = tx + math.cos(ang) * r_len
        rz_end = tz + math.sin(ang) * r_len
        spline_tube(
            reg,
            [(tx, y_ground + 2.2, tz), (tx + math.cos(ang) * 1.2, y_ground + 0.9, tz + math.sin(ang) * 1.2), (rx_end, y_ground, rz_end)],
            r_start=0.65, r_end=0.35, block=wood_block,
        )

    # 2. Curved tapered main trunk
    top_x = tx + lean_x
    top_z = tz + lean_z
    top_y = y_ground + trunk_h
    spline_tube(
        reg,
        [
            (tx, y_ground, tz),
            (tx + lean_x * 0.4, y_ground + trunk_h * 0.5, tz + lean_z * 0.4),
            (top_x, top_y, top_z),
        ],
        r_start=1.05 * min(1.25, scale),
        r_end=0.55,
        block=wood_block,
    )

    # 3. Radiating curved canopy branches + cloud-cluster foliage pads
    canopy_centers: List[Tuple[float, float, float, float, float]] = [
        (top_x, top_y + 1.4, top_z, 4.4 * scale, 2.3 * scale),
    ]
    n_branches = 5
    for bi in range(n_branches):
        ang = (bi / float(n_branches)) * 2.0 * math.pi + hash01(tx, bi, tz, seed) * 0.5
        b_len = (4.6 + (bi % 2) * 1.3) * scale
        by_start = y_ground + trunk_h * (0.62 + 0.06 * (bi % 3))
        bx_end = top_x + math.cos(ang) * b_len
        bz_end = top_z + math.sin(ang) * b_len
        by_end = top_y + 0.5 + (bi % 2) * 1.1
        spline_tube(
            reg,
            [
                (tx + lean_x * 0.5, by_start, tz + lean_z * 0.5),
                (top_x + math.cos(ang) * b_len * 0.55, by_end + 0.6, top_z + math.sin(ang) * b_len * 0.55),
                (bx_end, by_end, bz_end),
            ],
            r_start=0.55,
            r_end=0.35,
            block=wood_block,
        )
        canopy_centers.append((bx_end, by_end + 0.8, bz_end, 3.6 * scale, 2.0 * scale))

    # 4. Optional sturdy horizontal swing branch + 5-wide wooden chain swing!
    swing_placed = False
    if swing_dir in ("north", "south", "east", "west"):
        dx_s, dz_s = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}[swing_dir]
        limb_y = y_ground + 6
        sx_anchor = tx + dx_s * 5
        sz_anchor = tz + dz_s * 5
        # Thick horizontal timber limb from trunk out to `6` blocks
        for step in range(0, 7):
            bx = tx + dx_s * step
            bz = tz + dz_s * step
            reg.set(bx, limb_y, bz, wood_block, axis="y")
            if step <= 2:
                reg.set(bx, limb_y - 1, bz, wood_block, axis="y")
        # Crossbar along swing axis so both chains attach directly to solid wood!
        swing_axis = "x" if swing_dir in ("north", "south") else "z"
        for off in (-2, -1, 0, 1, 2):
            cx_b = sx_anchor + (off if swing_axis == "x" else 0)
            cz_b = sz_anchor + (off if swing_axis == "z" else 0)
            reg.set(cx_b, limb_y, cz_b, wood_block, axis="y")
        canopy_centers.append((sx_anchor, limb_y + 1.8, sz_anchor, 3.2, 1.8))

        # Hang chains (`limb_y - 1` down to `seat_y + 1`) & 5-wide cherry slab swing seat (`y_ground + 2`)
        seat_y = y_ground + 2
        for off in (-2, 2):
            cx_c = sx_anchor + (off if swing_axis == "x" else 0)
            cz_c = sz_anchor + (off if swing_axis == "z" else 0)
            for cy in range(seat_y + 1, limb_y):
                reg.set(cx_c, cy, cz_c, "iron_chain", axis="y")
            reg.set(cx_c, seat_y + 1, cz_c, "cherry_trapdoor", facing=swing_dir, half="bottom", open="false")
        for off in (-2, -1, 0, 1, 2):
            cx_s = sx_anchor + (off if swing_axis == "x" else 0)
            cz_s = sz_anchor + (off if swing_axis == "z" else 0)
            reg.set(cx_s, seat_y, cz_s, "cherry_slab", type="top")
        swing_placed = True

    # 5. Sculpt airy layered leaf clouds ("Cluster & Subtract")
    for cx_c, cy_c, cz_c, rx_c, ry_c in canopy_centers:
        irx = int(math.ceil(rx_c))
        iry = int(math.ceil(ry_c))
        icx, icy, icz = int(round(cx_c)), int(round(cy_c)), int(round(cz_c))
        for dy in range(-iry, iry + 1):
            for dz in range(-irx, irx + 1):
                for dx in range(-irx, irx + 1):
                    d_norm = (dx * dx + dz * dz) / max(1.0, rx_c * rx_c) + (dy * dy) / max(1.0, ry_c * ry_c)
                    if d_norm > 1.0:
                        continue
                    wx, wy, wz = icx + dx, icy + dy, icz + dz
                    h_rnd = hash01(wx, wy, wz, seed + 300)
                    # Subtract 22% of outer fringe so canopy looks airy and sunlit!
                    if d_norm > 0.68 and h_rnd < 0.24:
                        continue
                    if glass_blossom and d_norm > 0.55 and h_rnd > 0.91:
                        reg.set_if_air(wx, wy, wz, glass_blossom)
                    elif h_rnd > 0.84:
                        reg.set_if_air(wx, wy, wz, leaf_accent, persistent="true")
                    else:
                        reg.set_if_air(wx, wy, wz, leaf_primary, persistent="true")

    # Hang 2 warm blossom lanterns under canopy limbs
    for ang_l in (0.9, 4.0):
        lx = int(round(tx + math.cos(ang_l) * 3.0))
        lz = int(round(tz + math.sin(ang_l) * 3.0))
        # Walk down from `top_y` until we find the underside of leaves/wood
        for yy in range(int(top_y), y_ground + 4, -1):
            if reg.get(lx, yy, lz) != "air" and reg.get(lx, yy - 1, lz) == "air" and reg.get(lx, yy - 2, lz) == "air":
                reg.set(lx, yy - 1, lz, "iron_chain", axis="y")
                reg.set(lx, yy - 2, lz, "lantern", hanging="true")
                break

    return {"pos": [tx, y_ground, tz], "swing": swing_placed}


def scatter_blossom_flora(
    reg: SubRegion,
    y_surface: int,
    excluded_xz: Set[Tuple[int, int]],
    density: float = 0.22,
    pink_accent_ratio: float = 0.28,
    seed: int = 808,
) -> int:
    """Place natural Minecraft meadow foliage (`short_grass`, `fern`, `azalea`, `flowering_azalea`)
    with clustered `pink_petals` / tulip flowerbeds and invisible `moss_carpet`-covered ground glow lights!
    Uses `fbm2d` clustering so open green lawns stay clean & breathable while flowerbeds look intentional.
    """
    placed = 0
    for z in range(3, reg.sz - 3):
        for x in range(3, reg.sx - 3):
            if (x, z) in excluded_xz:
                continue
            sy = y_surface + 1 if reg.get(x, y_surface + 1, z) in ("moss_block", "grass_block") else y_surface
            ground = reg.get(x, sy, z)
            if ground not in ("moss_block", "grass_block"):
                continue
            if reg.get(x, sy + 1, z) != "air":
                continue

            # Invisible moss-carpet ground glow every ~14 blocks so lawns glow softly at night
            if (x % 14 == 5) and (z % 14 == 9):
                reg.set(x, sy, z, "ochre_froglight", axis="y")
                reg.set(x, sy + 1, z, "moss_carpet")
                placed += 1
                continue

            patch = (fbm2d(x, z, scale=7.5, octaves=2, seed=seed) + 1.0) * 0.5
            if patch < 0.44:
                continue  # Keep open green grass breathing room!
            r = hash01(x, sy, z, seed + 13)
            if r > density * (1.35 if patch > 0.62 else 0.75):
                continue

            flower_patch = (fbm2d(x, z, scale=6.0, octaves=2, seed=seed + 71) + 1.0) * 0.5
            pick = hash01(x, sy + 7, z, seed + 19)
            if flower_patch > (1.0 - pink_accent_ratio):
                # Clustered blossom garden patch
                if pick < 0.56:
                    amt = str(1 + int(pick * 10) % 4)
                    facing = ("north", "east", "south", "west")[(x + z) % 4]
                    reg.set(x, sy + 1, z, "pink_petals", flower_amount=amt, facing=facing)
                elif pick < 0.72:
                    reg.set(x, sy + 1, z, "pink_tulip")
                elif pick < 0.84:
                    reg.set(x, sy + 1, z, "white_tulip")
                elif pick < 0.92:
                    reg.set(x, sy + 1, z, "flowering_azalea")
                elif sy + 2 < reg.sy and reg.get(x, sy + 2, z) == "air":
                    reg.set_double_plant(x, sy + 1, z, "peony")
            else:
                # Lush natural meadow greenery
                if pick < 0.68:
                    reg.set(x, sy + 1, z, "short_grass")
                elif pick < 0.86:
                    reg.set(x, sy + 1, z, "fern")
                elif pick < 0.94:
                    reg.set(x, sy + 1, z, "oxeye_daisy")
                else:
                    reg.set(x, sy + 1, z, "azalea")
            placed += 1
    return placed

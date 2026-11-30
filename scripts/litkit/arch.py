"""Constructive Minecraft Architectural Primitives (`litkit.arch`).

Replaces v2's canned spawn props with general-purpose voxel architectural solvers:
- Coordinate-hashed weighted block mixes (`mix`) & dithered vertical gradients (`gradient`)
- Multi-plane walls & framed window/arch bays (`wall_box`, `framed_window`, `column`, `buttress`, `flying_buttress`)
- Parametric roofs (`gable_roof`, `hip_roof`, `dome_roof`, `cone_spire`) with upside-down soffit stairs & gable infill
- Pointed Gothic, Roman semicircular, and segmental arches (`arch`) + crossed `rib_vault`s
- Headroom-safe staircases (`straight_staircase`, `spiral_staircase`) that guarantee `>= 3` blocks player clearance
- Floor plates & exposed ceiling rafters (`floor_plate`, `ceiling_beams`)
"""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional, Sequence, Tuple, Union

from .registry import DIR_DELTA, OPPOSITE_DIR, is_log_or_pillar, is_slab, is_stairs
from .schematic import SubRegion

BlockSelector = Union[str, Callable[[int, int, int], str]]


def hash01(x: int, y: int, z: int, seed: int = 1337) -> float:
    """Deterministic coordinate hash in `[0.0, 1.0)` with zero spatial banding."""
    h = (int(x) * 374761393 + int(y) * 668265263 + int(z) * 2147483647 + int(seed) * 1597334677) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = (h ^ (h >> 16)) & 0xFFFFFFFF
    return h / 4294967296.0


def mix(weights: Dict[str, float], seed: int = 101) -> Callable[[int, int, int], str]:
    """Return a `(x, y, z) -> block_spec` function sampling `weights` deterministically."""
    items = [(blk, float(w)) for blk, w in weights.items() if float(w) > 0]
    if not items:
        raise ValueError("mix() requires at least one positive weight")
    total = sum(w for _, w in items)
    cum: List[Tuple[float, str]] = []
    acc = 0.0
    for blk, w in items:
        acc += w / total
        cum.append((acc, blk))

    def _pick(x: int, y: int, z: int) -> str:
        r = hash01(x, y, z, seed)
        for thresh, blk in cum:
            if r <= thresh:
                return blk
        return cum[-1][1]

    return _pick


def gradient(
    stops: Sequence[str],
    y_min: int,
    y_max: int,
    dither: float = 0.35,
    seed: int = 202,
) -> Callable[[int, int, int], str]:
    """Vertical block gradient from `stops[0]` at `y_min` to `stops[-1]` at `y_max` with organic dithering."""
    if not stops:
        raise ValueError("gradient() requires at least 1 block stop")
    if len(stops) == 1 or y_max <= y_min:
        b0 = stops[0]
        return lambda x, y, z: b0

    n = len(stops)
    span = float(max(1, y_max - y_min))

    def _pick(x: int, y: int, z: int) -> str:
        t = (float(y) - float(y_min)) / span
        jitter = (hash01(x, y, z, seed) - 0.5) * dither
        pos = max(0.0, min(float(n - 1), (t + jitter / max(1, n - 1)) * (n - 1)))
        return stops[int(round(pos))]

    return _pick


def _eval_block(sel: BlockSelector, x: int, y: int, z: int) -> str:
    return sel(x, y, z) if callable(sel) else sel


# ------------------------------------------------------------ Structural Framing, Walls & Columns
def wall_box(
    reg: SubRegion,
    x1: int, y1: int, z1: int,
    x2: int, y2: int, z2: int,
    wall_block: BlockSelector,
    corner_pillar: Optional[str] = None,
    top_beam: Optional[str] = None,
    base_trim: Optional[str] = None,
    proud_pillars: bool = False,
    clear_interior: bool = True,
) -> None:
    """Build a 4-sided structural shell with optional proud/flush corner pillars, base plinth, and top ring beam."""
    lx, hx = min(x1, x2), max(x1, x2)
    ly, hy = min(y1, y2), max(y1, y2)
    lz, hz = min(z1, z2), max(z1, z2)

    for y in range(ly, hy + 1):
        for z in range(lz, hz + 1):
            for x in range(lx, hx + 1):
                on_x = x in (lx, hx)
                on_z = z in (lz, hz)
                if on_x or on_z:
                    if on_x and on_z and corner_pillar and not proud_pillars:
                        if is_log_or_pillar(corner_pillar):
                            reg.set(x, y, z, corner_pillar, axis="y")
                        else:
                            reg.set(x, y, z, corner_pillar)
                    elif y == ly and base_trim:
                        reg.set(x, y, z, base_trim)
                    elif y == hy and top_beam:
                        if is_log_or_pillar(top_beam):
                            ax = "x" if on_z and not on_x else ("z" if on_x and not on_z else "y")
                            reg.set(x, y, z, top_beam, axis=ax)
                        else:
                            reg.set(x, y, z, top_beam)
                    else:
                        reg.set(x, y, z, _eval_block(wall_block, x, y, z))
                elif clear_interior:
                    reg.set(x, y, z, "air")

    if corner_pillar and proud_pillars:
        for cx, dx in ((lx, -1), (hx, 1)):
            for cz, dz in ((lz, -1), (hz, 1)):
                for px, pz in ((cx + dx, cz), (cx, cz + dz)):
                    for y in range(ly, hy + 1):
                        if is_log_or_pillar(corner_pillar):
                            reg.set(px, y, pz, corner_pillar, axis="y")
                        else:
                            reg.set(px, y, pz, corner_pillar)


def column(
    reg: SubRegion,
    x: int, y1: int, y2: int, z: int,
    shaft: str = "polished_basalt",
    base_stair: Optional[str] = "stone_brick_stairs",
    capital_stair: Optional[str] = "stone_brick_stairs",
) -> None:
    """Vertical architectural column with optional flared stair base and capital."""
    ly, hy = min(y1, y2), max(y1, y2)
    for y in range(ly, hy + 1):
        if is_log_or_pillar(shaft):
            reg.set(x, y, z, shaft, axis="y")
        else:
            reg.set(x, y, z, shaft)

    for d_name, (dx, _, dz) in DIR_DELTA.items():
        if d_name in ("up", "down"):
            continue
        inward = OPPOSITE_DIR[d_name]
        if base_stair:
            reg.set_if_air(x + dx, ly, z + dz, base_stair, facing=inward, half="bottom")
        if capital_stair:
            reg.set_if_air(x + dx, hy, z + dz, capital_stair, facing=inward, half="top")


def buttress(
    reg: SubRegion,
    x: int, y_base: int, y_top: int, z: int,
    outward_dir: str,
    block: BlockSelector = "stone_bricks",
    stair_block: str = "stone_brick_stairs",
    depth: int = 2,
) -> None:
    """Stepped exterior masonry buttress projecting `depth` blocks in `outward_dir`."""
    dx, _, dz = DIR_DELTA[outward_dir]
    inward = OPPOSITE_DIR[outward_dir]
    total_h = max(2, y_top - y_base + 1)
    for step in range(1, depth + 1):
        # Outer tiers step down gracefully
        tier_top = y_base + int(round(total_h * (1.0 - (step - 1) / float(depth + 0.4)))) - 1
        bx, bz = x + dx * step, z + dz * step
        for y in range(y_base, tier_top):
            reg.set(bx, y, bz, _eval_block(block, bx, y, bz))
        reg.set(bx, tier_top, bz, stair_block, facing=inward, half="bottom")


def flying_buttress(
    reg: SubRegion,
    pier_xz: Tuple[int, int],
    wall_xz: Tuple[int, int],
    y_base: int,
    y_spring: int,
    y_wall_attach: int,
    pier_block: BlockSelector = "stone_bricks",
    stair_block: str = "stone_brick_stairs",
    slab_block: str = "stone_brick_slab",
    pinnacle_wall: str = "stone_brick_wall",
) -> None:
    """Gothic outer pier + pinnacle + angled flyer arch bracing a high clerestory wall."""
    px, pz = pier_xz
    wx, wz = wall_xz
    # Outer pier + spirelet pinnacle
    pinnacle_base = max(y_spring + 2, y_wall_attach + 1)
    for y in range(y_base, pinnacle_base + 1):
        reg.set(px, y, pz, _eval_block(pier_block, px, y, pz))
    reg.set(px, pinnacle_base + 1, pz, stair_block, facing="north", half="bottom")
    reg.set(px, pinnacle_base + 2, pz, pinnacle_wall)
    reg.set(px, pinnacle_base + 3, pz, pinnacle_wall)

    # Angled flyer from `(px, y_spring, pz)` up to `(wx, y_wall_attach, wz)`
    steps = max(abs(wx - px), abs(wz - pz))
    if steps <= 1:
        return
    inward_dir = (
        ("east" if wx > px else "west") if abs(wx - px) >= abs(wz - pz) else ("south" if wz > pz else "north")
    )
    outward_dir = OPPOSITE_DIR[inward_dir]
    for i in range(1, steps):
        t = i / float(steps)
        bx = int(round(px + (wx - px) * t))
        bz = int(round(pz + (wz - pz) * t))
        # Slight upward arch curve
        yf = y_spring + (y_wall_attach - y_spring) * t + math.sin(t * math.pi) * 0.65
        yi = int( math.floor(yf) )
        frac = yf - yi
        if frac < 0.5:
            reg.set(bx, yi, bz, stair_block, facing=inward_dir, half="bottom")
            reg.set_if_air(bx, yi - 1, bz, stair_block, facing=outward_dir, half="top")
        else:
            reg.set(bx, yi, bz, _eval_block(pier_block, bx, yi, bz))
            reg.set_if_air(bx, yi + 1, bz, slab_block, type="bottom")


def framed_window(
    reg: SubRegion,
    x: int, y: int, z: int,
    facing: str,
    width: int = 1,
    height: int = 3,
    glass: str = "light_gray_stained_glass_pane",
    sill_stair: Optional[str] = "stone_brick_stairs",
    header_stair: Optional[str] = "stone_brick_stairs",
    shutter_trapdoor: Optional[str] = None,
) -> None:
    """Carve a glazed window opening facing `facing` (`north`/`south`/`east`/`west`) with proud sill, lintel & shutters."""
    # Lateral tangent vector along the wall
    lat = "east" if facing in ("north", "south") else "south"
    lx, _, lz = DIR_DELTA[lat]
    ox, _, oz = DIR_DELTA[facing]
    inward = OPPOSITE_DIR[facing]

    half_w = (width - 1) // 2
    for w_i in range(-half_w, -half_w + width):
        wx, wz = x + lx * w_i, z + lz * w_i
        for dy in range(height):
            reg.set(wx, y + dy, wz, glass)
        if sill_stair:
            reg.set(wx + ox, y - 1, wz + oz, sill_stair, facing=inward, half="top")
        if header_stair:
            reg.set(wx + ox, y + height, wz + oz, header_stair, facing=inward, half="bottom")

    if shutter_trapdoor:
        for edge_off in (-half_w - 1, -half_w + width):
            sx, sz = x + lx * edge_off + ox, z + lz * edge_off + oz
            for dy in range(height):
                reg.set_if_air(sx, y + dy, sz, shutter_trapdoor, facing=facing, half="bottom", open="true")


# ------------------------------------------------------------ Arches & Ribbed Vaults
def arch(
    reg: SubRegion,
    x1: int, z1: int,
    x2: int, z2: int,
    y_base: int,
    y_crown: int,
    block: BlockSelector = "stone_bricks",
    stair_block: Optional[str] = "stone_brick_stairs",
    slab_block: Optional[str] = "stone_brick_slab",
    style: str = "pointed",
    carve_opening: bool = True,
) -> None:
    """Construct a vertical masonry arch (`style = 'pointed' | 'semicircular' | 'segmental'`)
    spanning from `(x1, z1)` to `(x2, z2)` with piers from `y_base` and arch springing up to `y_crown`.
    """
    along_x = abs(x2 - x1) >= abs(z2 - z1)
    span = abs(x2 - x1) if along_x else abs(z2 - z1)
    if span < 2:
        return

    arch_h = max(2, int(round((y_crown - y_base) * 0.48)))
    y_spring = y_crown - arch_h
    half = span / 2.0

    for i in range(span + 1):
        bx = min(x1, x2) + i if along_x else x1
        bz = z1 if along_x else min(z1, z2) + i

        if i in (0, span):
            for y in range(y_base, y_crown + 1):
                reg.set(bx, y, bz, _eval_block(block, bx, y, bz))
            continue

        # Normalized horizontal distance from center `u in [-1, 1]`
        u = (i - half) / half
        au = abs(u)
        if style == "pointed":
            # Two intersecting arcs creating a crisp Gothic lancet point at u=0
            curve = math.sqrt(max(0.0, 1.0 - (au * 0.82 + 0.18) ** 2)) / math.sqrt(1.0 - 0.18**2)
        elif style == "segmental":
            curve = max(0.0, 1.0 - au * au * 0.75)
        else:
            curve = math.sqrt(max(0.0, 1.0 - au * au))

        y_intrados = y_spring + int(round(curve * arch_h))
        if carve_opening:
            for y in range(y_base, y_intrados):
                reg.set(bx, y, bz, "air")

        # Archivolts & spandrel fill up to `y_crown`
        for y in range(y_intrados + 1, y_crown + 1):
            reg.set(bx, y, bz, _eval_block(block, bx, y, bz))

        # Intrados smoothing with upside-down stairs or top slabs
        if au < 0.22 and slab_block and style != "pointed":
            reg.set(bx, y_intrados, bz, slab_block, type="top")
        elif stair_block and au >= 0.22:
            out_dir = ("west" if u < 0 else "east") if along_x else ("north" if u < 0 else "south")
            reg.set(bx, y_intrados, bz, stair_block, facing=out_dir, half="top")
        else:
            reg.set(bx, y_intrados, bz, _eval_block(block, bx, y_intrados, bz))


def rib_vault(
    reg: SubRegion,
    x1: int, z1: int,
    x2: int, z2: int,
    y_spring: int,
    y_apex: int,
    rib_block: str = "polished_deepslate",
    web_block: Optional[BlockSelector] = "stone_bricks",
    boss_block: Optional[str] = "chiseled_stone_bricks",
    lantern_hang: Optional[str] = "lantern",
) -> None:
    """Build a quadripartite Gothic / Romanesque vaulted ceiling bay over `(x1..x2, z1..z2)`."""
    lx, hx = min(x1, x2), max(x1, x2)
    lz, hz = min(z1, z2), max(z1, z2)
    cx, cz = (lx + hx) / 2.0, (lz + hz) / 2.0
    rx = max(1.0, (hx - lx) / 2.0)
    rz = max(1.0, (hz - lz) / 2.0)
    rise = max(1, y_apex - y_spring)

    for z in range(lz, hz + 1):
        for x in range(lx, hx + 1):
            ux = abs(x - cx) / rx
            uz = abs(z - cz) / rz
            # Groin / rib vault height surface: max of barrel arches along X and Z
            hx_curve = math.sqrt(max(0.0, 1.0 - ux * ux * 0.88))
            hz_curve = math.sqrt(max(0.0, 1.0 - uz * uz * 0.88))
            h_norm = min(hx_curve, hz_curve) * 0.35 + max(hx_curve, hz_curve) * 0.65
            vy = y_spring + int(round(h_norm * rise))

            on_diag = abs(ux - uz) <= (1.15 / max(rx, rz))
            on_transverse = abs(x - cx) < 0.6 or abs(z - cz) < 0.6
            if on_diag or on_transverse:
                reg.set(x, vy, z, rib_block)
            elif web_block:
                reg.set(x, vy, z, _eval_block(web_block, x, vy, z))

    mx, mz = int(round(cx)), int(round(cz))
    if boss_block:
        reg.set(mx, y_apex, mz, boss_block)
    if lantern_hang:
        reg.set(mx, y_apex - 1, mz, "iron_chain", axis="y")
        reg.set(mx, y_apex - 2, mz, lantern_hang, hanging="true")


# ------------------------------------------------------------ Parametric Roof Solvers
def gable_roof(
    reg: SubRegion,
    x1: int, z1: int,
    x2: int, z2: int,
    y_eave: int,
    ridge_axis: str = "z",
    stair_block: str = "deepslate_tile_stairs",
    slab_block: str = "deepslate_tile_slab",
    ridge_block: str = "deepslate_tiles",
    trim_stair: Optional[str] = "spruce_stairs",
    trim_slab: Optional[str] = "spruce_slab",
    gable_wall: Optional[BlockSelector] = "stone_bricks",
    overhang: int = 1,
    pitch: str = "standard",
) -> int:
    """Build a crisp Gable Roof (`pitch = 'low' | 'standard' | 'steep'`) with overhanging eaves,
    upside-down soffit stairs (zero jagged stair undersides!), trim verges, ridge beam, and gable infill.
    Returns `y_ridge` (highest Y placed).
    """
    lx, hx = min(x1, x2), max(x1, x2)
    lz, hz = min(z1, z2), max(z1, z2)
    along_z = ridge_axis.lower() == "z"

    span_min = lx if along_z else lz
    span_max = hx if along_z else hz
    run_min = (lz if along_z else lx) - overhang
    run_max = (hz if along_z else hx) + overhang

    outer_min = span_min - overhang
    outer_max = span_max + overhang
    half_steps = (outer_max - outer_min) // 2
    even_width = ((outer_max - outer_min) % 2) == 1

    # Place gable end triangles first so roof slopes cap them cleanly
    if gable_wall:
        for end_coord in (lz if along_z else lx, hz if along_z else hx):
            for step in range(overhang, half_steps + 1):
                c_lo = outer_min + step
                c_hi = outer_max - step
                if pitch == "steep":
                    y_top = y_eave + (step * 2) - 1
                elif pitch == "low":
                    y_top = y_eave + (step // 2)
                else:
                    y_top = y_eave + step - 1
                for c in range(c_lo, c_hi + 1):
                    for yy in range(y_eave, y_top + 1):
                        if along_z:
                            reg.set(c, yy, end_coord, _eval_block(gable_wall, c, yy, end_coord))
                        else:
                            reg.set(end_coord, yy, c, _eval_block(gable_wall, end_coord, yy, c))

    peak_y = y_eave
    for r in range(run_min, run_max + 1):
        is_verge = r in (run_min, run_max)
        st = (trim_stair or stair_block) if is_verge else stair_block
        sl = (trim_slab or slab_block) if is_verge else slab_block

        for step in range(half_steps + 1):
            c_left = outer_min + step
            c_right = outer_max - step
            f_left = "east" if along_z else "south"
            f_right = "west" if along_z else "north"

            if pitch == "steep":
                # Gothic 2:1 pitch: full block + top stair per horizontal step
                by = y_eave + step * 2
                peak_y = max(peak_y, by + 1)
                for c_pos, f_up, f_dn in ((c_left, f_left, f_right), (c_right, f_right, f_left)):
                    if along_z:
                        reg.set(c_pos, by, r, ridge_block)
                        reg.set(c_pos, by + 1, r, st, facing=f_up, half="bottom")
                        if step > 0:
                            reg.set_if_air(c_pos, by - 1, r, st, facing=f_dn, half="top")
                    else:
                        reg.set(r, by, c_pos, ridge_block)
                        reg.set(r, by + 1, c_pos, st, facing=f_up, half="bottom")
                        if step > 0:
                            reg.set_if_air(r, by - 1, c_pos, st, facing=f_dn, half="top")
            elif pitch == "low":
                # Gentle 1:2 slab roof
                by = y_eave + (step // 2)
                slab_t = "bottom" if (step % 2 == 0) else "top"
                peak_y = max(peak_y, by)
                for c_pos in (c_left, c_right):
                    if along_z:
                        reg.set(c_pos, by, r, sl, type=slab_t)
                    else:
                        reg.set(r, by, c_pos, sl, type=slab_t)
            else:
                # Classic 45-degree stair roof + upside-down soffit stair underneath
                by = y_eave + step
                peak_y = max(peak_y, by)
                if c_left == c_right:
                    # Odd span: crisp slab/full ridge cap along exact center!
                    if along_z:
                        reg.set(c_left, by, r, ridge_block if is_verge else sl, **({} if is_verge else {"type": "bottom"}))
                        reg.set_if_air(c_left, by - 1, r, ridge_block)
                    else:
                        reg.set(r, by, c_left, ridge_block if is_verge else sl, **({} if is_verge else {"type": "bottom"}))
                        reg.set_if_air(r, by - 1, c_left, ridge_block)
                else:
                    for c_pos, f_up, f_dn in ((c_left, f_left, f_right), (c_right, f_right, f_left)):
                        if along_z:
                            reg.set(c_pos, by, r, st, facing=f_up, half="bottom")
                            if step > 0:
                                reg.set_if_air(c_pos, by - 1, r, st, facing=f_dn, half="top")
                        else:
                            reg.set(r, by, c_pos, st, facing=f_up, half="bottom")
                            if step > 0:
                                reg.set_if_air(r, by - 1, c_pos, st, facing=f_dn, half="top")

        # Even-width center crest
        if even_width and pitch == "standard":
            pass  # Paired opposing stairs meet back-to-back cleanly

    return peak_y


def hip_roof(
    reg: SubRegion,
    x1: int, z1: int,
    x2: int, z2: int,
    y_eave: int,
    stair_block: str = "dark_oak_stairs",
    slab_block: str = "dark_oak_slab",
    cap_block: str = "dark_oak_planks",
    overhang: int = 1,
) -> int:
    """4-way sloped Hip / Pyramid Roof. `SubRegion.auto_connect()` automatically turns all 4 diagonal
    hip ridges into `outer_left` / `outer_right` corner stairs!
    """
    lx, hx = min(x1, x2) - overhang, max(x1, x2) + overhang
    lz, hz = min(z1, z2) - overhang, max(z1, z2) + overhang
    layers = min(hx - lx, hz - lz) // 2
    peak_y = y_eave

    for step in range(layers + 1):
        ax1, ax2 = lx + step, hx - step
        az1, az2 = lz + step, hz - step
        by = y_eave + step
        peak_y = by
        if ax1 == ax2 and az1 == az2:
            reg.set(ax1, by, az1, slab_block, type="bottom")
            break
        if ax1 == ax2:
            for z in range(az1, az2 + 1):
                reg.set(ax1, by, z, slab_block, type="bottom")
            break
        if az1 == az2:
            for x in range(ax1, ax2 + 1):
                reg.set(x, by, az1, slab_block, type="bottom")
            break

        for x in range(ax1, ax2 + 1):
            reg.set(x, by, az1, stair_block, facing="south", half="bottom")
            reg.set(x, by, az2, stair_block, facing="north", half="bottom")
        for z in range(az1 + 1, az2):
            reg.set(ax1, by, z, stair_block, facing="east", half="bottom")
            reg.set(ax2, by, z, stair_block, facing="west", half="bottom")
        # Support ring just inside so roof never floats
        if step > 0:
            for x in range(ax1, ax2 + 1):
                reg.set_if_air(x, by - 1, az1, cap_block)
                reg.set_if_air(x, by - 1, az2, cap_block)
            for z in range(az1 + 1, az2):
                reg.set_if_air(ax1, by - 1, z, cap_block)
                reg.set_if_air(ax2, by - 1, z, cap_block)

    reg.auto_connect()
    return peak_y


def dome_roof(
    reg: SubRegion,
    cx: float, y_base: int, cz: float,
    radius: float,
    height: Optional[float] = None,
    shell_block: BlockSelector = "copper_block",
    rib_block: Optional[str] = "deepslate_tiles",
    oculus_radius: float = 0.0,
) -> int:
    """Hemispherical or elliptical architectural Dome (`thickness ~ 1.35` so zero diagonal pinholes leak light!)."""
    h = float(height if height is not None else radius)
    r_outer = float(radius)
    r_inner = max(0.0, r_outer - 1.35)
    h_inner = max(0.0, h - 1.35)

    ir = int(math.ceil(r_outer)) + 1
    ih = int(math.ceil(h)) + 1
    ix0, iz0 = int(round(cx)), int(round(cz))

    for dy in range(0, ih + 1):
        for dz in range(-ir, ir + 1):
            for dx in range(-ir, ir + 1):
                horiz_sq = dx * dx + dz * dz
                if oculus_radius > 0 and horiz_sq <= oculus_radius * oculus_radius and dy >= h * 0.7:
                    reg.set(ix0 + dx, y_base + dy, iz0 + dz, "air")
                    continue
                d_out = horiz_sq / (r_outer * r_outer) + (dy * dy) / (h * h)
                d_in = horiz_sq / max(0.25, r_inner * r_inner) + (dy * dy) / max(0.25, h_inner * h_inner)
                if d_out <= 1.0 and d_in >= 1.0:
                    x, y, z = ix0 + dx, y_base + dy, iz0 + dz
                    on_rib = rib_block and (abs(dx) == 0 or abs(dz) == 0 or abs(abs(dx) - abs(dz)) <= 0)
                    if on_rib and dy < ih - 1:
                        reg.set(x, y, z, rib_block)
                    else:
                        reg.set(x, y, z, _eval_block(shell_block, x, y, z))
    return y_base + int(round(h))


def cone_spire(
    reg: SubRegion,
    cx: float, y_base: int, cz: float,
    base_radius: float,
    height: int,
    block: BlockSelector = "deepslate_bricks",
    finial_wall: str = "deepslate_brick_wall",
    finial_rod: str = "lightning_rod",
) -> int:
    """Tapered conical tower spire with stone wall needle and lightning-rod finial."""
    ix0, iz0 = int(round(cx)), int(round(cz))
    ir = int(math.ceil(base_radius)) + 1
    for dy in range(height):
        t = dy / float(max(1, height - 1))
        # Subtle concave witch-hat / Gothic spire taper (`(1 - t)^1.15`)
        r_curr = base_radius * ((1.0 - t) ** 1.12)
        r_in = max(0.0, r_curr - 1.25)
        for dz in range(-ir, ir + 1):
            for dx in range(-ir, ir + 1):
                d = math.hypot(dx, dz)
                if r_in <= d <= max(0.55, r_curr):
                    reg.set(ix0 + dx, y_base + dy, iz0 + dz, _eval_block(block, ix0 + dx, y_base + dy, iz0 + dz))

    top_y = y_base + height
    reg.set(ix0, top_y, iz0, finial_wall)
    reg.set(ix0, top_y + 1, iz0, finial_wall)
    reg.set(ix0, top_y + 2, iz0, finial_rod, facing="up")
    return top_y + 2


# ------------------------------------------------------------ Playable Interiors & Headroom-Safe Stairs
def floor_plate(
    reg: SubRegion,
    x1: int, y: int, z1: int,
    x2: int, z2: int,
    fill_block: BlockSelector = "spruce_planks",
    border_block: Optional[str] = "stripped_spruce_log",
) -> None:
    lx, hx = min(x1, x2), max(x1, x2)
    lz, hz = min(z1, z2), max(z1, z2)
    for z in range(lz, hz + 1):
        for x in range(lx, hx + 1):
            on_edge = x in (lx, hx) or z in (lz, hz)
            if on_edge and border_block:
                if is_log_or_pillar(border_block):
                    ax = "x" if z in (lz, hz) else "z"
                    reg.set(x, y, z, border_block, axis=ax)
                else:
                    reg.set(x, y, z, border_block)
            else:
                reg.set(x, y, z, _eval_block(fill_block, x, y, z))


def ceiling_beams(
    reg: SubRegion,
    x1: int, y: int, z1: int,
    x2: int, z2: int,
    beam_block: str = "stripped_spruce_log",
    axis: str = "x",
    spacing: int = 4,
) -> None:
    lx, hx = min(x1, x2), max(x1, x2)
    lz, hz = min(z1, z2), max(z1, z2)
    if axis == "x":
        for z in range(lz, hz + 1, max(2, spacing)):
            for x in range(lx, hx + 1):
                if is_log_or_pillar(beam_block):
                    reg.set(x, y, z, beam_block, axis="x")
                else:
                    reg.set(x, y, z, beam_block)
    else:
        for x in range(lx, hx + 1, max(2, spacing)):
            for z in range(lz, hz + 1):
                if is_log_or_pillar(beam_block):
                    reg.set(x, y, z, beam_block, axis="z")
                else:
                    reg.set(x, y, z, beam_block)


def straight_staircase(
    reg: SubRegion,
    x_start: int, y_start: int, z_start: int,
    direction: str,
    rise: int,
    width: int = 2,
    stair_block: str = "stone_brick_stairs",
    soffit_stair: Optional[str] = "stone_brick_stairs",
    headroom: int = 3,
) -> None:
    """Build a playable straight staircase climbing `rise` blocks in `direction`,
    automatically carving `headroom` (`>= 3`) air blocks above every step!
    """
    dx, _, dz = DIR_DELTA[direction]
    lat = "east" if direction in ("north", "south") else "south"
    lx, _, lz = DIR_DELTA[lat]
    back = OPPOSITE_DIR[direction]

    for step in range(rise):
        bx = x_start + dx * step
        by = y_start + step
        bz = z_start + dz * step
        for w in range(width):
            sx, sz = bx + lx * w, bz + lz * w
            for hy in range(1, headroom + 1):
                reg.set(sx, by + hy, sz, "air")
            reg.set(sx, by, sz, stair_block, facing=direction, half="bottom")
            if soffit_stair and step > 0:
                reg.set(sx, by - 1, sz, soffit_stair, facing=back, half="top")


def spiral_staircase(
    reg: SubRegion,
    cx: int, y_base: int, y_top: int, cz: int,
    radius: int = 2,
    newel_block: str = "stripped_spruce_log",
    slab_block: str = "spruce_slab",
    clockwise: bool = True,
    headroom: int = 3,
) -> None:
    """Playable central-newel spiral staircase using alternating bottom/top slabs around `(cx, cz)`
    with automatic `headroom` carving so players walk smoothly up towers without jumping!
    """
    # Build central newel column
    for y in range(y_base, y_top + 2):
        if is_log_or_pillar(newel_block):
            reg.set(cx, y, cz, newel_block, axis="y")
        else:
            reg.set(cx, y, cz, newel_block)

    # Ring of perimeter positions ordered clockwise around `(cx, cz)`
    ring: List[Tuple[int, int]] = []
    for x in range(-radius, radius + 1):
        ring.append((cx + x, cz - radius))
    for z in range(-radius + 1, radius + 1):
        ring.append((cx + radius, cz + z))
    for x in range(radius - 1, -radius - 1, -1):
        ring.append((cx + x, cz + radius))
    for z in range(radius - 1, -radius, -1):
        ring.append((cx - radius, cz + z))
    if not clockwise:
        ring.reverse()

    half_steps = (y_top - y_base) * 2 + 1
    for i in range(half_steps):
        rx, rz = ring[i % len(ring)]
        by = y_base + (i // 2)
        slab_t = "bottom" if (i % 2 == 0) else "top"
        # Fill radially from newel out to `radius`
        steps_rad = max(abs(rx - cx), abs(rz - cz))
        for r_s in range(1, steps_rad + 1):
            px = int(round(cx + (rx - cx) * (r_s / float(steps_rad))))
            pz = int(round(cz + (rz - cz) * (r_s / float(steps_rad))))
            if (px, pz) == (cx, cz):
                continue
            for hy in range(1, headroom + 1):
                reg.set(px, by + hy, pz, "air")
            reg.set(px, by, pz, slab_block, type=slab_t)

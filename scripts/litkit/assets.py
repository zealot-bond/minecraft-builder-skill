"""Studio Asset Library Loader, Palette Customizer, Swing Attacher & Interior Furnisher (`litkit.assets`).

Provides access to the curated studio-grade `.litematic` library in `assets/catalog.json`
(sculpted trees up to 54 blocks tall, detailed multi-gabled houses, spawn medallions, rocks,
and sky islands) WITH mandatory customization tools so agents ALWAYS adapt assets to the
user's requested theme, biome, and interior requirements instead of straight copying them!
"""

from __future__ import annotations

from collections import Counter
import json
import math
import os
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from .arch import hash01
from .registry import (
    AIR_NAMES,
    default_props,
    is_full_solid,
    is_leaves,
    is_passable,
    is_stairs,
    parse_block_spec,
    short_name,
)
from .schematic import LitematicaProject, SubRegion, load_schematic
from .transforms import normalize_mirror, normalize_rotation, transform_block_pos, transform_blockstate

_SKILL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS_DIR = os.path.join(_SKILL_ROOT, "assets")

_CATALOG_CACHE: Optional[Dict[str, Any]] = None
_ASSET_CACHE: Dict[str, SubRegion] = {}


def load_catalog() -> Dict[str, Any]:
    global _CATALOG_CACHE
    if _CATALOG_CACHE is None:
        cpath = os.path.join(ASSETS_DIR, "catalog.json")
        if not os.path.exists(cpath):
            return {"categories": {}, "assets": []}
        with open(cpath, "r", encoding="utf-8") as f:
            _CATALOG_CACHE = json.load(f)
    return _CATALOG_CACHE


def list_assets(
    category: Optional[str] = None,
    min_y: int = 0,
    max_y: int = 999,
    max_xz: int = 999,
    contains_block: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Query curated studio assets by category, height/footprint bounds, or block keyword."""
    cat = load_catalog()
    out: List[Dict[str, Any]] = []
    for a in cat.get("assets", []):
        if category and a["category"] != category:
            continue
        sx, sy, sz = a["size"]
        if not (min_y <= sy <= max_y):
            continue
        if max(sx, sz) > max_xz:
            continue
        if contains_block and not any(contains_block in b for b in a.get("top_blocks", [])):
            continue
        out.append(a)
    return out


def load_asset(asset_id: str) -> SubRegion:
    """Load an asset by catalog ID (`'trees_oak/trees_oak_05'`, `'houses/house_14'`) or file path
    and return a fresh mutable copy of its `SubRegion`.
    """
    import copy

    if os.path.exists(asset_id):
        fp = os.path.abspath(asset_id)
    else:
        rel = asset_id if asset_id.endswith(".litematic") else f"{asset_id}.litematic"
        fp = os.path.join(ASSETS_DIR, rel)
        if not os.path.exists(fp):
            raise FileNotFoundError(f"Asset {asset_id!r} not found at {fp}")

    if fp not in _ASSET_CACHE:
        proj = load_schematic(fp)
        _ASSET_CACHE[fp] = proj.flatten()
    return copy.deepcopy(_ASSET_CACHE[fp])


# Built-in theme remapping presets (customizable & extensible by any prompt!)
BlockRemapRule = Union[str, Sequence[Tuple[str, float]], Callable[[int, int, int, str], str]]


def _pick_weighted(options: Sequence[Tuple[str, float]], x: int, y: int, z: int, seed: int) -> str:
    total = sum(w for _, w in options)
    r = hash01(x, y, z, seed) * total
    acc = 0.0
    for blk, w in options:
        acc += w
        if r <= acc:
            return blk
    return options[-1][0]


def customize_asset(
    reg: SubRegion,
    remap: Optional[Dict[str, BlockRemapRule]] = None,
    rotation: str = "NONE",
    mirror: str = "NONE",
    strip_blocks: Sequence[str] = ("sponge", "barrier", "structure_void", "command_block", "netherite_block"),
    seed: int = 404,
) -> SubRegion:
    """Customize a studio `SubRegion` asset in-place (or transformed copy):
    - Remaps materials via `remap` (`{"old_short_id": "new_id"}` or `{"old_id": [("a", 70), ("b", 30)]}`)
      while **preserving 100% of compatible blockstate properties** (`facing`, `half`, `shape`, `axis`,
      `open`, `waterlogged`, `persistent`, wall/fence connections)!
    - Strips placeholder studio blocks (`sponge`, `barrier`, etc.)
    - Applies exact Litematica `rotation` (`NONE`, `CW_90`, `CW_180`, `CCW_90`) & `mirror` (`NONE`, `LEFT_RIGHT`, `FRONT_BACK`).
    """
    remap = remap or {}
    strip_set = set(strip_blocks)
    rot = normalize_rotation(rotation)
    mir = normalize_mirror(mirror)

    # First apply transform if requested
    if rot != "NONE" or mir != "NONE":
        tmp_p = LitematicaProject(name=reg.name, mc_version=reg.data_version)
        tmp_p.regions[reg.name] = reg
        tmp_p.place_instance(reg.name, reg.name, (0, 0, 0), rotation=rot, mirror=mir)
        reg = tmp_p.realized_regions()[0]

    sx, sy, sz = reg.sx, reg.sy, reg.sz
    grid = reg.grid
    pal = reg.palette

    # Pre-check which palette entries need deterministic vs per-coordinate remapping
    static_map: Dict[int, int] = {}
    dynamic_ids: Dict[int, Tuple[str, Dict[str, str], BlockRemapRule]] = {}

    for old_v, (nm, pr_t) in enumerate(pal):
        if old_v == 0:
            continue
        sn = short_name(nm)
        if sn in strip_set:
            static_map[old_v] = 0
            continue
        if sn in remap:
            rule = remap[sn]
            pr = dict(pr_t)
            if isinstance(rule, str):
                dst_nm, dst_ov = parse_block_spec(rule, data_version=reg.data_version)
                if dst_nm == "minecraft:air":
                    static_map[old_v] = 0
                else:
                    defs = default_props(dst_nm)
                    merged = dict(defs)
                    for k, v in pr.items():
                        if k in merged:
                            merged[k] = v
                    if "[" in rule:
                        merged.update(dst_ov)
                    if is_leaves(dst_nm):
                        merged["persistent"] = "true"
                    static_map[old_v] = reg.pid((dst_nm, merged), _mark_explicit=True)
            else:
                dynamic_ids[old_v] = (sn, pr, rule)

    for y in range(sy):
        y_off = y * sz * sx
        for z in range(sz):
            z_off = y_off + z * sx
            for x in range(sx):
                i = z_off + x
                v = grid[i]
                if v == 0:
                    continue
                if v in static_map:
                    grid[i] = static_map[v]
                elif v in dynamic_ids:
                    sn, pr, rule = dynamic_ids[v]
                    chosen = rule(x, y, z, sn) if callable(rule) else _pick_weighted(rule, x, y, z, seed)
                    dst_nm, dst_ov = parse_block_spec(chosen, data_version=reg.data_version)
                    if dst_nm == "minecraft:air":
                        grid[i] = 0
                    else:
                        defs = default_props(dst_nm)
                        merged = dict(defs)
                        for k, pv in pr.items():
                            if k in merged:
                                merged[k] = pv
                        if "[" in chosen:
                            merged.update(dst_ov)
                        if is_leaves(dst_nm):
                            merged["persistent"] = "true"
                        grid[i] = reg.pid((dst_nm, merged), _mark_explicit=True)

    return reg


def find_trunk_anchor(reg: SubRegion) -> Tuple[int, int, int]:
    """Find `(cx, min_solid_y, cz)` of a tree's grounded trunk base for accurate terrain placement."""
    pts: List[Tuple[int, int]] = []
    base_y = 0
    for y in range(min(6, reg.sy)):
        row_pts = []
        for z in range(reg.sz):
            for x in range(reg.sx):
                s = reg.get(x, y, z)
                if s.endswith(("_wood", "_log", "_roots", "_stem")):
                    row_pts.append((x, z))
        if row_pts:
            if not pts:
                base_y = y
            pts.extend(row_pts)
    if not pts:
        return reg.sx // 2, 0, reg.sz // 2
    cx = int(round(sum(p[0] for p in pts) / len(pts)))
    cz = int(round(sum(p[1] for p in pts) / len(pts)))
    return cx, base_y, cz


def attach_swing_to_tree(
    reg: SubRegion,
    wood: str = "cherry",
    swing_drop_clearance: int = 2,
    swing_direction: str = "south",
    bark_block: Optional[str] = None,
) -> bool:
    """Attach a sturdy horizontal limb (matching the tree's natural bark!) + 5-wide hanging
    wooden chain swing & canopy lanterns directly onto ANY studio tree `SubRegion`.
    """
    tx, base_y, tz = find_trunk_anchor(reg)
    # Auto-detect natural trunk bark so the swing limb blends organically with the trunk!
    if bark_block is None:
        bark_counts: Counter = Counter()
        for y in range(base_y, min(reg.sy, base_y + 8)):
            for z in range(max(0, tz - 3), min(reg.sz, tz + 4)):
                for x in range(max(0, tx - 3), min(reg.sx, tx + 4)):
                    s = reg.get(x, y, z)
                    if s.endswith(("_wood", "_log")):
                        bark_counts[s] += 1
        bark_block = bark_counts.most_common(1)[0][0] if bark_counts else f"{wood}_wood"

    limb_y = min(reg.sy - 4, base_y + 6)
    seat_y = base_y + 2
    dx_d, dz_d = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}[swing_direction]
    swing_axis = "x" if swing_direction in ("north", "south") else "z"

    arm_dist = 5
    ax = max(2, min(reg.sx - 3, tx + dx_d * arm_dist))
    az = max(2, min(reg.sz - 3, tz + dz_d * arm_dist))

    # Build sturdy connecting timber limb from trunk out to `(ax, limb_y, az)` in matching bark!
    steps = max(abs(ax - tx), abs(az - tz), 1)
    for s in range(steps + 1):
        lx = int(round(tx + (ax - tx) * (s / float(steps))))
        lz = int(round(tz + (az - tz) * (s / float(steps))))
        reg.set(lx, limb_y, lz, bark_block, axis="y")
        if s <= 2:
            reg.set(lx, limb_y - 1, lz, bark_block, axis="y")

    # Crossbar at `(ax, limb_y, az)` + clear headroom underneath swing seat!
    for off in (-2, -1, 0, 1, 2):
        cx = ax + (off if swing_axis == "x" else 0)
        cz = az + (off if swing_axis == "z" else 0)
        if not reg.in_bounds(cx, limb_y, cz):
            continue
        reg.set(cx, limb_y, cz, bark_block, axis="y")
        for cy in range(base_y, limb_y):
            reg.set(cx, cy, cz, "air")
        reg.set(cx, seat_y, cz, f"{wood}_slab", type="top")

    # Dual `iron_chain`s + trapdoor armrests
    for off in (-2, 2):
        cx = ax + (off if swing_axis == "x" else 0)
        cz = az + (off if swing_axis == "z" else 0)
        if not reg.in_bounds(cx, limb_y, cz):
            continue
        for cy in range(seat_y + 1, limb_y):
            reg.set(cx, cy, cz, "iron_chain", axis="y")
        reg.set(cx, seat_y + 1, cz, f"{wood}_trapdoor", facing=swing_direction, half="bottom", open="false")

    # Hang 2 warm lanterns from underside of outer leaf canopy!
    lanterns = 0
    for z in range(2, reg.sz - 2, 4):
        for x in range(2, reg.sx - 2, 4):
            if math.hypot(x - tx, z - tz) < 4.5 or lanterns >= 3:
                continue
            for y in range(min(reg.sy - 2, base_y + 16), base_y + 6, -1):
                if is_leaves(reg.get(x, y, z)) and reg.get(x, y - 1, z) == "air" and reg.get(x, y - 2, z) == "air":
                    reg.set(x, y - 1, z, "iron_chain", axis="y")
                    reg.set(x, y - 2, z, "lantern", hanging="true")
                    lanterns += 1
                    break

    return True


def furnish_studio_house_interior(
    reg: SubRegion,
    wood: str = "cherry",
    accent_color: str = "pink",
    floor_y: Optional[int] = None,
    door_side: str = "south",
    room_height: int = 4,
    role: str = "cottage",
) -> Dict[str, Any]:
    """Automatically hollow (if solid-core studio shell) and richly furnish a studio house asset!
    1. Auto-detects `floor_y` (stone plinth height: `1` or `2`).
    2. Computes the exact interior room footprint safely inset from exterior walls & bay windows.
    3. Hollows `y = floor_y + 1 .. floor_y + room_height` cleanly without damaging exterior trim.
    4. Carves a welcoming double doorway (`wood_door`) + porch stairs on `door_side` (`north`/`south`/`east`/`west`).
    5. Installs parquet flooring, woven carpet rug, dining table, bed nook / bakery counter / study wall,
       kitchenette, bookshelves, flower pots, ceiling beams, and warm hanging chandeliers!
    """
    from collections import deque
    from . import interiors

    sx, sy, sz = reg.sx, reg.sy, reg.sz

    # 1. Auto-detect ground floor elevation (above 1-2 block stone foundation plinth)
    if floor_y is None:
        counts_y = []
        for y in range(min(4, sy)):
            c = sum(1 for z in range(sz) for x in range(sx) if reg.get(x, y, z) != "air")
            counts_y.append((c, y))
        # Pick lowest y >= 1 that reaches near-peak footprint (floor slab / timber sill level)
        peak = max(c for c, _ in counts_y) if counts_y else 1
        floor_y = 2
        for y in (1, 2):
            if y < sy:
                cy = sum(1 for z in range(sz) for x in range(sx) if reg.get(x, y, z) != "air")
                if cy >= peak * 0.72:
                    floor_y = y
                    break

    # 2. Compute outer building envelope using ONLY full-solid wall blocks & glass panes
    #    (ignoring exterior decorative stairs/slabs/trapdoors/fences so we NEVER hollow through an exterior wall!)
    occupied = [[False] * sx for _ in range(sz)]
    for z in range(sz):
        for x in range(sx):
            for yy in range(floor_y + 1, min(sy, floor_y + 4)):
                nm, pr = reg.get_state(x, yy, z)
                sn = short_name(nm)
                if is_full_solid(nm, pr) or "glass" in sn:
                    occupied[z][x] = True
                    break

    # Flood exterior empty space around the structural walls
    ext = [[False] * sx for _ in range(sz)]
    q: deque[Tuple[int, int]] = deque()
    for x in range(sx):
        for z in (0, sz - 1):
            if not occupied[z][x]:
                ext[z][x] = True
                q.append((x, z))
    for z in range(sz):
        for x in (0, sx - 1):
            if not ext[z][x] and not occupied[z][x]:
                ext[z][x] = True
                q.append((x, z))
    while q:
        cx, cz = q.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = cx + dx, cz + dz
            if 0 <= nx < sx and 0 <= nz < sz and not ext[nz][nx] and not occupied[nz][nx]:
                ext[nz][nx] = True
                q.append((nx, nz))

    # Distance from exterior air (8-connected): dist == 1 is the structural outer wall; dist >= 2 is safely INSIDE!
    dist = [[-1] * sx for _ in range(sz)]
    dq: deque[Tuple[int, int]] = deque()
    for z in range(sz):
        for x in range(sx):
            if ext[z][x]:
                dist[z][x] = 0
                dq.append((x, z))
    while dq:
        cx, cz = dq.popleft()
        d0 = dist[cz][cx]
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            nx, nz = cx + dx, cz + dz
            if 0 <= nx < sx and 0 <= nz < sz and dist[nz][nx] == -1:
                dist[nz][nx] = d0 + 1
                dq.append((nx, nz))

    # Interior cavity = cells at dist >= 2 with roof/ceiling overhead
    interior_cells: List[Tuple[int, int]] = []
    for z in range(2, sz - 2):
        for x in range(2, sx - 2):
            if dist[z][x] >= 2:
                if any(reg.get(x, yy, z) != "air" for yy in range(floor_y + room_height, sy)):
                    interior_cells.append((x, z))

    if len(interior_cells) < 12:
        return {"furnished": False, "interior_cells": len(interior_cells), "floor_y": floor_y}

    # Keep only the largest connected interior component
    cell_set_all = set(interior_cells)
    best_comp: List[Tuple[int, int]] = []
    seen_c: set[Tuple[int, int]] = set()
    for start in interior_cells:
        if start in seen_c:
            continue
        comp: List[Tuple[int, int]] = []
        cq: deque[Tuple[int, int]] = deque([start])
        seen_c.add(start)
        while cq:
            px, pz = cq.popleft()
            comp.append((px, pz))
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (px + dx, pz + dz)
                if nb in cell_set_all and nb not in seen_c:
                    seen_c.add(nb)
                    cq.append(nb)
        if len(comp) > len(best_comp):
            best_comp = comp

    interior_cells = best_comp
    cell_set = set(interior_cells)
    min_x = min(p[0] for p in interior_cells)
    max_x = max(p[0] for p in interior_cells)
    min_z = min(p[1] for p in interior_cells)
    max_z = max(p[1] for p in interior_cells)
    icx = int(round(sum(p[0] for p in interior_cells) / len(interior_cells)))
    icz = int(round(sum(p[1] for p in interior_cells) / len(interior_cells)))
    if (icx, icz) not in cell_set:
        icx, icz = min(interior_cells, key=lambda p: (p[0] - icx) ** 2 + (p[1] - icz) ** 2)

    ceil_y = min(sy - 2, floor_y + room_height + 1)

    # 3. Hollow interior room cleanly & install parquet floor + timber ceiling!
    for x, z in interior_cells:
        # Solid support under floor down to y=0
        for by in range(0, floor_y):
            if reg.get(x, by, z) == "air":
                reg.set(x, by, z, "cobblestone")
        # Parquet wood floor
        if (x + z) % 2 == 0:
            reg.set(x, floor_y, z, f"{wood}_planks")
        else:
            reg.set(x, floor_y, z, "stripped_birch_log" if wood == "cherry" else f"stripped_{wood}_log", axis="x")
        # Hollow clear headroom (`floor_y + 1 .. floor_y + room_height`)
        for cy in range(floor_y + 1, min(sy - 1, floor_y + room_height + 1)):
            reg.set(x, cy, z, "air")
        # Solid timber ceiling slab/planks at `ceil_y` if air
        if reg.get(x, ceil_y, z) == "air":
            reg.set(x, ceil_y, z, "spruce_planks" if wood != "spruce" else "oak_planks")

    # Replace any solid-core wall blocks adjacent to windows with warm birch/plaster interior paneling
    # and ensure exterior windows actually let light INTO the interior!
    for x, z in interior_cells:
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            wx, wz = x + dx, z + dz
            if (wx, wz) in cell_set:
                continue
            # If there is a glass pane 1 block further out, open the backing wall behind the glass!
            gx, gz = wx + dx, wz + dz
            if 0 <= gx < sx and 0 <= gz < sz:
                for wy in range(floor_y + 1, min(sy - 1, floor_y + room_height)):
                    if "glass" in reg.get(gx, wy, gz) and reg.get(wx, wy, wz) not in ("air",):
                        if "glass" not in reg.get(wx, wy, wz):
                            reg.set(wx, wy, wz, "air")

    # 4. Carve welcoming doorway + porch entry steps on `door_side`!
    door_pos = None
    dx_out, dz_out = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}[door_side]
    # Find boundary interior cell closest to center along `door_side`
    candidates = []
    for x, z in interior_cells:
        nx, nz = x + dx_out, z + dz_out
        if (nx, nz) not in cell_set:
            score = (abs(x - icx) if dz_out != 0 else abs(z - icz))
            # Prefer outermost face on that side
            face_val = z * dz_out + x * dx_out
            candidates.append((-face_val, score, x, z))
    if candidates:
        candidates.sort()
        _, _, ix, iz = candidates[0]
        # Walk outward from (ix, iz) until we hit exterior air, carving 2-tall doorway + door + steps
        cx_d, cz_d = ix + dx_out, iz + dz_out
        door_placed = False
        for step in range(1, 5):
            if not (0 <= cx_d < sx and 0 <= cz_d < sz):
                break
            if ext[cz_d][cx_d]:
                # Add stone/wood porch stairs down from `floor_y` to `y = 0`!
                stair_facing = {"north": "south", "south": "north", "west": "east", "east": "west"}[door_side]
                for sy_st in range(floor_y, 0, -1):
                    px_s = cx_d + dx_out * (floor_y - sy_st)
                    pz_s = cz_d + dz_out * (floor_y - sy_st)
                    if 0 <= px_s < sx and 0 <= pz_s < sz:
                        reg.set(px_s, sy_st, pz_s, f"{wood}_stairs", facing=stair_facing, half="bottom")
                        for fy in range(0, sy_st):
                            reg.set(px_s, fy, pz_s, "stone_bricks")
                        reg.set(px_s, sy_st + 1, pz_s, "air")
                        reg.set(px_s, sy_st + 2, pz_s, "air")
                break
            # Floor threshold
            reg.set(cx_d, floor_y, cz_d, f"{wood}_planks")
            if not door_placed:
                reg.set_door(cx_d, floor_y + 1, cz_d, f"{wood}_door", facing=door_side, hinge="left")
                door_placed = True
                door_pos = (cx_d, floor_y + 1, cz_d)
                # Ensure unobstructed headroom immediately inside AND outside the doorway
                for sgn_io in (-1, 1):
                    qx, qz = cx_d + dx_out * sgn_io, cz_d + dz_out * sgn_io
                    if 0 <= qx < sx and 0 <= qz < sz:
                        reg.set(qx, floor_y + 1, qz, "air")
                        reg.set(qx, floor_y + 2, qz, "air")
                # Warm hanging porch lantern suspended cleanly from a solid timber bracket above doorway
                lx, lz = cx_d + dx_out, cz_d + dz_out
                if 0 <= lx < sx and 0 <= lz < sz and floor_y + 4 < sy:
                    reg.set(cx_d, floor_y + 3, cz_d, f"{wood}_planks")
                    reg.set(lx, floor_y + 4, lz, f"{wood}_planks")
                    reg.set(lx, floor_y + 3, lz, "lantern", hanging="true")
            else:
                reg.set(cx_d, floor_y + 1, cz_d, "air")
                reg.set(cx_d, floor_y + 2, cz_d, "air")
            cx_d += dx_out
            cz_d += dz_out

    # 5. Woven pastel rug + Furniture!
    for x, z in interior_cells:
        if abs(x - icx) <= 2 and abs(z - icz) <= 2:
            on_rim = abs(x - icx) == 2 or abs(z - icz) == 2
            reg.set_if_air(x, floor_y + 1, z, "white_carpet" if on_rim else f"{accent_color}_carpet")

    # Center dining / café table
    if all((icx + dx, icz + dz) in cell_set for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
        interiors.furnish_dining_table(reg, icx, floor_y + 1, icz, wood=wood, carpet="white_carpet")

    # Wall-hugging furniture: Bed nook, Bookshelves + Lectern study wall, Kitchenette!
    bed_placed = False
    for bx, bz in ((min_x + 1, min_z + 1), (max_x - 2, min_z + 1), (min_x + 1, max_z - 2), (max_x - 2, max_z - 2)):
        if all((bx + dx, bz + dz) in cell_set for dx in (0, 1) for dz in (0, 1)):
            if abs(bx - icx) >= 2 or abs(bz - icz) >= 2:
                interiors.furnish_bed_nook(reg, bx, floor_y + 1, bz, facing="south", color=accent_color, wood=wood, double_bed=True)
                bed_placed = True
                break

    # Study wall (bookshelves + crafting/lectern + potted flower)
    study_placed = False
    for zz in (min_z, max_z):
        for sx_b in range(min_x, max_x - 2):
            if all((sx_b + i, zz) in cell_set for i in range(3)):
                if all(reg.get(sx_b + i, floor_y + 1, zz) in ("air", "white_carpet", f"{accent_color}_carpet") for i in range(3)):
                    interiors.furnish_study_wall(
                        reg, sx_b, floor_y + 1, zz,
                        along_axis="x", facing_room=("south" if zz == min_z else "north"), length=3,
                    )
                    study_placed = True
                    break
        if study_placed:
            break

    # Kitchenette counter along an X-wall (4 blocks long)
    kitchen_placed = False
    for xx in (min_x, max_x):
        for sz_k in range(min_z, max_z - 3):
            if all((xx, sz_k + i) in cell_set for i in range(4)):
                if all(reg.get(xx, floor_y + 1, sz_k + i) in ("air", "white_carpet", f"{accent_color}_carpet") for i in range(4)):
                    interiors.furnish_kitchenette(
                        reg, xx, floor_y + 1, sz_k,
                        along_axis="z", wall_side=("west" if xx == min_x else "east"),
                    )
                    kitchen_placed = True
                    break
        if kitchen_placed:
            break

    # Hang warm chandelier from ceiling above `(icx, icz)` + corner glow lanterns!
    interiors.hang_chandelier(reg, icx, ceil_y, icz, wood=wood)
    for cx_l, cz_l in ((min_x + 1, min_z + 1), (max_x - 1, max_z - 1)):
        if (cx_l, cz_l) in cell_set and reg.get(cx_l, ceil_y - 1, cz_l) == "air":
            reg.set(cx_l, ceil_y - 1, cz_l, "lantern", hanging="true")

    return {
        "furnished": True,
        "floor_y": floor_y,
        "ceil_y": ceil_y,
        "interior_cells": len(interior_cells),
        "bounds": [min_x, min_z, max_x, max_z],
        "door_pos": list(door_pos) if door_pos else None,
        "bed_placed": bed_placed,
        "study_placed": study_placed,
        "kitchen_placed": kitchen_placed,
    }


def stamp_asset_into_region(
    dst: SubRegion,
    asset: SubRegion,
    world_x: int,
    world_y: int,
    world_z: int,
    anchor: str = "center",
    sink: int = 0,
    ground_support: bool = True,
) -> Tuple[int, int, int]:
    """Copy a customized `asset` `SubRegion` into `dst` at `(world_x, world_y - sink, world_z)`
    using `'center'`, `'trunk'`, or `'origin'` anchoring. Returns `(ox, oy, oz)` origin placed.
    """
    if anchor == "trunk":
        ax, ay, az = find_trunk_anchor(asset)
    elif anchor == "center":
        ax, ay, az = asset.sx // 2, 0, asset.sz // 2
    else:
        ax, ay, az = 0, 0, 0

    ox = int(round(world_x)) - ax
    oy = int(round(world_y)) - ay - int(sink)
    oz = int(round(world_z)) - az

    sx, sy, sz = asset.sx, asset.sy, asset.sz
    grid = asset.grid
    pal = asset.palette

    pal_map = [0] * len(pal)
    for i, (nm, pr_t) in enumerate(pal):
        if i != 0:
            pal_map[i] = dst.pid((nm, dict(pr_t)), _mark_explicit=True)

    for y in range(sy):
        wy = oy + y
        if not (0 <= wy < dst.sy):
            continue
        for z in range(sz):
            wz = oz + z
            if not (0 <= wz < dst.sz):
                continue
            for x in range(sx):
                wx = ox + x
                if not (0 <= wx < dst.sx):
                    continue
                v = grid[(y * sz + z) * sx + x]
                if v != 0:
                    dst.set(wx, wy, wz, pal_map[v])

    return ox, oy, oz

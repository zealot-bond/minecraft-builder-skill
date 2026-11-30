"""Port of `sakura-ryoko/litematica` `SchematicVerifier` + Physical Support, Fluid,
Multi-Block, Stair/Joinery, Lighting, Player-Headroom & Anti-Slop Craft Verifier (`litkit.verifier`).

Catches BOTH physical defects (floating blocks, half-doors, unsupported torches/lanterns,
leaking fluids) AND lazy AI "slop" patterns (single-block concrete monocultures, 1-block
paper-thin ground sheets, flat concrete shoebox houses, and 1x1 stick-lollipop trees).
"""

from __future__ import annotations

from collections import Counter, deque
from typing import Any, Dict, List, Optional, Tuple

from .registry import (
    AIR_NAMES,
    DIR_DELTA,
    DOUBLE_PLANTS,
    FLUID_NAMES,
    GROUNDED_PLANTS,
    HANGING_ONLY,
    LANTERN_IDS,
    OPPOSITE_DIR,
    SOIL_BLOCKS,
    block_light_emission,
    format_blockstate,
    has_sturdy_bottom,
    has_sturdy_top,
    is_banner,
    is_bed,
    is_carpet,
    is_door,
    is_full_solid,
    is_glass,
    is_leaves,
    is_passable,
    is_pressure_plate,
    is_sign,
    is_slab,
    is_stairs,
    is_trapdoor,
    is_wall,
    short_name,
)
from .schematic import LitematicaProject, SubRegion

N6 = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
_CW_DIR = {"north": "east", "east": "south", "south": "west", "west": "north"}
_CCW_DIR = {"north": "west", "west": "south", "south": "east", "east": "north"}
_HOUSE_KEYWORDS = ("house", "cottage", "manor", "villa", "cabin", "inn", "tavern", "bakery", "patisserie", "shop")


def diff_schematics(
    expected: LitematicaProject | SubRegion,
    actual: LitematicaProject | SubRegion,
    y_range: Optional[Tuple[int, int]] = None,
    max_samples: int = 25,
) -> Dict[str, Any]:
    """Exact port of `SchematicVerifier.checkBlockStates` (`SchematicVerifier.java:703-789`)."""
    exp_r = expected.flatten() if isinstance(expected, LitematicaProject) else expected
    act_r = actual.flatten() if isinstance(actual, LitematicaProject) else actual

    sx = max(exp_r.sx, act_r.sx)
    sy = max(exp_r.sy, act_r.sy)
    sz = max(exp_r.sz, act_r.sz)
    y0 = max(0, y_range[0]) if y_range else 0
    y1 = min(sy - 1, y_range[1]) if y_range else (sy - 1)

    counts = Counter({"CORRECT_STATE": 0, "MISSING": 0, "EXTRA": 0, "WRONG_BLOCK": 0, "WRONG_STATE": 0})
    pair_counts: Counter = Counter()
    samples: Dict[str, List[Dict[str, Any]]] = {"MISSING": [], "EXTRA": [], "WRONG_BLOCK": [], "WRONG_STATE": []}

    for y in range(y0, y1 + 1):
        for z in range(sz):
            for x in range(sx):
                e_nm, e_pr = exp_r.get_state(x, y, z)
                a_nm, a_pr = act_r.get_state(x, y, z)
                e_air = short_name(e_nm) in AIR_NAMES
                a_air = short_name(a_nm) in AIR_NAMES

                if e_air and a_air:
                    continue
                if e_nm == a_nm and e_pr == a_pr:
                    counts["CORRECT_STATE"] += 1
                    continue

                if not e_air and a_air:
                    cat = "MISSING"
                elif e_air and not a_air:
                    cat = "EXTRA"
                elif e_nm != a_nm:
                    cat = "WRONG_BLOCK"
                else:
                    cat = "WRONG_STATE"

                counts[cat] += 1
                e_str = format_blockstate(e_nm, e_pr)
                a_str = format_blockstate(a_nm, a_pr)
                pair_counts[(cat, e_str, a_str)] += 1
                if len(samples[cat]) < max_samples:
                    samples[cat].append({"pos": [x, y, z], "expected": e_str, "found": a_str})

    top_mismatches = [
        {"type": cat, "expected": e_s, "found": a_s, "count": cnt}
        for (cat, e_s, a_s), cnt in pair_counts.most_common(30)
    ]
    total_errors = counts["MISSING"] + counts["EXTRA"] + counts["WRONG_BLOCK"] + counts["WRONG_STATE"]
    return {"ok": total_errors == 0, "counts": dict(counts), "top_mismatches": top_mismatches, "samples": samples}


def _is_fluid_retainer(s: str, pr: Dict[str, str]) -> bool:
    if s in FLUID_NAMES or is_full_solid(s, pr) or is_glass(s):
        return True
    if is_stairs(s) or is_slab(s) or is_wall(s) or is_trapdoor(s):
        return True
    if pr.get("waterlogged") == "true":
        return True
    return False


def _is_wood_trunk(s: str) -> bool:
    return s.endswith(("_log", "_wood", "_stem", "_hyphae"))


def compute_light_grid(reg: SubRegion) -> bytearray:
    """3D BFS block-light propagation (`0..15`) across `reg`."""
    sx, sy, sz = reg.sx, reg.sy, reg.sz
    vol = sx * sy * sz
    light = bytearray(vol)
    q: deque[Tuple[int, int, int, int]] = deque()

    pal_emit = [block_light_emission(nm, dict(pr_t)) for nm, pr_t in reg.palette]
    pal_opaque = [is_full_solid(nm, dict(pr_t)) and not is_glass(nm) for nm, pr_t in reg.palette]
    grid = reg.grid

    for y in range(sy):
        y_off = y * sz * sx
        for z in range(sz):
            z_off = y_off + z * sx
            for x in range(sx):
                i = z_off + x
                em = pal_emit[grid[i]]
                if em > 0:
                    light[i] = em
                    if em > 1:
                        q.append((x, y, z, em))

    while q:
        x, y, z, lv = q.popleft()
        nlv = lv - 1
        if nlv <= 0:
            continue
        for dx, dy, dz in N6:
            nx, ny, nz = x + dx, y + dy, z + dz
            if 0 <= nx < sx and 0 <= ny < sy and 0 <= nz < sz:
                ni = (ny * sz + nz) * sx + nx
                if not pal_opaque[grid[ni]] and light[ni] < nlv:
                    light[ni] = nlv
                    if nlv > 1:
                        q.append((nx, ny, nz, nlv))

    return light


def verify_schematic(
    target: LitematicaProject | SubRegion,
    allow_floating: bool = False,
    check_craft: bool = True,
    max_samples_per_rule: int = 20,
) -> Dict[str, Any]:
    """Comprehensive Litematica + Minecraft 26.3 structural, blockstate, fluid,
    player-ergonomics, and anti-slop architectural craft verifier.
    """
    proj = target if isinstance(target, LitematicaProject) else None
    reg = target.flatten() if isinstance(target, LitematicaProject) else target
    sx, sy, sz = reg.sx, reg.sy, reg.sz
    grid = reg.grid
    pal = reg.palette

    issues: Dict[str, List[Dict[str, Any]]] = {}
    issue_counts: Counter = Counter()
    warnings: Dict[str, List[Dict[str, Any]]] = {}
    warn_counts: Counter = Counter()

    def flag(rule: str, x: int, y: int, z: int, msg: str, severity: str = "error") -> None:
        if severity == "error":
            issue_counts[rule] += 1
            bucket = issues.setdefault(rule, [])
        else:
            warn_counts[rule] += 1
            bucket = warnings.setdefault(rule, [])
        if len(bucket) < max_samples_per_rule:
            bucket.append({"pos": [x, y, z], "detail": msg})

    # Precompute voxel mask belonging to intentional aerial `sky_object=True` sub-regions
    sky_mask = bytearray(sx * sy * sz)
    if proj is not None:
        (min_x, min_y, min_z), _ = proj.enclosing_bounds()
        for rname, sub in proj.regions.items():
            if not sub.palette or sub.palette[0][0] != "minecraft:air":
                flag("palette.air0", 0, 0, 0, f"SubRegion {rname!r} palette[0] is not minecraft:air")
            if proj.data_version >= 5000:
                for (bx, by, bz), te in sub.tile_entities.items():
                    if te.get("id") == "minecraft:bed":
                        flag("tile_entity.mc26_3_bed", bx, by, bz, "minecraft:bed is no longer a TileEntity in MC 26.3+")
            # Anti-slop house sub-region roof check
            if check_craft and any(tok in rname.lower() for tok in _HOUSE_KEYWORDS) and sub.non_air_blocks >= 80:
                upper_stairs = 0
                for hy in range(sub.sy // 2, sub.sy):
                    for hz in range(sub.sz):
                        for hx in range(sub.sx):
                            hv = sub.grid[(hy * sub.sz + hz) * sub.sx + hx]
                            if hv != 0 and is_stairs(sub.palette[hv][0]):
                                upper_stairs += 1
                if upper_stairs < 8:
                    flag(
                        "craft.flat_shoebox_house",
                        sub.position[0], sub.position[1], sub.position[2],
                        f"House SubRegion {rname!r} has flat concrete/plank cube roof ({upper_stairs} roof stairs). Use pitched roofs (`arch.gable_roof` / `hip_roof`), overhangs, and furnished rooms!",
                    )
        for r_real in proj.realized_regions():
            rlow = r_real.name.lower()
            is_sky_named = (
                (rlow.startswith("sky_") or any(k in rlow for k in ("cloud", "plane", "airship", "hot_air_balloon", "balloon_sky")))
                and "launchpad" not in rlow
                and "pad" not in rlow
            )
            if not (r_real.sky_object or is_sky_named):
                continue
            ox, oy, oz = r_real.position[0] - min_x, r_real.position[1] - min_y, r_real.position[2] - min_z
            for ry in range(r_real.sy):
                for rz in range(r_real.sz):
                    for rx in range(r_real.sx):
                        if r_real.grid[(ry * r_real.sz + rz) * r_real.sx + rx] != 0:
                            wx, wy, wz = ox + rx, oy + ry, oz + rz
                            if 0 <= wx < sx and 0 <= wy < sy and 0 <= wz < sz:
                                sky_mask[(wy * sz + wz) * sx + wx] = 1
    else:
        if not reg.palette or reg.palette[0][0] != "minecraft:air":
            flag("palette.air0", 0, 0, 0, "palette[0] is not minecraft:air")

    # 2. Per-voxel physical support, multi-block integrity & fluid containment
    non_air = 0
    door_count = 0
    walkable_spots = 0
    unlit_walkable = 0
    block_hist: Counter = Counter()
    col_non_sky_count = [[0] * sx for _ in range(sz)]
    col_top_block = [[""] * sx for _ in range(sz)]
    light_grid = compute_light_grid(reg)

    for y in range(sy):
        for z in range(sz):
            for x in range(sx):
                flat_i = (y * sz + z) * sx + x
                vid = grid[flat_i]
                if vid == 0:
                    continue
                non_air += 1
                nm, pr_t = pal[vid]
                s = short_name(nm)
                pr = dict(pr_t)
                block_hist[s] += 1

                if not sky_mask[flat_i]:
                    col_non_sky_count[z][x] += 1
                    if not is_leaves(s) and s not in GROUNDED_PLANTS:
                        col_top_block[z][x] = s

                if is_leaves(s) and pr.get("persistent") != "true":
                    flag("leaves.non_persistent", x, y, z, f"{s} missing persistent=true (will decay)")

                if is_door(s):
                    half = pr.get("half", "lower")
                    if half == "lower":
                        door_count += 1
                        up_nm, up_pr = reg.get_state(x, y + 1, z)
                        if short_name(up_nm) != s or up_pr.get("half") != "upper":
                            flag("multiblock.door_half", x, y, z, f"{s}[half=lower] missing matching upper half at y+1")
                        dn_nm, dn_pr = reg.get_state(x, y - 1, z)
                        if y == 0 or not has_sturdy_top(dn_nm, dn_pr):
                            flag("support.door", x, y, z, f"{s} lacks sturdy support at y-1 ({short_name(dn_nm)})")
                        facing = pr.get("facing", "north")
                        fdx, _, fdz = DIR_DELTA[facing]
                        f1_ok = is_passable(*reg.get_state(x + fdx, y, z + fdz)) and is_passable(*reg.get_state(x + fdx, y + 1, z + fdz))
                        f2_ok = is_passable(*reg.get_state(x - fdx, y, z - fdz)) and is_passable(*reg.get_state(x - fdx, y + 1, z - fdz))
                        if not (f1_ok and f2_ok):
                            flag("playability.blocked_door", x, y, z, f"{s} obstructed on front or back side", severity="warning")
                    else:
                        dn_nm, dn_pr = reg.get_state(x, y - 1, z)
                        if short_name(dn_nm) != s or dn_pr.get("half") != "lower":
                            flag("multiblock.door_half", x, y, z, f"{s}[half=upper] missing matching lower half at y-1")

                elif is_bed(s):
                    part = pr.get("part", "foot")
                    facing = pr.get("facing", "north")
                    dx, _, dz = DIR_DELTA[facing]
                    if part == "foot":
                        h_nm, h_pr = reg.get_state(x + dx, y, z + dz)
                        if short_name(h_nm) != s or h_pr.get("part") != "head":
                            flag("multiblock.bed_half", x, y, z, f"{s}[part=foot] missing head at {(x+dx, y, z+dz)}")
                    else:
                        f_nm, f_pr = reg.get_state(x - dx, y, z - dz)
                        if short_name(f_nm) != s or f_pr.get("part") != "foot":
                            flag("multiblock.bed_half", x, y, z, f"{s}[part=head] missing foot at {(x-dx, y, z-dz)}")

                elif s in DOUBLE_PLANTS:
                    if pr.get("half") == "lower":
                        up_nm, up_pr = reg.get_state(x, y + 1, z)
                        if short_name(up_nm) != s or up_pr.get("half") != "upper":
                            flag("multiblock.double_plant", x, y, z, f"{s}[half=lower] missing upper half")
                        dn_s = reg.get(x, y - 1, z)
                        if dn_s not in SOIL_BLOCKS:
                            flag("support.plant", x, y, z, f"{s} placed on {dn_s} instead of soil")
                    else:
                        dn_nm, dn_pr = reg.get_state(x, y - 1, z)
                        if short_name(dn_nm) != s or dn_pr.get("half") != "lower":
                            flag("multiblock.double_plant", x, y, z, f"{s}[half=upper] missing lower half")

                elif "chest" in s and pr.get("type") in ("left", "right"):
                    facing = pr.get("facing", "north")
                    p_dir = _CW_DIR[facing] if pr["type"] == "left" else _CCW_DIR[facing]
                    pdx, _, pdz = DIR_DELTA[p_dir]
                    nb_nm, nb_pr = reg.get_state(x + pdx, y, z + pdz)
                    expected_t = "right" if pr["type"] == "left" else "left"
                    if short_name(nb_nm) != s or nb_pr.get("type") != expected_t or nb_pr.get("facing") != facing:
                        flag("multiblock.double_chest", x, y, z, f"{s}[type={pr['type']}] missing {expected_t} partner")

                elif s in LANTERN_IDS:
                    if pr.get("hanging") == "true":
                        up_nm, up_pr = reg.get_state(x, y + 1, z)
                        if not has_sturdy_bottom(up_nm, up_pr):
                            flag("support.hanging_lantern", x, y, z, f"Hanging {s} unsupported under {short_name(up_nm)}")
                    else:
                        dn_nm, dn_pr = reg.get_state(x, y - 1, z)
                        if y > 0 and not has_sturdy_top(dn_nm, dn_pr):
                            flag("support.floor_lantern", x, y, z, f"Floor {s} unsupported on {short_name(dn_nm)}")

                elif s in HANGING_ONLY:
                    up_nm, up_pr = reg.get_state(x + 0, y + 1, z)
                    if short_name(up_nm) not in HANGING_ONLY and not has_sturdy_bottom(up_nm, up_pr):
                        flag("support.hanging_flora", x, y, z, f"{s} hanging from air/{short_name(up_nm)}")

                elif s in ("wall_torch", "soul_wall_torch", "redstone_wall_torch", "ladder") or s.endswith(("_wall_sign", "_wall_banner")):
                    facing = pr.get("facing", "north")
                    back_dir = OPPOSITE_DIR.get(facing, "south")
                    bdx, _, bdz = DIR_DELTA[back_dir]
                    bk_nm, bk_pr = reg.get_state(x + bdx, y, z + bdz)
                    if not is_full_solid(bk_nm, bk_pr) and not short_name(bk_nm).endswith(("_log", "_wood", "_stem", "_hyphae", "_planks")):
                        flag("support.wall_mounted", x, y, z, f"{s}[facing={facing}] lacks solid wall at {(x+bdx, y, z+bdz)} ({short_name(bk_nm)})")

                elif s in ("torch", "soul_torch", "redstone_torch") or is_carpet(s) or is_pressure_plate(s) or (
                    (is_sign(s) or is_banner(s)) and "wall" not in s and "hanging" not in s
                ):
                    if y > 0:
                        dn_nm, dn_pr = reg.get_state(x, y - 1, z)
                        if is_carpet(s):
                            if short_name(dn_nm) in AIR_NAMES:
                                flag("support.carpet", x, y, z, f"{s} floating over air")
                        elif not has_sturdy_top(dn_nm, dn_pr):
                            flag("support.floor_prop", x, y, z, f"{s} lacks sturdy top at y-1 ({short_name(dn_nm)})")

                elif s in GROUNDED_PLANTS and s not in DOUBLE_PLANTS:
                    if y > 0:
                        dn_s = reg.get(x, y - 1, z)
                        if s == "lily_pad":
                            if dn_s not in ("water", "ice", "frosted_ice"):
                                flag("support.lily_pad", x, y, z, f"lily_pad must rest on water/ice (found {dn_s})")
                        elif s in ("kelp", "kelp_plant", "seagrass", "sea_pickle"):
                            if dn_s in AIR_NAMES:
                                flag("support.aquatic", x, y, z, f"{s} unsupported over air")
                        elif s in ("bamboo", "sugar_cane"):
                            if dn_s not in SOIL_BLOCKS and dn_s != s:
                                flag("support.reed", x, y, z, f"{s} unsupported on {dn_s}")
                        elif dn_s not in SOIL_BLOCKS and not is_full_solid(dn_s):
                            flag("support.plant", x, y, z, f"{s} unsupported on {dn_s}")

                elif s in FLUID_NAMES:
                    if y == 0:
                        flag("fluid.leak_bottom", x, y, z, f"{s} at y=0 has no floor containment")
                    else:
                        dn_nm, dn_pr = reg.get_state(x, y - 1, z)
                        if not _is_fluid_retainer(short_name(dn_nm), dn_pr):
                            flag("fluid.leak_bottom", x, y, z, f"{s} leaks downward into {short_name(dn_nm)}")
                    for dx, _, dz in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)):
                        nx, nz = x + dx, z + dz
                        if not (0 <= nx < sx and 0 <= nz < sz):
                            flag("fluid.leak_boundary", x, y, z, f"{s} touches open schematic boundary")
                            break
                        nb_nm, nb_pr = reg.get_state(nx, y, nz)
                        if not _is_fluid_retainer(short_name(nb_nm), nb_pr):
                            flag("fluid.leak_side", x, y, z, f"{s} leaks sideways into {short_name(nb_nm)} at {(nx, y, nz)}")
                            break

                if y + 2 < sy and has_sturdy_top(nm, pr) and not is_leaves(s) and not sky_mask[flat_i]:
                    p1 = is_passable(*reg.get_state(x, y + 1, z))
                    p2 = is_passable(*reg.get_state(x, y + 2, z))
                    if p1 and p2:
                        walkable_spots += 1
                        if light_grid[((y + 1) * sz + z) * sx + x] == 0:
                            unlit_walkable += 1

    # 3. Anti-Slop Architectural Craft Checks (prevents 1-block concrete parking lots & stick-lollipop trees!)
    if check_craft and non_air >= 500:
        # 3a. Single-block monoculture check
        top_blk, top_cnt = block_hist.most_common(1)[0]
        top_ratio = top_cnt / float(non_air)
        if top_ratio > 0.48 and not is_leaves(top_blk):
            flag(
                "craft.monoculture_slop",
                0, 0, 0,
                f"Single block {top_blk!r} makes up {top_ratio:.1%} of the entire build! Use rich multi-block `arch.mix(...)` & `arch.gradient(...)` palettes instead of flat concrete/stone fills.",
            )

        # 3b. Exposed top-surface monoculture & 1-block paper-thin pancake ground check on plots >= 24x24
        if sx >= 24 and sz >= 24:
            active_cols = 0
            thin_1blk_cols = 0
            surf_hist: Counter = Counter()
            for z in range(sz):
                for x in range(sx):
                    c_cnt = col_non_sky_count[z][x]
                    if c_cnt > 0:
                        active_cols += 1
                        if c_cnt == 1:
                            thin_1blk_cols += 1
                        if col_top_block[z][x]:
                            surf_hist[col_top_block[z][x]] += 1
            if active_cols >= 400 and (thin_1blk_cols / float(active_cols)) > 0.55:
                flag(
                    "craft.paper_thin_ground",
                    0, 0, 0,
                    f"{thin_1blk_cols}/{active_cols} columns are a 1-block-thick flat pancake! Build a proper 4-6 block layered foundation (`landscaping.sculpt_foundation_pad`).",
                )
            if surf_hist and active_cols >= 400:
                s_blk, s_cnt = surf_hist.most_common(1)[0]
                s_ratio = s_cnt / float(active_cols)
                limit_ratio = 0.78 if s_blk in ("grass_block", "moss_block") else 0.55
                if s_ratio > limit_ratio:
                    flag(
                        "craft.monoculture_surface",
                        0, 0, 0,
                        f"Surface monoculture: {s_blk!r} covers {s_ratio:.1%} of exposed columns! Mix turf/plaza textures (`moss_block`, `grass_block`, `calcite`, `stone_bricks`, etc.).",
                    )

        # 3c. Lollipop 1x1 stick-tree detector (grounded trunks resting directly on soil!)
        for z in range(1, sz - 1):
            for x in range(1, sx - 1):
                for y in range(1, sy - 5):
                    s0 = reg.get(x, y, z)
                    if not _is_wood_trunk(s0):
                        continue
                    below_s = reg.get(x, y - 1, z)
                    if below_s not in SOIL_BLOCKS:
                        continue  # ignore upper canopy branches 15+ blocks in the air!
                    # Check if 4+ vertical logs go straight up with ZERO lateral root/limb logs!
                    straight_h = 0
                    lateral_wood = 0
                    has_leaf_cap = False
                    cy = y
                    while cy < sy and _is_wood_trunk(reg.get(x, cy, z)):
                        straight_h += 1
                        for dx, _, dz in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)):
                            nb = reg.get(x + dx, cy, z + dz)
                            if _is_wood_trunk(nb):
                                lateral_wood += 1
                            elif is_leaves(nb):
                                has_leaf_cap = True
                        cy += 1
                    if cy < sy and is_leaves(reg.get(x, cy, z)):
                        has_leaf_cap = True
                    if straight_h >= 4 and has_leaf_cap and lateral_wood == 0:
                        flag(
                            "craft.lollipop_stick_tree",
                            x, y, z,
                            f"1x1 straight stick-lollipop tree ({straight_h} logs tall, 0 flared roots or limbs). Use `landscaping.organic_tree(...)` with flared roots and curved branches!",
                        )

    # 4. Floating Cluster Detection (strict on non-`sky_object` voxels!)
    if not allow_floating and non_air > 0:
        base_y = None
        for y in range(sy):
            y_off = y * sz * sx
            if any(grid[y_off + i] != 0 and not sky_mask[y_off + i] for i in range(sx * sz)):
                base_y = y
                break

        if base_y is not None:
            visited = bytearray(sx * sy * sz)
            q_bfs: deque[Tuple[int, int, int]] = deque()
            y0_off = base_y * sz * sx
            for z in range(sz):
                for x in range(sx):
                    idx0 = y0_off + z * sx + x
                    if grid[idx0] != 0 and not sky_mask[idx0]:
                        visited[idx0] = 1
                        q_bfs.append((x, base_y, z))

            while q_bfs:
                cx, cy, cz = q_bfs.popleft()
                for dy in (-1, 0, 1):
                    ny = cy + dy
                    if not (0 <= ny < sy):
                        continue
                    for dz in (-1, 0, 1):
                        nz = cz + dz
                        if not (0 <= nz < sz):
                            continue
                        for dx in (-1, 0, 1):
                            nx = cx + dx
                            if not (0 <= nx < sx):
                                continue
                            ni = (ny * sz + nz) * sx + nx
                            if grid[ni] != 0 and not sky_mask[ni] and not visited[ni]:
                                visited[ni] = 1
                                q_bfs.append((nx, ny, nz))

            for y in range(sy):
                for z in range(sz):
                    for x in range(sx):
                        si = (y * sz + z) * sx + x
                        if grid[si] != 0 and not sky_mask[si] and not visited[si]:
                            comp: List[Tuple[int, int, int]] = []
                            cq: deque[Tuple[int, int, int]] = deque([(x, y, z)])
                            visited[si] = 1
                            while cq:
                                ux, uy, uz = cq.popleft()
                                comp.append((ux, uy, uz))
                                for dx, dy, dz in N6:
                                    vx, vy, vz = ux + dx, uy + dy, uz + dz
                                    if 0 <= vx < sx and 0 <= vy < sy and 0 <= vz < sz:
                                        vi = (vy * sz + vz) * sx + vx
                                        if grid[vi] != 0 and not sky_mask[vi] and not visited[vi]:
                                            visited[vi] = 1
                                            cq.append((vx, vy, vz))
                            bx, by, bz = comp[0]
                            flag("structure.floating_cluster", bx, by, bz, f"Disconnected floating cluster of {len(comp)} blocks starting with {reg.get(bx, by, bz)}")

    total_errors = sum(issue_counts.values())
    total_warnings = sum(warn_counts.values())
    lit_ratio = round(1.0 - (unlit_walkable / max(1, walkable_spots)), 3) if walkable_spots else 1.0

    return {
        "ok": total_errors == 0,
        "error_count": total_errors,
        "warning_count": total_warnings,
        "error_summary": dict(issue_counts),
        "warning_summary": dict(warn_counts),
        "errors": issues,
        "warnings": warnings,
        "metrics": {
            "size": [sx, sy, sz],
            "non_air_blocks": non_air,
            "palette_states": len(pal),
            "tile_entities": len(reg.tile_entities),
            "entities": len(reg.entities),
            "doors": door_count,
            "walkable_columns": walkable_spots,
            "lit_walkable_ratio": lit_ratio,
        },
    }

#!/usr/bin/env python3
"""Pro-Studio 100x100 Pink Blossom Spawn (`examples/04-pink-blossom-spawn-100x100/build.py`).

Built with `litkit` v3.2 following real commercial studio craft principles:
- 60% clean natural Minecraft greenery (`grass_block` + smooth `fbm2d` `moss_block` meadows,
  clustered `short_grass`/`fern`/`azalea` + lush green oak/azalea trees)
- 25% warm/dark architectural contrast (stone-brick/andesite/cobblestone/gravel paths,
  dark spruce/oak timber framing, warm cream/mushroom plaster)
- 15% signature cherry blossom & pastel accents (towering 22-47 block cherry trees with swings,
  custom rose-shingle roofs, pink_petals flowerbeds, warm lanterns, hot-air balloon & flying plane)
- Zero TV-static random block noise, zero monochrome pink ground, zero falling concrete_powder!
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, Set, Tuple

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from litkit import (  # noqa: E402
    LitematicaProject,
    SubRegion,
    assets,
    compute_material_list,
    landscaping,
    organics,
    skycraft,
    verify_schematic,
)

W, H, D = 100, 72, 100
GROUND_Y = 6


def _fbm_pick(options, scale=5.0, seed=101):
    def _sel(x: int, y: int, z: int, _sn: str = "") -> str:
        n = (organics.fbm2d(x + y * 0.7, z - y * 0.5, scale=scale, octaves=2, seed=seed) + 1.0) * 0.5
        idx = min(len(options) - 1, max(0, int(n * len(options))))
        return options[idx]
    return _sel


def _save_standalone(reg: SubRegion, out_path: str, name: str, sky_object: bool = False) -> None:
    p = LitematicaProject(name=name, author="minecraft-builder-skill v3.2")
    r = p.create_region(name, reg.sx, reg.sy, reg.sz, position=(0, 0, 0), sky_object=sky_object)
    assets.stamp_asset_into_region(r, reg, 0, 0, 0, anchor="origin")
    p.save_litematic(out_path)


def _place_as_subregion(
    proj: LitematicaProject,
    name: str,
    asset_reg: SubRegion,
    world_x: int,
    world_y: int,
    world_z: int,
    anchor: str = "center",
    sink: int = 0,
    sky_object: bool = False,
) -> Tuple[int, int, int, Set[Tuple[int, int]]]:
    """Attach a customized asset as its own named Litematica SubRegion so `--rig full`
    automatically shoots 2-angle close-up photos of it AND returns its `(x, z)` footprint!
    """
    if anchor == "trunk":
        ax, ay, az = assets.find_trunk_anchor(asset_reg)
    elif anchor == "center":
        ax, ay, az = asset_reg.sx // 2, 0, asset_reg.sz // 2
    else:
        ax, ay, az = 0, 0, 0

    ox = max(2, min(W - asset_reg.sx - 2, int(round(world_x)) - ax))
    oy = max(1, min(H - asset_reg.sy - 1, int(round(world_y)) - ay - int(sink)))
    oz = max(2, min(D - asset_reg.sz - 2, int(round(world_z)) - az))

    sub = proj.create_region(
        name, asset_reg.sx, asset_reg.sy, asset_reg.sz,
        position=(ox, oy, oz), sky_object=sky_object,
    )
    assets.stamp_asset_into_region(sub, asset_reg, 0, 0, 0, anchor="origin")

    footprint: Set[Tuple[int, int]] = set()
    for z in range(asset_reg.sz):
        for x in range(asset_reg.sx):
            if any(asset_reg.get(x, y, z) != "air" for y in range(min(5, asset_reg.sy))):
                footprint.add((ox + x, oz + z))
    return ox, oy, oz, footprint


def build_spawn(out_dir: str) -> Dict[str, object]:
    os.makedirs(out_dir, exist_ok=True)
    asset_out_dir = os.path.join(out_dir, "assets")
    os.makedirs(asset_out_dir, exist_ok=True)

    proj = LitematicaProject(
        name="Pink Blossom Spawn 100x100",
        author="minecraft-builder-skill v3.2",
        description="Pro-studio 100x100 pink blossom & lush greenery spawn with exact flat 10x10 join pad, 3 customized furnished houses, 7 huge studio trees with wooden swings, warm lighting, balloon launch pad + rising hot air balloon, flying plane & sunlit white clouds.",
    )

    # =========================================================================
    # 1. NATURAL LUSH FOUNDATION, PATHWAYS & EXACT FLAT 10x10 JOINING PLAZA
    # =========================================================================
    ground = proj.create_region("terrain_and_paths", W, 18, D, position=(0, 0, 0))
    landscaping.sculpt_foundation_pad(
        ground,
        surface_y=GROUND_Y,
        rim_top_block="stone_bricks",
        rim_slab="spruce_slab",
        corner_terraces=False,  # Mostly flat as requested!
    )

    reserved_xz: Set[Tuple[int, int]] = set()

    # Smooth wide natural stonework pathways connecting center (50,50) to all 4 quadrants
    paths = [
        # Main N-S and E-W Boulevards
        ([(50, 12), (50, 50), (50, 88)], 4.8),
        ([(12, 50), (50, 50), (88, 50)], 4.8),
        # Graceful curved scenic loop connecting all 3 houses + balloon launchpad
        ([(20, 34), (35, 39), (44, 46)], 3.8),  # NW Manor porch -> center
        ([(72, 24), (63, 35), (55, 45)], 3.8),  # NE Tea House porch -> center
        ([(33, 76), (40, 64), (46, 55)], 3.8),  # SW Villa porch -> center
        ([(68, 76), (60, 64), (54, 55)], 3.8),  # SE Launch Pad -> center
        # Scenic garden connectors
        ([(20, 34), (18, 42), (18, 50)], 3.2),
        ([(79, 34), (82, 42), (82, 50)], 3.2),
        ([(33, 76), (42, 80), (50, 80)], 3.2),
        ([(68, 76), (59, 80), (50, 80)], 3.2),
    ]
    for pts, width in paths:
        reserved_xz |= landscaping.lay_pathway(ground, pts, y=GROUND_Y, width=width, edge_block="stone_bricks")

    # Exact flat 10x10 joining plaza in middle (x=45..54, z=45..54 at y=GROUND_Y)
    # Build in its own region `spawn_plaza`? Put flush tiles in `ground` AND decorative lanterns
    # around it so the flat plaza blends seamlessly with zero z-fighting!
    reserved_xz |= landscaping.central_spawn_pad(ground, cx=50, cz=50, y=GROUND_Y, flat_size=10)
    # Enhance plaza rim with subtle stone-brick border & blossom petal accents outside 10x10
    for z in range(42, 58):
        for x in range(42, 58):
            if x in (42, 57) or z in (42, 57):
                if not (48 <= x <= 51 or 48 <= z <= 51):
                    ground.set(x, GROUND_Y, z, "stone_bricks")

    # =========================================================================
    # 2. THREE DISTINCT CUSTOMIZED & FULLY FURNISHED PRO STUDIO HOUSES
    # =========================================================================
    house_reports = {}

    # --- House 1 (NW): Belltower Blossom Manor (customized houses/house_06) ---
    h_manor = assets.load_asset("houses/house_06")
    h_manor = assets.customize_asset(
        h_manor,
        remap={
            "cyan_wool": _fbm_pick(["pink_terracotta", "pink_terracotta", "pink_wool", "stripped_cherry_wood"], scale=4.5, seed=11),
            "brown_mushroom_block": _fbm_pick(["white_terracotta", "brown_mushroom_block", "white_terracotta"], scale=6.0, seed=12),
            "light_gray_wool": "calcite",
        },
        rotation="NONE",
        strip_blocks=("sponge", "barrier", "structure_void", "wheat", "netherite_block"),
        seed=101,
    )
    house_reports["house_manor"] = assets.furnish_studio_house_interior(
        h_manor, wood="cherry", accent_color="pink", door_side="south", room_height=4,
    )
    _save_standalone(h_manor, os.path.join(asset_out_dir, "house_manor.litematic"), "house_manor")
    _, _, _, fp_m = _place_as_subregion(proj, "house_manor", h_manor, 20, GROUND_Y + 1, 20, anchor="center", sink=1)
    reserved_xz |= fp_m

    # --- House 2 (NE): Multi-Gabled Cherry Tea House (customized houses/house_14) ---
    h_tea = assets.load_asset("houses/house_14")
    h_tea = assets.customize_asset(
        h_tea,
        remap={
            "hay_block": _fbm_pick(["pink_terracotta", "stripped_cherry_wood", "pink_wool", "pink_terracotta"], scale=4.5, seed=21),
            "spruce_stairs": "dark_oak_stairs",
            "spruce_slab": "dark_oak_slab",
        },
        rotation="CW_90",
        strip_blocks=("sponge", "barrier", "structure_void", "wheat", "short_grass", "fern", "netherite_block"),
        seed=202,
    )
    house_reports["house_teahouse"] = assets.furnish_studio_house_interior(
        h_tea, wood="spruce", accent_color="pink", door_side="west", room_height=4,
    )
    _save_standalone(h_tea, os.path.join(asset_out_dir, "house_teahouse.litematic"), "house_teahouse")
    _, _, _, fp_t = _place_as_subregion(proj, "house_teahouse", h_tea, 79, GROUND_Y + 1, 21, anchor="center", sink=1)
    reserved_xz |= fp_t

    # --- House 3 (SW): Cottagecore Blossom Villa (customized houses/house_22) ---
    h_villa = assets.load_asset("houses/house_22")
    h_villa = assets.customize_asset(
        h_villa,
        remap={
            "brown_concrete_powder": _fbm_pick(["pink_terracotta", "magenta_terracotta", "pink_terracotta"], scale=5.0, seed=31),
            "oak_planks": _fbm_pick(["white_terracotta", "birch_planks", "white_terracotta"], scale=5.5, seed=32),
        },
        rotation="CCW_90",
        strip_blocks=("sponge", "barrier", "structure_void", "wheat", "netherite_block"),
        seed=303,
    )
    house_reports["house_villa"] = assets.furnish_studio_house_interior(
        h_villa, wood="cherry", accent_color="pink", door_side="east", room_height=4,
    )
    # Remove any stray floating trapdoor left on exterior after doorway cut
    for yy in range(h_villa.sy):
        for zz in range(h_villa.sz):
            for xx in range(h_villa.sx):
                if h_villa.get(xx, yy, zz).endswith("_trapdoor"):
                    nbs = sum(
                        1 for dx, dy, dz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))
                        if h_villa.in_bounds(xx+dx, yy+dy, zz+dz) and h_villa.get(xx+dx, yy+dy, zz+dz) != "air"
                    )
                    if nbs == 0:
                        h_villa.set(xx, yy, zz, "air")
    _save_standalone(h_villa, os.path.join(asset_out_dir, "house_villa.litematic"), "house_villa")
    _, _, _, fp_v = _place_as_subregion(proj, "house_villa", h_villa, 21, GROUND_Y + 1, 78, anchor="center", sink=1)
    reserved_xz |= fp_v

    # =========================================================================
    # 3. SEVEN BIG PRO STUDIO TREES (22-47 BLOCKS TALL!) — GREEN + CHERRY MIX + SWINGS!
    # =========================================================================
    cherry_tree_remap = {
        # Eliminate ALL falling concrete_powder in canopies while keeping pro studio blossom depth!
        "pink_concrete_powder": _fbm_pick(["pink_wool", "cherry_leaves", "pink_wool"], scale=3.5, seed=41),
        "oak_wood": "spruce_wood",  # Rich darker bark contrast!
    }
    green_tree_remap = {
        "moss_block": _fbm_pick(["oak_leaves", "azalea_leaves", "flowering_azalea_leaves"], scale=4.0, seed=51),
    }

    tree_specs = [
        # (region_name, asset_id, wx, wz, rot, remap, swing_dir, swing_wood)
        ("tree_cherry_north", "trees_oak/trees_oak_05", 50, 14, "NONE", cherry_tree_remap, "south", "cherry"),
        ("tree_green_west",   "trees_oak/trees_oak_06", 13, 50, "CW_90", green_tree_remap, "east", "spruce"),
        ("tree_cherry_east",  "trees_oak/trees_oak_15", 87, 50, "CW_180", cherry_tree_remap, "west", "cherry"),
        ("tree_green_south",  "trees_oak/trees_oak_16", 50, 86, "CCW_90", green_tree_remap, "north", "spruce"),
        ("tree_cherry_sw",    "trees_oak/trees_oak_25", 37, 65, "CW_90", cherry_tree_remap, None, "cherry"),
        ("tree_green_ne",     "trees_oak/trees_oak_21", 63, 35, "CW_180", green_tree_remap, None, "spruce"),
        ("tree_cherry_nw",    "trees_oak/trees_oak_35", 36, 34, "CCW_90", cherry_tree_remap, None, "cherry"),
    ]

    for idx, (tname, aid, tx, tz, rot, rmap, sdir, swood) in enumerate(tree_specs):
        treg = assets.load_asset(aid)
        treg = assets.customize_asset(
            treg,
            remap=rmap,
            rotation=rot,
            strip_blocks=("sponge", "barrier", "structure_void", "netherite_block"),
            seed=400 + idx,
        )
        # Ensure all leaves are persistent=true
        for i, (nm, pr_t) in enumerate(treg.palette):
            if i != 0 and nm.endswith("_leaves"):
                d = dict(pr_t)
                d["persistent"] = "true"
                treg.palette[i] = (nm, tuple(sorted(d.items())))
        if sdir:
            assets.attach_swing_to_tree(treg, wood=swood, swing_direction=sdir)
        if tname in ("tree_cherry_north", "tree_green_west"):
            _save_standalone(treg, os.path.join(asset_out_dir, f"{tname}.litematic"), tname)
        _, _, _, fp_tr = _place_as_subregion(proj, tname, treg, tx, GROUND_Y + 1, tz, anchor="trunk", sink=1)
        reserved_xz |= fp_tr

    # =========================================================================
    # 4. HOT AIR BALLOON LAUNCH PAD (SE) + RISING HOT AIR BALLOON
    # =========================================================================
    pad_reg = proj.create_region("balloon_launchpad", 21, 9, 21, position=(66, GROUND_Y, 66))
    # Fill pad base at local y=0 cleanly over ground
    pad_local_res = skycraft.balloon_launchpad(pad_reg, cx=10, y_ground=0, cz=10, radius=8)
    for lx, lz in pad_local_res:
        reserved_xz.add((66 + lx, 66 + lz))
    _save_standalone(pad_reg, os.path.join(asset_out_dir, "balloon_launchpad.litematic"), "balloon_launchpad")

    # Rising Hot Air Balloon directly above the launchpad (sky_object=True!)
    balloon_reg = proj.create_region("hot_air_balloon", 23, 31, 23, position=(65, GROUND_Y + 11, 65), sky_object=True)
    skycraft.hot_air_balloon(balloon_reg, cx=11, y_basket=4, cz=11, scale=1.05)
    _save_standalone(balloon_reg, os.path.join(asset_out_dir, "hot_air_balloon.litematic"), "hot_air_balloon", sky_object=True)

    # =========================================================================
    # 5. SMALL FLYING PROPELLER PLANE (sky_object=True)
    # =========================================================================
    plane_reg = proj.create_region("flying_plane", 27, 11, 23, position=(22, 50, 38), sky_object=True)
    skycraft.small_biplane(plane_reg, cx=13, cy=4, cz=11, heading_positive_x=True)
    _save_standalone(plane_reg, os.path.join(asset_out_dir, "flying_plane.litematic"), "flying_plane", sky_object=True)

    # =========================================================================
    # 6. CRISP SUNLIT WHITE CUMULUS CLOUDS (sky_object=True — framing spawn without blocking top view!)
    # =========================================================================
    clouds_reg = proj.create_region("sky_clouds", W, 16, D, position=(0, 56, 0), sky_object=True)
    cloud_spots = [
        (16, 7, 16, 1.15, 601),
        (82, 8, 16, 1.10, 602),
        (16, 6, 82, 1.05, 603),
        (52, 9, 10, 0.95, 604),
        (84, 7, 68, 1.00, 605),
    ]
    for cx, cy, cz, sc, sd in cloud_spots:
        skycraft.volumetric_cloud(clouds_reg, cx, cy, cz, scale=sc, pink_tinted=False, seed=sd)

    # =========================================================================
    # 7. STREET LIGHTING, PARK BENCHES, GARDEN BUSHES & NATURAL MEADOW FLORA
    # =========================================================================
    # Sculpted flowering azalea & oak garden shrubs tucked along lawn edges & plaza flanks
    bush_spots = [
        (41, 41), (58, 41), (41, 58), (58, 58),
        (33, 24), (66, 20), (33, 82), (62, 74),
        (24, 58), (74, 42), (10, 32), (88, 34),
        (10, 66), (88, 66), (36, 90), (64, 90),
    ]
    for bx, bz in bush_spots:
        if (bx, bz) in reserved_xz:
            continue
        for dz in range(-1, 2):
            for dx in range(-1, 2):
                wx, wz = bx + dx, bz + dz
                if (wx, wz) in reserved_xz or not (4 <= wx < W - 4 and 4 <= wz < D - 4):
                    continue
                if abs(dx) + abs(dz) <= 1 and ground.get(wx, GROUND_Y + 1, wz) == "air":
                    leaf_b = "flowering_azalea_leaves" if (wx + wz) % 3 == 0 else ("cherry_leaves" if (wx + wz) % 5 == 0 else "azalea_leaves")
                    ground.set(wx, GROUND_Y + 1, wz, leaf_b, persistent="true")
                    if dx == 0 and dz == 0 and ground.get(wx, GROUND_Y + 2, wz) == "air":
                        ground.set(wx, GROUND_Y + 2, wz, "flowering_azalea_leaves", persistent="true")
                    reserved_xz.add((wx, wz))

    lamp_positions = [
        (46, 36), (54, 36), (46, 64), (54, 64),
        (36, 46), (36, 54), (64, 46), (64, 54),
        (28, 38), (67, 30), (35, 68), (64, 68),
        (46, 25), (54, 75), (25, 46), (75, 54),
    ]
    for lx, lz in lamp_positions:
        if (lx, lz) not in reserved_xz and ground.get(lx, GROUND_Y + 1, lz) == "air":
            landscaping.sakura_streetlamp(ground, lx, GROUND_Y + 1, lz, wood="spruce")
            for dx in range(-1, 2):
                for dz in range(-1, 2):
                    reserved_xz.add((lx + dx, lz + dz))

    bench_spots = [
        (43, 39, "x", "spruce"),
        (57, 61, "x", "cherry"),
        (39, 57, "z", "cherry"),
        (61, 43, "z", "spruce"),
    ]
    for bx, bz, ax, wd in bench_spots:
        if (bx, bz) not in reserved_xz and ground.get(bx, GROUND_Y + 1, bz) == "air":
            landscaping.garden_bench(ground, bx, GROUND_Y + 1, bz, axis=ax, wood=wd)
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    reserved_xz.add((bx + dx, bz + dz))

    # Clear exact 10x10 center join pad air guarantee (y=GROUND_Y+1..55)
    for z in range(45, 55):
        for x in range(45, 55):
            ground.fill(x, GROUND_Y + 1, z, x, ground.sy - 1, z, "air")

    # Natural meadow greenery + clustered pink_petals flowerbeds + invisible moss-carpet glow!
    flora_count = landscaping.scatter_blossom_flora(
        ground, y_surface=GROUND_Y, excluded_xz=reserved_xz, density=0.38, pink_accent_ratio=0.36, seed=808,
    )

    # Export .litematic V7 + universal .schem V2 & V3!
    lit_path = os.path.join(out_dir, "pink-blossom-spawn.litematic")
    schem_v3_path = os.path.join(out_dir, "pink-blossom-spawn.schem")
    schem_v2_path = os.path.join(out_dir, "pink-blossom-spawn-v2.schem")
    proj.save_litematic(lit_path)
    proj.save_schem(schem_v3_path, version=3)
    proj.save_schem(schem_v2_path, version=2)

    ver = verify_schematic(proj)
    mats = compute_material_list(proj)
    summary = {
        "ok": ver["ok"],
        "errors": ver.get("error_count", 0),
        "warnings": ver.get("warning_count", 0),
        "error_summary": ver.get("errors", {}),
        "warning_summary": ver.get("warnings", {}),
        "houses": house_reports,
        "flora_placed": flora_count,
        "total_blocks": sum(r.non_air_blocks for r in proj.regions.values()),
        "regions": {k: {"pos": list(v.position), "size": [v.sx, v.sy, v.sz], "blocks": v.non_air_blocks, "sky": v.sky_object} for k, v in proj.regions.items()},
        "top_materials": [(m["short"], m["total"]) for m in mats[:20]],
        "files": {
            "litematic": lit_path,
            "schem_v3": schem_v3_path,
            "schem_v2": schem_v2_path,
        },
    }
    with open(os.path.join(out_dir, "build_report.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
    build_spawn(out)

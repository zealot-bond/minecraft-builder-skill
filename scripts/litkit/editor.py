"""Surgical Litematica Schematic Edit Mode (`litkit.editor`).

Ported from `sakura-ryoko/litematica` `SchematicUtils.java`:
Lets the AI modify existing `.litematic` / `.schem` / `.nbt` schematics in-place
without regenerating the entire build:
- `replace_blocks` with `keep_props=True` (`SchematicUtils.replaceBlocksKeepingProperties`:
  e.g. swap `oak_stairs -> spruce_stairs` across `region="roof"` or `LayerRange(y=12..22)`
  while keeping every `facing`, `half`, `shape`, and `waterlogged` intact!)
- `set_voxel`, `fill_box`, `hollow_box`, `draw_line`
- `clone_region`, `transform_region` (`move`, `rotate`, `mirror`), `delete_region`
- `auto_fix` (auto-corner stairs, connect walls/fences/panes, enforce `persistent=true` leaves,
  strip invalid MC 26.3 bed TileEntities).
"""

from __future__ import annotations

import copy
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .registry import default_props, is_leaves, parse_block_spec, short_name
from .schematic import LitematicaProject, SubRegion
from .slicer import LayerRange
from .transforms import normalize_mirror, normalize_rotation


def _target_regions(proj: LitematicaProject, region_name: Optional[str] = None) -> List[SubRegion]:
    if region_name:
        return [proj.get_region(region_name)]
    return list(proj.regions.values())


def replace_blocks(
    proj: LitematicaProject,
    source_match: str,
    replacement_block: str,
    keep_props: bool = True,
    region_name: Optional[str] = None,
    layer_range: Optional[LayerRange] = None,
) -> Dict[str, Any]:
    """Port of `SchematicUtils.replaceBlocksKeepingProperties` (`SchematicUtils.java:187-212`).

    `source_match` can be either:
    - a block ID (`'oak_stairs'` or `'minecraft:oak_stairs'`), matching any properties, OR
    - an exact blockstate filter (`'oak_stairs[half=top]'`), matching only states with those properties!
    """
    has_prop_filter = "[" in source_match and source_match.endswith("]")
    src_nm, src_filter_props = parse_block_spec(source_match, data_version=proj.data_version)
    if not has_prop_filter:
        src_filter_props = {}
    else:
        # Only filter on keys explicitly written inside `[...]`
        raw_inside = source_match[:-1].split("[", 1)[1]
        explicit_keys = {kv.split("=", 1)[0].strip() for kv in raw_inside.split(",") if "=" in kv}
        src_filter_props = {k: v for k, v in src_filter_props.items() if k in explicit_keys}

    dst_nm, dst_override_props = parse_block_spec(replacement_block, data_version=proj.data_version)
    dst_explicit_keys: set[str] = set()
    if "[" in replacement_block and replacement_block.endswith("]"):
        raw_in = replacement_block[:-1].split("[", 1)[1]
        dst_explicit_keys = {kv.split("=", 1)[0].strip() for kv in raw_in.split(",") if "=" in kv}
    dst_defaults = default_props(dst_nm)

    replaced = 0
    for reg in _target_regions(proj, region_name):
        ox, oy, oz = reg.position
        sx, sy, sz = reg.sx, reg.sy, reg.sz
        grid = reg.grid
        pal = reg.palette

        # Precompute palette mapping for fast in-place replacement
        remap: Dict[int, int] = {}
        for old_v, (nm, pr_t) in enumerate(pal):
            if old_v == 0 or nm != src_nm:
                continue
            pr = dict(pr_t)
            if any(pr.get(fk) != fv for fk, fv in src_filter_props.items()):
                continue

            if dst_nm == "minecraft:air":
                remap[old_v] = 0
            elif keep_props:
                merged = dict(dst_defaults)
                # Copy compatible properties from original blockstate!
                for k, v in pr.items():
                    if k in merged or not dst_defaults:
                        merged[k] = v
                for k in dst_explicit_keys:
                    merged[k] = dst_override_props[k]
                remap[old_v] = reg.pid((dst_nm, merged), _mark_explicit=True)
            else:
                remap[old_v] = reg.pid((dst_nm, dst_override_props), _mark_explicit=True)

        if not remap:
            continue

        for y in range(sy):
            for z in range(sz):
                for x in range(sx):
                    if layer_range and not layer_range.contains(ox + x, oy + y, oz + z):
                        continue
                    pos_i = (y * sz + z) * sx + x
                    old_v = grid[pos_i]
                    if old_v in remap:
                        nv = remap[old_v]
                        grid[pos_i] = nv
                        if nv == 0 and (x, y, z) in reg.tile_entities:
                            del reg.tile_entities[(x, y, z)]
                        replaced += 1

    proj.preview_argb = None
    proj.touch()
    return {"replaced": replaced, "from": src_nm, "to": dst_nm, "keep_props": keep_props}


def fill_box(
    proj: LitematicaProject,
    x1: int, y1: int, z1: int,
    x2: int, y2: int, z2: int,
    block_spec: str,
    region_name: Optional[str] = None,
    hollow: bool = False,
    only_air: bool = False,
) -> Dict[str, Any]:
    """Fill or hollow-frame a 3D box in `region_name` (defaults to first/main region)."""
    reg = proj.get_region(region_name) if region_name else next(iter(proj.regions.values()))
    lx, hx = min(x1, x2), max(x1, x2)
    ly, hy = min(y1, y2), max(y1, y2)
    lz, hz = min(z1, z2), max(z1, z2)

    if not hollow:
        cnt = reg.fill(lx, ly, lz, hx, hy, hz, block_spec, only_air=only_air)
    else:
        cnt = 0
        for y in range(ly, hy + 1):
            for z in range(lz, hz + 1):
                for x in range(lx, hx + 1):
                    on_face = x in (lx, hx) or y in (ly, hy) or z in (lz, hz)
                    if on_face:
                        if (not only_air or reg.get(x, y, z) == "air") and reg.set(x, y, z, block_spec):
                            cnt += 1
                    elif not only_air:
                        reg.set(x, y, z, "air")

    reg.auto_connect()
    proj.preview_argb = None
    proj.touch()
    return {"region": reg.name, "modified_blocks": cnt, "box": [[lx, ly, lz], [hx, hy, hz]]}


def draw_line(
    proj: LitematicaProject,
    p1: Tuple[int, int, int],
    p2: Tuple[int, int, int],
    block_spec: str,
    region_name: Optional[str] = None,
) -> Dict[str, Any]:
    """3D Bresenham voxel line in `region_name`."""
    reg = proj.get_region(region_name) if region_name else next(iter(proj.regions.values()))
    x1, y1, z1 = (int(v) for v in p1)
    x2, y2, z2 = (int(v) for v in p2)
    steps = max(1, abs(x2 - x1), abs(y2 - y1), abs(z2 - z1))
    cnt = 0
    for i in range(steps + 1):
        t = i / float(steps)
        x = int(round(x1 + (x2 - x1) * t))
        y = int(round(y1 + (y2 - y1) * t))
        z = int(round(z1 + (z2 - z1) * t))
        if reg.set(x, y, z, block_spec):
            cnt += 1
    reg.auto_connect()
    proj.preview_argb = None
    proj.touch()
    return {"region": reg.name, "placed": cnt}


def transform_region(
    proj: LitematicaProject,
    placement_or_region: str,
    move_to: Optional[Tuple[int, int, int]] = None,
    move_by: Optional[Tuple[int, int, int]] = None,
    rotation: Optional[str] = None,
    mirror: Optional[str] = None,
) -> Dict[str, Any]:
    """Translate, rotate, or mirror an existing `SubRegionPlacement` (or `SubRegion`)."""
    pl = next((p for p in proj.placements if p.name == placement_or_region), None)
    if pl is None:
        reg = proj.get_region(placement_or_region)
        pl = proj.place_instance(reg.name, reg.name, reg.position)

    if move_to is not None:
        pl.position = (int(move_to[0]), int(move_to[1]), int(move_to[2]))
    if move_by is not None:
        pl.position = (
            pl.position[0] + int(move_by[0]),
            pl.position[1] + int(move_by[1]),
            pl.position[2] + int(move_by[2]),
        )
    if rotation is not None:
        pl.rotation = normalize_rotation(rotation)
    if mirror is not None:
        pl.mirror = normalize_mirror(mirror)

    if pl.region_name == pl.name and pl.name in proj.regions and pl.rotation == "NONE" and pl.mirror == "NONE":
        proj.regions[pl.name].position = pl.position

    proj.preview_argb = None
    proj.touch()
    return {
        "placement": pl.name,
        "region": pl.region_name,
        "position": list(pl.position),
        "rotation": pl.rotation,
        "mirror": pl.mirror,
    }


def clone_region(
    proj: LitematicaProject,
    source_region: str,
    new_instance_name: str,
    position: Tuple[int, int, int],
    rotation: str = "NONE",
    mirror: str = "NONE",
    materialize_copy: bool = True,
) -> Dict[str, Any]:
    """Clone `source_region` to `position` with Litematica `rotation` and `mirror`!"""
    pl = proj.place_instance(new_instance_name, source_region, position, rotation=rotation, mirror=mirror)
    if materialize_copy:
        # Bake into its own independent SubRegion so future `.litematic` exports list it as a distinct region
        baked = proj._realize_placement_region(pl)
        proj.regions[new_instance_name] = baked
        pl.region_name = new_instance_name
        pl.position = baked.position
        pl.rotation = "NONE"
        pl.mirror = "NONE"
    proj.preview_argb = None
    proj.touch()
    return {
        "cloned_from": source_region,
        "instance": new_instance_name,
        "position": list(pl.position),
    }


def delete_region(proj: LitematicaProject, name: str) -> Dict[str, Any]:
    proj.placements = [p for p in proj.placements if p.name != name and p.region_name != name]
    removed_reg = proj.regions.pop(name, None) is not None
    proj.preview_argb = None
    proj.touch()
    return {"deleted": name, "removed_region_data": removed_reg}


def auto_fix(proj: LitematicaProject) -> Dict[str, Any]:
    """Repair common blockstate defects automatically across all sub-regions:
    - Force `persistent=true` on all leaves
    - Remove invalid `minecraft:bed` TileEntities when `DataVersion >= 5000` (MC 26.3+)
    - Run `auto_connect_all()` for corner stairs, walls, fences, panes, and bars.
    """
    leaves_fixed = 0
    beds_cleaned = 0

    for reg in proj.regions.values():
        remap: Dict[int, int] = {}
        for old_v, (nm, pr_t) in enumerate(reg.palette):
            if old_v == 0:
                continue
            if is_leaves(nm):
                pr = dict(pr_t)
                if pr.get("persistent") != "true":
                    pr["persistent"] = "true"
                    remap[old_v] = reg.pid((nm, pr), _mark_explicit=False)
        if remap:
            grid = reg.grid
            for i in range(len(grid)):
                v = grid[i]
                if v in remap:
                    grid[i] = remap[v]
                    leaves_fixed += 1

        if proj.data_version >= 5000:
            bad_coords = [pos for pos, te in reg.tile_entities.items() if te.get("id") == "minecraft:bed"]
            for pos in bad_coords:
                del reg.tile_entities[pos]
                beds_cleaned += 1

    joinery_updated = proj.auto_connect_all()
    proj.preview_argb = None
    return {
        "leaves_made_persistent": leaves_fixed,
        "mc26_3_bed_tile_entities_removed": beds_cleaned,
        "joinery_and_stair_corners_updated": joinery_updated,
    }

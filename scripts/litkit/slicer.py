"""Spatial Eyes for `litkit`: Litematica `LayerRange` Cross-Section Slicer (`X`, `Y`, `Z`),
3D Coordinate & Symmetry Map, and Annotated Architectural Blueprint PNG Generator (`litkit.slicer`).

Gives the AI exact `(x, y, z)` visual + text coordinate visibility inside rooms, roofs,
stairwells, and facades without outer walls occluding the view.
"""

from __future__ import annotations

from collections import Counter
import os
from typing import Any, Dict, List, Optional, Tuple

from .registry import (
    AIR_NAMES,
    block_rgb,
    format_blockstate,
    has_sturdy_top,
    is_door,
    is_passable,
    is_stairs,
    short_name,
)
from .schematic import LitematicaProject, SubRegion
from .verifier import compute_light_grid


class LayerRange:
    """Port of Litematica's `LayerRange` (`axis in ('x','y','z')`, `[min_val, max_val]` inclusive)."""

    def __init__(self, axis: str = "y", min_val: Optional[int] = None, max_val: Optional[int] = None):
        ax = axis.lower().strip()
        if ax not in ("x", "y", "z"):
            raise ValueError(f"LayerRange axis must be 'x', 'y', or 'z', got {axis!r}")
        self.axis = ax
        self.min_val = min_val
        self.max_val = max_val

    def contains(self, x: int, y: int, z: int) -> bool:
        c = x if self.axis == "x" else (y if self.axis == "y" else z)
        if self.min_val is not None and c < self.min_val:
            return False
        if self.max_val is not None and c > self.max_val:
            return False
        return True


def spatial_map(proj: LitematicaProject) -> Dict[str, Any]:
    """Generate a structured 3D Spatial & Metrics Map of every sub-region, elevation band,
    and bilateral symmetry score so the AI has complete coordinate awareness.
    """
    flat = proj.flatten()
    sx, sy, sz = flat.sx, flat.sy, flat.sz
    grid = flat.grid
    pal = flat.palette

    # 1. Sub-region coordinate directory
    region_entries: List[Dict[str, Any]] = []
    for r in proj.realized_regions():
        px, py, pz = r.position
        top_blocks = Counter()
        for v in r.grid:
            if v != 0:
                top_blocks[short_name(r.palette[v][0])] += 1
        region_entries.append({
            "name": r.name,
            "origin": [px, py, pz],
            "size": [r.sx, r.sy, r.sz],
            "bounds_inclusive": {
                "x": [px, px + r.sx - 1],
                "y": [py, py + r.sy - 1],
                "z": [pz, pz + r.sz - 1],
            },
            "non_air_blocks": r.non_air_blocks,
            "tile_entities": len(r.tile_entities),
            "entities": len(r.entities),
            "top_blocks": dict(top_blocks.most_common(6)),
        })

    # 2. Elevation bands (every 5 Y-levels)
    band_h = 5
    bands: List[Dict[str, Any]] = []
    for y0 in range(0, sy, band_h):
        y1 = min(sy - 1, y0 + band_h - 1)
        bc = Counter()
        for y in range(y0, y1 + 1):
            y_off = y * sz * sx
            for i in range(sx * sz):
                v = grid[y_off + i]
                if v != 0:
                    bc[short_name(pal[v][0])] += 1
        total_b = sum(bc.values())
        if total_b > 0:
            bands.append({
                "y_range": [y0, y1],
                "blocks": total_b,
                "dominant": dict(bc.most_common(5)),
            })

    # 3. Bilateral symmetry scores (X-mirror vs Z-mirror) — informational, NOT enforced!
    sym_x_match = 0
    sym_z_match = 0
    occupied = 0
    for y in range(sy):
        y_off = y * sz * sx
        for z in range(sz):
            z_off = y_off + z * sx
            mz_off = y_off + (sz - 1 - z) * sx
            for x in range(sx):
                v = grid[z_off + x]
                if v != 0:
                    occupied += 1
                    s_cur = short_name(pal[v][0])
                    vx = grid[z_off + (sx - 1 - x)]
                    vz = grid[mz_off + x]
                    if vx != 0 and short_name(pal[vx][0]) == s_cur:
                        sym_x_match += 1
                    if vz != 0 and short_name(pal[vz][0]) == s_cur:
                        sym_z_match += 1

    return {
        "name": proj.name,
        "mc_data_version": proj.data_version,
        "enclosing_size": [sx, sy, sz],
        "total_blocks": flat.non_air_blocks,
        "region_count": len(region_entries),
        "regions": region_entries,
        "elevation_bands": bands,
        "symmetry": {
            "east_west_x": round(sym_x_match / max(1, occupied), 3),
            "north_south_z": round(sym_z_match / max(1, occupied), 3),
        },
    }


def slice_ascii(
    target: LitematicaProject | SubRegion,
    axis: str = "y",
    index: int = 0,
    step: int = 1,
) -> Dict[str, Any]:
    """Return a coordinate-labeled ASCII cross-section along `axis` (`'y'` floorplan,
    `'x'` longitudinal section, or `'z'` transverse elevation) + symbol legend.
    """
    reg = target.flatten() if isinstance(target, LitematicaProject) else target
    ax = axis.lower().strip()
    sx, sy, sz = reg.sx, reg.sy, reg.sz

    if ax == "y":
        idx = max(0, min(sy - 1, int(index)))
        u_max, v_max = sx, sz
        u_label, v_label = "X", "Z"
        v_indices = list(range(0, v_max, max(1, step)))
    elif ax == "z":
        idx = max(0, min(sz - 1, int(index)))
        u_max, v_max = sx, sy
        u_label, v_label = "X", "Y"
        # Elevations print top-down (`Y = sy-1 .. 0`)!
        v_indices = list(range(v_max - 1, -1, -max(1, step)))
    elif ax == "x":
        idx = max(0, min(sx - 1, int(index)))
        u_max, v_max = sz, sy
        u_label, v_label = "Z", "Y"
        v_indices = list(range(v_max - 1, -1, -max(1, step)))
    else:
        raise ValueError(f"axis must be 'x', 'y', or 'z', got {axis!r}")

    u_indices = list(range(0, u_max, max(1, step)))
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#@%&*+=~?"
    sym_map: Dict[str, str] = {}
    legend: Dict[str, str] = {".": "air"}
    counts: Counter = Counter()

    def get_cell(u: int, v: int) -> Tuple[str, Dict[str, str]]:
        if ax == "y":
            return reg.get_state(u, idx, v)
        if ax == "z":
            return reg.get_state(u, v, idx)
        return reg.get_state(idx, v, u)

    lines: List[str] = []
    # Header ruler
    tens = "      " + "".join(str((u // 10) % 10) if u % 5 == 0 else " " for u in u_indices)
    ones = f"{v_label:>3}\\{u_label:<2}" + "".join(str(u % 10) if u % 5 == 0 else "·" for u in u_indices)
    lines.append(tens)
    lines.append(ones)

    for v in v_indices:
        row_chars: List[str] = []
        for u in u_indices:
            nm, pr = get_cell(u, v)
            s = short_name(nm)
            if s in AIR_NAMES:
                row_chars.append(".")
                continue
            counts[s] += 1
            # Directional arrow hint for stairs & doors in floorplans
            if ax == "y" and (is_stairs(s) or is_door(s)):
                arrow = {"north": "^", "south": "v", "east": ">", "west": "<"}.get(pr.get("facing", ""), "")
                key = f"{s}[{pr.get('facing', '')}]"
                if arrow and key not in sym_map:
                    sym_map[key] = arrow if arrow not in legend else alphabet[len(sym_map) % len(alphabet)]
                    legend[sym_map[key]] = format_blockstate(nm, pr)
            else:
                key = s
                if key not in sym_map:
                    ch = alphabet[len(sym_map) % len(alphabet)]
                    sym_map[key] = ch
                    legend[ch] = s
            row_chars.append(sym_map[key])
        lines.append(f"{v:4d} |{''.join(row_chars)}|")

    return {
        "axis": ax,
        "index": idx,
        "u_axis": u_label,
        "v_axis": v_label,
        "ascii": "\n".join(lines),
        "legend": legend,
        "block_counts": dict(counts.most_common(15)),
    }


def slice_blueprint_png(
    target: LitematicaProject | SubRegion,
    axis: str,
    index: int,
    out_path: str,
    overlay: str = "blocks",
    cell_px: int = 16,
) -> Dict[str, Any]:
    """Render an annotated 2D Architectural Blueprint PNG of slice `(axis, index)` with:
    - Exact coordinate rulers every 5 blocks along both axes
    - Faint ghost silhouette of the layer below (`y - 1`) for floorplan context
    - Directional arrows on stairs & doors
    - Optional `overlay = 'blocks' | 'light' | 'headroom'`
    - Color swatch legend on the right margin.
    """
    from PIL import Image, ImageDraw

    reg = target.flatten() if isinstance(target, LitematicaProject) else target
    ax = axis.lower().strip()
    sx, sy, sz = reg.sx, reg.sy, reg.sz

    if ax == "y":
        idx = max(0, min(sy - 1, int(index)))
        u_len, v_len = sx, sz
        u_lbl, v_lbl = "X", "Z"
    elif ax == "z":
        idx = max(0, min(sz - 1, int(index)))
        u_len, v_len = sx, sy
        u_lbl, v_lbl = "X", "Y"
    elif ax == "x":
        idx = max(0, min(sx - 1, int(index)))
        u_len, v_len = sz, sy
        u_lbl, v_lbl = "Z", "Y"
    else:
        raise ValueError(f"Invalid axis {axis!r}")

    light_grid = compute_light_grid(reg) if overlay == "light" else None

    pad_left = 48
    pad_top = 44
    pad_bottom = 24
    legend_w = 240
    img_w = pad_left + u_len * cell_px + legend_w
    img_h = max(260, pad_top + v_len * cell_px + pad_bottom)

    img = Image.new("RGB", (img_w, img_h), (18, 23, 31))
    draw = ImageDraw.Draw(img)

    # Title banner
    draw.text(
        (12, 10),
        f"LITEMATICA SLICE  {ax.upper()} = {idx}   ({u_lbl}: 0..{u_len-1}, {v_lbl}: 0..{v_len-1})   mode={overlay}",
        fill=(220, 232, 246),
    )

    seen_blocks: Counter = Counter()

    for vi in range(v_len):
        # For X/Z elevations, row 0 at top is highest Y (`sy - 1 - vi`)
        v_coord = vi if ax == "y" else (v_len - 1 - vi)
        py0 = pad_top + vi * cell_px
        py1 = py0 + cell_px - 1

        for ui in range(u_len):
            u_coord = ui
            px0 = pad_left + ui * cell_px
            px1 = px0 + cell_px - 1

            if ax == "y":
                wx, wy, wz = u_coord, idx, v_coord
                below_nm, _ = reg.get_state(wx, idx - 1, wz) if idx > 0 else ("minecraft:air", {})
            elif ax == "z":
                wx, wy, wz = u_coord, v_coord, idx
                below_nm = "minecraft:air"
            else:
                wx, wy, wz = idx, v_coord, u_coord
                below_nm = "minecraft:air"

            nm, pr = reg.get_state(wx, wy, wz)
            s = short_name(nm)

            if s in AIR_NAMES:
                # Show dim ghost of floor below in Y-slices so rooms read clearly!
                bs = short_name(below_nm)
                if ax == "y" and bs not in AIR_NAMES:
                    br, bg, bb = block_rgb(bs)
                    col = (int(br * 0.26 + 14), int(bg * 0.26 + 18), int(bb * 0.26 + 24))
                else:
                    col = (24, 30, 40)

                if overlay == "light" and light_grid is not None:
                    lv = light_grid[(wy * sz + wz) * sx + wx]
                    # Warm gold for well-lit, crimson tint for mob-spawnable pitch dark (lv == 0) above solid floor
                    if lv > 0:
                        t = lv / 15.0
                        col = (int(40 + 205 * t), int(38 + 165 * t), int(35 + 40 * t))
                    elif ax == "y" and idx > 0 and has_sturdy_top(*reg.get_state(wx, idx - 1, wz)):
                        col = (92, 28, 36)
                elif overlay == "headroom" and ax == "y" and idx > 0:
                    if has_sturdy_top(*reg.get_state(wx, idx - 1, wz)):
                        # Count passable blocks vertically from `idx`
                        clr = 0
                        for cy in range(idx, min(sy, idx + 5)):
                            if is_passable(*reg.get_state(wx, cy, wz)):
                                clr += 1
                            else:
                                break
                        col = (180, 48, 48) if clr < 2 else ((214, 162, 42) if clr == 2 else (46, 156, 92))
            else:
                col = block_rgb(s)
                seen_blocks[s] += 1

            draw.rectangle([px0, py0, px1, py1], fill=col)

            # Draw directional chevron on stairs/doors when cell_px >= 10
            if s not in AIR_NAMES and cell_px >= 10 and (is_stairs(s) or is_door(s)):
                fc = pr.get("facing", "north")
                mx, my = (px0 + px1) // 2, (py0 + py1) // 2
                d = max(2, cell_px // 4)
                ink = (250, 250, 255)
                if fc == "north":
                    draw.line([(mx, py0 + 2), (mx - d, my), (mx + d, my), (mx, py0 + 2)], fill=ink, width=1)
                elif fc == "south":
                    draw.line([(mx, py1 - 2), (mx - d, my), (mx + d, my), (mx, py1 - 2)], fill=ink, width=1)
                elif fc == "east":
                    draw.line([(px1 - 2, my), (mx, my - d), (mx, my + d), (px1 - 2, my)], fill=ink, width=1)
                elif fc == "west":
                    draw.line([(px0 + 2, my), (mx, my - d), (mx, my + d), (px0 + 2, my)], fill=ink, width=1)

    # Coordinate grid lines & ruler ticks every 5 blocks
    grid_right = pad_left + u_len * cell_px
    grid_bottom = pad_top + v_len * cell_px
    for ui in range(u_len + 1):
        gx = pad_left + ui * cell_px
        major = (ui % 5 == 0)
        line_col = (72, 138, 190) if major else (36, 44, 56)
        draw.line([(gx, pad_top), (gx, grid_bottom)], fill=line_col, width=1)
        if major and ui < u_len:
            draw.text((gx + 2, pad_top - 14), f"{u_lbl}{ui}", fill=(148, 202, 245))

    for vi in range(v_len + 1):
        gy = pad_top + vi * cell_px
        v_coord = vi if ax == "y" else (v_len - 1 - vi)
        major = (v_coord % 5 == 0)
        line_col = (72, 138, 190) if major else (36, 44, 56)
        draw.line([(pad_left, gy), (grid_right, gy)], fill=line_col, width=1)
        if major and vi < v_len:
            draw.text((6, gy + 1), f"{v_lbl}{v_coord}", fill=(148, 202, 245))

    # Right-hand block swatch legend
    lx0 = grid_right + 14
    ly = pad_top
    draw.text((lx0, ly), "TOP BLOCKS IN SLICE:", fill=(210, 220, 234))
    ly += 18
    for blk_s, cnt in seen_blocks.most_common(16):
        if ly + 15 > img_h - 8:
            break
        rgb = block_rgb(blk_s)
        draw.rectangle([lx0, ly, lx0 + 11, ly + 11], fill=rgb, outline=(220, 225, 232))
        label = f"{blk_s[:20]} ({cnt})"
        draw.text((lx0 + 16, ly), label, fill=(195, 205, 218))
        ly += 15

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    img.save(out_path)
    return {
        "path": os.path.abspath(out_path),
        "axis": ax,
        "index": idx,
        "overlay": overlay,
        "size_px": [img_w, img_h],
        "blocks_in_slice": sum(seen_blocks.values()),
    }

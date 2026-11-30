#!/usr/bin/env python3
"""Fast Connected-Component Asset Extractor & Pro-Build Craft Analyzer (`extract_asset_library.py`).

Splits multi-asset studio schematic sheets (trees, houses, clouds, spawn pads, rocks)
into tight-cropped `.litematic` assets inside `assets/<category>/` + `assets/catalog.json`,
and computes real architectural/palette craft statistics across pro studio reference maps.
"""

from __future__ import annotations

from collections import Counter, deque
import json
import os
import sys
from typing import Any, Dict, List, Tuple

import numpy as np

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from litkit.bitarray import decode_sponge_varints  # noqa: E402
from litkit.nbt_io import read_nbt_file  # noqa: E402
from litkit.registry import AIR_NAMES, is_leaves, parse_block_spec, short_name  # noqa: E402
from litkit.schematic import LitematicaProject  # noqa: E402

WORK = "/home/user/Desktop/minecraft-builder-revamp/extracted-assets"
ASSETS_OUT = os.path.join(SKILL_ROOT, "assets")


def fast_load_schem_numpy(path: str) -> Tuple[np.ndarray, List[Tuple[str, Tuple[Tuple[str, str], ...]]], int]:
    """Load Sponge `.schem` (v2/v3) into a fast `(sy, sz, sx)` uint16 NumPy array + palette."""
    _, root = read_nbt_file(path)
    sch = root.get("Schematic", root)
    dv = int(sch.get("DataVersion", 4189))
    sx = int(sch["Width"]) & 0xFFFF
    sy = int(sch["Height"]) & 0xFFFF
    sz = int(sch["Length"]) & 0xFFFF

    if "Blocks" in sch and isinstance(sch["Blocks"], dict):
        raw_pal = sch["Blocks"]["Palette"]
        raw_data = sch["Blocks"]["Data"]
    else:
        raw_pal = sch["Palette"]
        raw_data = sch["BlockData"]

    pal: List[Tuple[str, Tuple[Tuple[str, str], ...]]] = [("minecraft:air", ())]
    pal_ix = {("minecraft:air", ()): 0}
    max_old = max((int(v) for v in raw_pal.values()), default=0)
    remap = np.zeros(max_old + 1, dtype=np.uint16)

    for state_str, old_id in raw_pal.items():
        nm, pr = parse_block_spec(state_str, data_version=5023)
        sn = short_name(nm)
        if sn in AIR_NAMES or sn in ("structure_void", "barrier", "light"):
            remap[int(old_id)] = 0
            continue
        if is_leaves(sn):
            pr["persistent"] = "true"
        key = (nm, tuple(sorted(pr.items())))
        if key not in pal_ix:
            pal_ix[key] = len(pal)
            pal.append(key)
        remap[int(old_id)] = pal_ix[key]

    decoded = decode_sponge_varints(raw_data, sx * sy * sz)
    arr = np.frombuffer(decoded, dtype=np.uint16).reshape((sy, sz, sx))
    arr = remap[np.minimum(arr, max_old)]
    return arr, pal, dv


def split_xz_components(
    arr: np.ndarray,
    strip_base_y: int = 0,
    min_blocks: int = 25,
    pad_gap: int = 1,
) -> List[Tuple[int, int, int, int, int, int, int]]:
    """Split a grid-sheet schematic into individual asset bounding boxes via 2D XZ footprint BFS.
    Automatically detects & strips flat showcase baseplates if `strip_base_y > 0` or if `y=0` is >60% solid!
    Returns list of `(x0, y0, z0, x1, y1, z1, block_count)` inclusive.
    """
    sy, sz, sx = arr.shape
    y_start = strip_base_y
    if y_start == 0:
        # Auto-detect flat showcase floorplate at bottom layers (`>45%` coverage on a single sheet!)
        while y_start < min(4, sy - 1):
            cov = float(np.count_nonzero(arr[y_start])) / float(sx * sz)
            if cov > 0.45:
                y_start += 1
            else:
                break

    sub = arr[y_start:]
    occ2d = np.any(sub != 0, axis=0)  # (sz, sx) bool
    visited = np.zeros_like(occ2d, dtype=np.uint8)
    boxes: List[Tuple[int, int, int, int, int, int, int]] = []

    ys, xs = np.nonzero(occ2d)
    # Dilated 2D BFS (`pad_gap` connects overhanging eaves/leaves belonging to same asset)
    for start_z, start_x in zip(ys.tolist(), xs.tolist()):
        if visited[start_z, start_x]:
            continue
        q = deque([(start_x, start_z)])
        visited[start_z, start_x] = 1
        min_x = max_x = start_x
        min_z = max_z = start_z

        while q:
            cx, cz = q.popleft()
            if cx < min_x: min_x = cx
            if cx > max_x: max_x = cx
            if cz < min_z: min_z = cz
            if cz > max_z: max_z = cz
            for dz in range(-pad_gap, pad_gap + 1):
                nz = cz + dz
                if 0 <= nz < sz:
                    for dx in range(-pad_gap, pad_gap + 1):
                        nx = cx + dx
                        if 0 <= nx < sx and occ2d[nz, nx] and not visited[nz, nx]:
                            visited[nz, nx] = 1
                            q.append((nx, nz))

        crop = sub[:, min_z : max_z + 1, min_x : max_x + 1]
        nz_y = np.nonzero(np.any(crop != 0, axis=(1, 2)))[0]
        if len(nz_y) == 0:
            continue
        y0 = y_start + int(nz_y[0])
        y1 = y_start + int(nz_y[-1])
        cnt = int(np.count_nonzero(crop))
        if cnt >= min_blocks:
            boxes.append((min_x, y0, min_z, max_x, y1, max_z, cnt))

    boxes.sort(key=lambda b: (-b[6], b[0], b[2]))
    return boxes


def save_cropped_asset(
    arr: np.ndarray,
    pal: List[Tuple[str, Tuple[Tuple[str, str], ...]]],
    box: Tuple[int, int, int, int, int, int, int],
    category: str,
    asset_id: str,
    source_name: str,
) -> Dict[str, Any]:
    x0, y0, z0, x1, y1, z1, cnt = box
    crop = arr[y0 : y1 + 1, z0 : z1 + 1, x0 : x1 + 1]
    sy, sz, sx = crop.shape

    proj = LitematicaProject(name=asset_id, author=source_name, mc_version="26.3")
    reg = proj.create_region(asset_id, sx, sy, sz, position=(0, 0, 0))

    used_ids = np.unique(crop)
    id_map: Dict[int, int] = {0: 0}
    block_hist: Counter = Counter()

    for old_v in used_ids.tolist():
        if old_v == 0:
            continue
        nm, pr_t = pal[old_v]
        new_v = reg.pid((nm, dict(pr_t)), _mark_explicit=True)
        id_map[old_v] = new_v

    flat_crop = crop.reshape(-1)
    # Fast vectorized palette remap into uint16 array('H')
    lut = np.zeros(int(used_ids.max()) + 1, dtype=np.uint16)
    for k, v in id_map.items():
        lut[k] = v
    remapped = lut[flat_crop]
    reg.grid = reg.grid.__class__("H", remapped.tobytes())

    # Compute top blocks for catalog search
    vals, freqs = np.unique(remapped, return_counts=True)
    for v_id, fr in zip(vals.tolist(), freqs.tolist()):
        if v_id != 0:
            block_hist[short_name(reg.palette[v_id][0])] += int(fr)

    cat_dir = os.path.join(ASSETS_OUT, category)
    os.makedirs(cat_dir, exist_ok=True)
    rel_path = os.path.join(category, f"{asset_id}.litematic")
    full_path = os.path.join(ASSETS_OUT, rel_path)
    proj.save_litematic(full_path, auto_preview=False)

    return {
        "id": f"{category}/{asset_id}",
        "category": category,
        "name": asset_id,
        "source": source_name,
        "path": rel_path,
        "size": [int(sx), int(sy), int(sz)],
        "blocks": int(cnt),
        "top_blocks": [b for b, _ in block_hist.most_common(6)],
    }


def extract_all() -> None:
    os.makedirs(ASSETS_OUT, exist_ok=True)

    # Curated asset sheets from `/home/user/Desktop/assets & maps`:
    # We keep a rich, compact, high-craft curated selection per category so the public repo
    # stays fast & lightweight (~15–20MB total) while giving the AI huge variety!
    sheets = [
        ("trees_oak", "60 Oak Tree's Pack/60 Oak Trees Pack/60_oak_tree_pack.schem", 60, 80, 1, 60),
        ("trees_colossal", "[BoutiqueBuilds] 40AssortedTreesPack/[BoutiqueBuilds] 40AssortedTreesPack/[SCHEMATIC] 40AssortedTreesPack.schem", 40, 200, 1, 40),
        ("trees_mixed", "treepack.schem", 35, 120, 1, 35),
        ("houses", "MAPA HOUSE PACK/MAPA HOUSE PACK/1,16-1,21/HousePackassets.schem", 60, 180, 1, 60),
        ("clouds", "CLOUDLAND/CLOUDLAND/schematic/cloudlandassets_1.21.schem", 45, 60, 1, 45),
        ("spawn_points", "x64 Spawn Points [FREE]/x64 Spawn Points [FREE]/Schematic/spawn_points.schem", 64, 40, 1, 64),
        ("rocks", "Valtury AssetTerrain/Valtury AssetTerrain/valturyterrainasset.schem", 25, 120, 1, 25),
    ]

    catalog: Dict[str, Any] = {"version": "3.2", "categories": {}, "assets": []}

    for cat, rel, max_keep, min_blks, gap, _ in sheets:
        fp = os.path.join(WORK, rel)
        if not os.path.exists(fp):
            print(f"SKIP missing {rel}")
            continue
        print(f"Extracting {cat} from {os.path.basename(fp)} ...")
        arr, pal, _ = fast_load_schem_numpy(fp)
        boxes = split_xz_components(arr, min_blocks=min_blks, pad_gap=gap)

        # Keep diverse sizes (sort by volume/blocks, sample evenly if > max_keep so we get small, medium, and colossal!)
        if len(boxes) > max_keep:
            step = len(boxes) / float(max_keep)
            selected = [boxes[int(i * step)] for i in range(max_keep)]
        else:
            selected = boxes

        entries: List[Dict[str, Any]] = []
        for idx, box in enumerate(selected, start=1):
            aid = f"{cat.rstrip('s')}_{idx:02d}"
            entry = save_cropped_asset(arr, pal, box, cat, aid, os.path.basename(fp))
            entries.append(entry)
            catalog["assets"].append(entry)

        catalog["categories"][cat] = {
            "count": len(entries),
            "source": os.path.basename(fp),
            "size_range_y": [min(e["size"][1] for e in entries), max(e["size"][1] for e in entries)] if entries else [0, 0],
        }
        print(f"  -> extracted {len(entries)} assets (found {len(boxes)} total components)")

    cat_path = os.path.join(ASSETS_OUT, "catalog.json")
    with open(cat_path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2)
    print(f"\nWrote {len(catalog['assets'])} curated studio assets -> {cat_path}")


if __name__ == "__main__":
    extract_all()

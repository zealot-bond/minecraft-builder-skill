"""Exact port of `sakura-ryoko/litematica` `PositionUtils`, `SchematicPlacingUtils`,
and Litematica's 3 Vanilla Bugfix Mixins (`MixinStairsBlock`, `MixinRailBlocks`, `MixinChestBlock`).

Handles:
- Signed `Size` <-> `posMin` / `posMax` normalization (`getRelativeEndPositionFromAreaSize`)
- 2-level `SchematicPlacement` + `SubRegionPlacement` Mirror + Rotation transforms
- BlockState property mirroring & rotation with exact stair, rail, chest, crafter/jigsaw
  orientation, door hinge, wall/fence/pane cardinal connections, and sign/banner 0..15 rotation.
"""

from __future__ import annotations

from typing import Dict, Tuple

ROTATIONS = ("NONE", "CLOCKWISE_90", "CLOCKWISE_180", "COUNTERCLOCKWISE_90")
MIRRORS = ("NONE", "LEFT_RIGHT", "FRONT_BACK")

_ROT_ALIASES = {
    "0": "NONE",
    "none": "NONE",
    "NONE": "NONE",
    "90": "CLOCKWISE_90",
    "cw_90": "CLOCKWISE_90",
    "CW_90": "CLOCKWISE_90",
    "clockwise_90": "CLOCKWISE_90",
    "CLOCKWISE_90": "CLOCKWISE_90",
    "180": "CLOCKWISE_180",
    "cw_180": "CLOCKWISE_180",
    "CW_180": "CLOCKWISE_180",
    "clockwise_180": "CLOCKWISE_180",
    "CLOCKWISE_180": "CLOCKWISE_180",
    "270": "COUNTERCLOCKWISE_90",
    "-90": "COUNTERCLOCKWISE_90",
    "ccw_90": "COUNTERCLOCKWISE_90",
    "CCW_90": "COUNTERCLOCKWISE_90",
    "counterclockwise_90": "COUNTERCLOCKWISE_90",
    "COUNTERCLOCKWISE_90": "COUNTERCLOCKWISE_90",
}

_MIR_ALIASES = {
    "none": "NONE",
    "NONE": "NONE",
    "left_right": "LEFT_RIGHT",
    "LEFT_RIGHT": "LEFT_RIGHT",
    "lr": "LEFT_RIGHT",
    "z": "LEFT_RIGHT",
    "front_back": "FRONT_BACK",
    "FRONT_BACK": "FRONT_BACK",
    "fb": "FRONT_BACK",
    "x": "FRONT_BACK",
}

_ROT_STEPS = {
    "NONE": 0,
    "CLOCKWISE_90": 1,
    "CLOCKWISE_180": 2,
    "COUNTERCLOCKWISE_90": 3,
}
_STEPS_ROT = {v: k for k, v in _ROT_STEPS.items()}

_CARD_CW = {"north": "east", "east": "south", "south": "west", "west": "north"}
_CARD_MIR_LR = {"north": "south", "south": "north", "east": "east", "west": "west"}  # flips Z
_CARD_MIR_FB = {"east": "west", "west": "east", "north": "north", "south": "south"}  # flips X


def normalize_rotation(rot: str | int | None) -> str:
    if rot is None:
        return "NONE"
    if isinstance(rot, int):
        return _STEPS_ROT[(rot // 90) % 4 if abs(rot) >= 90 else rot % 4]
    key = str(rot).strip()
    if key not in _ROT_ALIASES:
        raise ValueError(f"Unknown rotation {rot!r}; expected one of {ROTATIONS}")
    return _ROT_ALIASES[key]


def normalize_mirror(mir: str | None) -> str:
    if mir is None:
        return "NONE"
    key = str(mir).strip()
    if key not in _MIR_ALIASES:
        raise ValueError(f"Unknown mirror {mir!r}; expected one of {MIRRORS}")
    return _MIR_ALIASES[key]


def combine_rotations(rot_a: str, rot_b: str) -> str:
    steps = (_ROT_STEPS[normalize_rotation(rot_a)] + _ROT_STEPS[normalize_rotation(rot_b)]) % 4
    return _STEPS_ROT[steps]


def relative_end_from_area_size(sx: int, sy: int, sz: int) -> Tuple[int, int, int]:
    """Exact port of `PositionUtils.getRelativeEndPositionFromAreaSize` (`PositionUtils.java:189-200`)."""
    ex = (sx - 1) if sx >= 0 else (sx + 1)
    ey = (sy - 1) if sy >= 0 else (sy + 1)
    ez = (sz - 1) if sz >= 0 else (sz + 1)
    return ex, ey, ez


def region_bounds_from_pos_and_size(
    pos: Tuple[int, int, int], size: Tuple[int, int, int]
) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
    """Compute `(pos_min, pos_max)` inclusive for a Litematica region with potentially negative `Size`."""
    px, py, pz = pos
    ex, ey, ez = relative_end_from_area_size(*size)
    end_x, end_y, end_z = px + ex, py + ey, pz + ez
    return (
        (min(px, end_x), min(py, end_y), min(pz, end_z)),
        (max(px, end_x), max(py, end_y), max(pz, end_z)),
    )


def transform_block_pos(
    x: int, y: int, z: int, mirror: str = "NONE", rotation: str = "NONE"
) -> Tuple[int, int, int]:
    """Exact port of `PositionUtils.getTransformedBlockPos` (`PositionUtils.java:748-780`).
    Mirrors FIRST, then rotates around `(0, 0, 0)`.
    """
    mir = normalize_mirror(mirror)
    rot = normalize_rotation(rotation)
    if mir == "LEFT_RIGHT":
        z = -z
    elif mir == "FRONT_BACK":
        x = -x

    if rot == "CLOCKWISE_90":
        return (-z, y, x)
    if rot == "COUNTERCLOCKWISE_90":
        return (z, y, -x)
    if rot == "CLOCKWISE_180":
        return (-x, y, -z)
    return (x, y, z)


def transform_entity_pos(
    x: float, y: float, z: float, mirror: str = "NONE", rotation: str = "NONE"
) -> Tuple[float, float, float]:
    """Exact port of `PositionUtils.getTransformedPosition` (`PositionUtils.java:875-905`)."""
    mir = normalize_mirror(mirror)
    rot = normalize_rotation(rotation)
    if mir == "LEFT_RIGHT":
        z = 1.0 - z
    elif mir == "FRONT_BACK":
        x = 1.0 - x

    if rot == "CLOCKWISE_90":
        return (1.0 - z, y, x)
    if rot == "COUNTERCLOCKWISE_90":
        return (z, y, 1.0 - x)
    if rot == "CLOCKWISE_180":
        return (1.0 - x, y, 1.0 - z)
    return (x, y, z)


def transform_yaw(yaw: float, mirror: str = "NONE", rotation: str = "NONE") -> float:
    mir = normalize_mirror(mirror)
    rot = normalize_rotation(rotation)
    y = float(yaw) % 360.0
    if mir == "LEFT_RIGHT":
        y = (180.0 - y) % 360.0
    elif mir == "FRONT_BACK":
        y = (-y) % 360.0
    y = (y + _ROT_STEPS[rot] * 90.0) % 360.0
    return y


def _mirror_single_state(short_id: str, props: Dict[str, str], mir: str) -> Dict[str, str]:
    if mir == "NONE" or not props:
        return dict(props)
    p = dict(props)
    dir_map = _CARD_MIR_LR if mir == "LEFT_RIGHT" else _CARD_MIR_FB

    # 1. MixinChestBlock fix: double chest mirroring (`BlockUtils.java:27-52`)
    if "chest" in short_id and "type" in p and p["type"] in ("left", "right"):
        p["type"] = "right" if p["type"] == "left" else "left"
        if "facing" in p and p["facing"] in dir_map:
            p["facing"] = dir_map[p["facing"]]
        return p

    # 2. MixinStairsBlock fix (`MixinStairsBlock.java:28-70`): exact corner stair mirroring
    if short_id.endswith("_stairs") and "facing" in p:
        facing = p["facing"]
        shape = p.get("shape", "straight")
        swap_lr = {
            "inner_left": "inner_right",
            "inner_right": "inner_left",
            "outer_left": "outer_right",
            "outer_right": "outer_left",
            "straight": "straight",
        }
        p["facing"] = dir_map.get(facing, facing)
        if shape in swap_lr and shape != "straight":
            # Any mirror across either X or Z flips handedness of corner stairs:
            # - If mirroring perpendicular to facing, facing stays same & left<->right swap.
            # - If mirroring parallel to facing, facing reverses AND outer/inner left<->right swap!
            p["shape"] = swap_lr[shape]
        return p

    # 3. Doors: mirroring flips hinge (`left` <-> `right`)
    if "hinge" in p and p["hinge"] in ("left", "right"):
        p["hinge"] = "right" if p["hinge"] == "left" else "left"

    # 4. Standard `facing`
    if "facing" in p and p["facing"] in dir_map:
        p["facing"] = dir_map[p["facing"]]

    # 5. Crafter / Jigsaw `orientation` (`down_east`, `north_up`, etc.)
    if "orientation" in p and "_" in p["orientation"]:
        a, b = p["orientation"].split("_", 1)
        p["orientation"] = f"{dir_map.get(a, a)}_{dir_map.get(b, b)}"

    # 6. Cardinal side properties (`north`, `south`, `east`, `west` on walls/fences/panes/vines/redstone)
    if mir == "LEFT_RIGHT" and ("north" in p or "south" in p):
        n_val, s_val = p.get("north"), p.get("south")
        if s_val is not None:
            p["north"] = s_val
        if n_val is not None:
            p["south"] = n_val
    elif mir == "FRONT_BACK" and ("east" in p or "west" in p):
        e_val, w_val = p.get("east"), p.get("west")
        if w_val is not None:
            p["east"] = w_val
        if e_val is not None:
            p["west"] = e_val

    # 7. Sign / Skull / Banner 16-angle `rotation`
    if "rotation" in p and p["rotation"].isdigit():
        r = int(p["rotation"]) % 16
        if mir == "LEFT_RIGHT":
            p["rotation"] = str((8 - r) % 16)
        elif mir == "FRONT_BACK":
            p["rotation"] = str((-r) % 16)

    # 8. Rail `shape` mirroring
    if "shape" in p and "rail" in short_id:
        sh = p["shape"]
        if mir == "LEFT_RIGHT":
            rail_lr = {
                "ascending_north": "ascending_south",
                "ascending_south": "ascending_north",
                "south_east": "north_east",
                "south_west": "north_west",
                "north_west": "south_west",
                "north_east": "south_east",
            }
            p["shape"] = rail_lr.get(sh, sh)
        elif mir == "FRONT_BACK":
            rail_fb = {
                "ascending_east": "ascending_west",
                "ascending_west": "ascending_east",
                "south_east": "south_west",
                "south_west": "south_east",
                "north_west": "north_east",
                "north_east": "north_west",
            }
            p["shape"] = rail_fb.get(sh, sh)

    return p


def _rotate_single_step_cw(short_id: str, props: Dict[str, str]) -> Dict[str, str]:
    p = dict(props)
    if "facing" in p and p["facing"] in _CARD_CW:
        p["facing"] = _CARD_CW[p["facing"]]
    if "axis" in p:
        if p["axis"] == "x":
            p["axis"] = "z"
        elif p["axis"] == "z":
            p["axis"] = "x"
    if "orientation" in p and "_" in p["orientation"]:
        a, b = p["orientation"].split("_", 1)
        p["orientation"] = f"{_CARD_CW.get(a, a)}_{_CARD_CW.get(b, b)}"
    if any(d in p for d in ("north", "east", "south", "west")):
        orig = {d: p[d] for d in ("north", "east", "south", "west") if d in p}
        for src, dst in _CARD_CW.items():
            if src in orig:
                p[dst] = orig[src]
    if "rotation" in p and p["rotation"].isdigit():
        p["rotation"] = str((int(p["rotation"]) + 4) % 16)
    if "shape" in p and "rail" in short_id:
        rail_cw = {
            "north_south": "east_west",
            "east_west": "north_south",
            "ascending_north": "ascending_east",
            "ascending_east": "ascending_south",
            "ascending_south": "ascending_west",
            "ascending_west": "ascending_north",
            "south_east": "south_west",
            "south_west": "north_west",
            "north_west": "north_east",
            "north_east": "south_east",
        }
        p["shape"] = rail_cw.get(p["shape"], p["shape"])
    return p


def transform_blockstate(
    name: str,
    props: Dict[str, str],
    main_mirror: str = "NONE",
    main_rotation: str = "NONE",
    sub_mirror: str = "NONE",
    sub_rotation: str = "NONE",
) -> Dict[str, str]:
    """Exact port of `SchematicPlacingUtils.java:191-202, 278-281` two-level blockstate transform
    (including `MixinRailBlocks` 180-degree straight rail fix).
    """
    if not props:
        return {}
    short_id = name.split(":", 1)[-1]
    m_main = normalize_mirror(main_mirror)
    r_main = normalize_rotation(main_rotation)
    m_sub = normalize_mirror(sub_mirror)
    r_sub = normalize_rotation(sub_rotation)

    # Swap subMirror axis when mainRotation is 90° or 270° (`SchematicPlacingUtils.java:194-199`)
    if m_sub != "NONE" and r_main in ("CLOCKWISE_90", "COUNTERCLOCKWISE_90"):
        m_sub = "LEFT_RIGHT" if m_sub == "FRONT_BACK" else "FRONT_BACK"

    p = dict(props)
    if m_main != "NONE":
        p = _mirror_single_state(short_id, p, m_main)
    if m_sub != "NONE":
        p = _mirror_single_state(short_id, p, m_sub)

    r_comb = combine_rotations(r_main, r_sub)
    steps = _ROT_STEPS[r_comb]
    # Note: applying _rotate_single_step_cw twice for CW_180 maps `north_south -> east_west -> north_south`,
    # naturally satisfying MixinRailBlocks' fix where CW_180 leaves straight rails unchanged!
    for _ in range(steps):
        p = _rotate_single_step_cw(short_id, p)
    return p

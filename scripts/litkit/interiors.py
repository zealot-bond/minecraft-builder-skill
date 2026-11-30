"""Polished Minecraft Interior Furnishing Kit (`litkit.interiors`).

Ensures "house models with interior fully polished" ALWAYS produces warm, lived-in,
voxel-detailed rooms (parquet floors, woven rugs, beds with nightstands, kitchenettes,
dining tables, bookshelves/lecterns, rafters & chandeliers) — NEVER empty hollow boxes!
"""

from __future__ import annotations

from typing import Optional, Tuple

from .registry import DIR_DELTA, OPPOSITE_DIR
from .schematic import SubRegion


def lay_parquet_and_rug(
    reg: SubRegion,
    x1: int, y_floor: int, z1: int,
    x2: int, z2: int,
    plank_a: str = "cherry_planks",
    plank_b: str = "stripped_birch_log",
    rug_primary: Optional[str] = "pink_carpet",
    rug_border: Optional[str] = "white_carpet",
) -> None:
    """Lay alternating hardwood parquet at `y_floor` + optional centered woven carpet rug at `y_floor + 1`."""
    lx, hx = min(x1, x2), max(x1, x2)
    lz, hz = min(z1, z2), max(z1, z2)
    for z in range(lz, hz + 1):
        for x in range(lx, hx + 1):
            if ((x + z) % 2) == 0:
                reg.set(x, y_floor, z, plank_a)
            else:
                reg.set(x, y_floor, z, plank_b, axis="x" if plank_b.endswith("_log") else "y")

    if rug_primary and (hx - lx) >= 5 and (hz - lz) >= 5:
        rx1, rx2 = lx + 2, hx - 2
        rz1, rz2 = lz + 2, hz - 2
        for z in range(rz1, rz2 + 1):
            for x in range(rx1, rx2 + 1):
                on_edge = x in (rx1, rx2) or z in (rz1, rz2)
                reg.set_if_air(x, y_floor + 1, z, (rug_border or rug_primary) if on_edge else rug_primary)


def furnish_bed_nook(
    reg: SubRegion,
    x: int, y: int, z: int,
    facing: str = "north",
    color: str = "pink",
    wood: str = "cherry",
    double_bed: bool = True,
) -> None:
    """Place a cozy single or double bed (`foot` at `(x,y,z)`, `head` toward `facing`)
    with flanking barrel/slab nightstands, potted cherry sapling, and warm candles!
    """
    lat = "east" if facing in ("north", "south") else "south"
    lx, _, lz = DIR_DELTA[lat]
    fx, _, fz = DIR_DELTA[facing]

    reg.set_bed(x, y, z, color=color, facing=facing)
    if double_bed:
        reg.set_bed(x + lx, y, z + lz, color=color, facing=facing)

    # Flanking nightstands beside bed heads
    hx1, hz1 = x + fx - lx, z + fz - lz
    hx2, hz2 = x + fx + lx * (2 if double_bed else 1), z + fz + lz * (2 if double_bed else 1)
    if reg.in_bounds(hx1, y + 1, hz1):
        reg.set(hx1, y, hz1, "barrel", facing="up")
        reg.set(hx1, y + 1, hz1, "potted_cherry_sapling")
    if reg.in_bounds(hx2, y + 1, hz2):
        reg.set(hx2, y, hz2, f"{wood}_planks")
        reg.set(hx2, y + 1, hz2, "pink_candle", candles="3", lit="true")


def furnish_dining_table(
    reg: SubRegion,
    cx: int, y: int, cz: int,
    wood: str = "cherry",
    carpet: str = "white_carpet",
) -> None:
    """3x1 dining / tea table with fence supports, carpet tablecloth, chairs, and lantern/cake."""
    for dx in (-1, 0, 1):
        reg.set(cx + dx, y, cz, f"{wood}_fence")
        reg.set(cx + dx, y + 1, cz, carpet)
    # Chairs on North & South sides (`facing` away from table so stair backrest is on outside!)
    reg.set(cx - 1, y, cz - 1, f"{wood}_stairs", facing="north", half="bottom")
    reg.set(cx + 1, y, cz - 1, f"{wood}_stairs", facing="north", half="bottom")
    reg.set(cx - 1, y, cz + 1, f"{wood}_stairs", facing="south", half="bottom")
    reg.set(cx + 1, y, cz + 1, f"{wood}_stairs", facing="south", half="bottom")
    # Solid center pedestal block so a warm lantern or cake can sit in the middle
    reg.set(cx, y, cz, f"stripped_{wood}_log", axis="y")
    reg.set(cx, y + 1, cz, "cake", bites="0")


def furnish_kitchenette(
    reg: SubRegion,
    x_start: int, y: int, z_start: int,
    along_axis: str = "x",
    wall_side: str = "north",
) -> None:
    """4-block cozy kitchen / bakery counter (`smoker`, `water_cauldron` sink, `polished_diorite` counter, `barrel`s)."""
    dx, dz = (1, 0) if along_axis == "x" else (0, 1)
    out_face = OPPOSITE_DIR[wall_side]
    reg.set(x_start, y, z_start, "smoker", facing=out_face, lit="true")
    reg.set(x_start + dx, y, z_start + dz, "water_cauldron", level="3")
    reg.set(x_start + dx * 2, y, z_start + dz * 2, "smooth_quartz")
    reg.set(x_start + dx * 2, y + 1, z_start + dz * 2, "flower_pot")
    reg.set_container(x_start + dx * 3, y, z_start + dz * 3, "barrel", facing=out_face)
    # Overhead spice/storage shelf
    for i in range(4):
        reg.set(x_start + dx * i, y + 2, z_start + dz * i, "cherry_slab", type="top")


def furnish_study_wall(
    reg: SubRegion,
    x_start: int, y: int, z_start: int,
    along_axis: str = "x",
    facing_room: str = "south",
    length: int = 4,
) -> None:
    """Rich bookcase & lectern wall."""
    dx, dz = (1, 0) if along_axis == "x" else (0, 1)
    for i in range(length):
        bx, bz = x_start + dx * i, z_start + dz * i
        reg.set(bx, y, bz, "bookshelf" if i % 2 == 0 else "chiseled_bookshelf", **({} if i % 2 == 0 else {"facing": facing_room}))
        reg.set(bx, y + 1, bz, "chiseled_bookshelf" if i % 2 == 0 else "bookshelf", **({"facing": facing_room} if i % 2 == 0 else {}))
        reg.set(bx, y + 2, bz, "cherry_slab", type="bottom")
    fdx, _, fdz = DIR_DELTA[facing_room]
    reg.set_if_air(x_start + dx + fdx, y, z_start + dz + fdz, "lectern", facing=OPPOSITE_DIR[facing_room])


def hang_chandelier(
    reg: SubRegion,
    cx: int, y_ceiling: int, cz: int,
    wood: str = "cherry",
) -> None:
    """Warm timber-cross chandelier hanging beneath a solid ceiling block at `y_ceiling`."""
    reg.set(cx, y_ceiling - 1, cz, "iron_chain", axis="y")
    reg.set(cx, y_ceiling - 2, cz, "pearlescent_froglight", axis="y")
    for dx, dz, fc in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")):
        reg.set_if_air(cx + dx, y_ceiling - 2, cz + dz, f"{wood}_trapdoor", facing=fc, half="bottom", open="true")
    reg.set(cx, y_ceiling - 3, cz, "lantern", hanging="true")

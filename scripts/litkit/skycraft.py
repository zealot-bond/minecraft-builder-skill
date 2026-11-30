"""Skycraft & Aerial Voxel Sculptures (`litkit.skycraft`):
- Fluffy Multi-Puff Volumetric Clouds (`volumetric_cloud`)
- Raised Boarding Launch Pad (`balloon_launchpad`) + Teardrop Hot-Air Balloon (`hot_air_balloon`)
- Detailed Small Propeller Biplane (`small_biplane`)

Designed for `sky_object=True` Litematica SubRegions so aerial features look sculpted
for Minecraft's 1m³ voxel grid while ground architecture keeps strict 0-floating verification!
"""

from __future__ import annotations

import math
from typing import Set, Tuple

from .arch import hash01
from .organics import revolve_profile
from .schematic import SubRegion


def volumetric_cloud(
    reg: SubRegion,
    cx: int,
    cy: int,
    cz: int,
    scale: float = 1.0,
    pink_tinted: bool = False,
    seed: int = 601,
) -> None:
    """Build a billowy multi-puff sunlit white cumulus cloud (`white_wool` + `snow_block` +
    soft `white_stained_glass` wispy fringes — ZERO falling concrete_powder blocks!).
    """
    puffs = [
        (0.0, 0.0, 0.0, 6.2, 2.5, 4.4),
        (-4.5, -0.4, 0.8, 4.8, 2.1, 3.6),
        (4.8, -0.3, -0.6, 5.0, 2.2, 3.8),
        (-1.8, 1.4, -0.8, 4.2, 2.4, 3.2),
        (2.2, 1.6, 0.9, 3.8, 2.2, 3.0),
        (0.4, -0.6, 3.2, 4.0, 1.8, 3.0),
    ]
    for px_o, py_o, pz_o, rx0, ry0, rz0 in puffs:
        px = cx + px_o * scale
        py = cy + py_o * scale
        pz = cz + pz_o * scale
        rx, ry, rz = rx0 * scale, ry0 * scale, rz0 * scale
        irx, iry, irz = int(math.ceil(rx)), int(math.ceil(ry)), int(math.ceil(rz))
        icx, icy, icz = int(round(px)), int(round(py)), int(round(pz))

        for dy in range(-iry, iry + 1):
            if dy < -int(math.ceil(ry * 0.65)):
                continue
            for dz in range(-irz, irz + 1):
                for dx in range(-irx, irx + 1):
                    d = (dx / rx) ** 2 + (dy / ry) ** 2 + (dz / rz) ** 2
                    if d > 1.0:
                        continue
                    wx, wy, wz = icx + dx, icy + dy, icz + dz
                    rnd = hash01(wx, wy, wz, seed)
                    if d > 0.76:
                        if rnd < 0.35:
                            continue
                        glass = "pink_stained_glass" if (pink_tinted and dy <= 0 and rnd < 0.5) else "white_stained_glass"
                        reg.set_if_air(wx, wy, wz, glass)
                    else:
                        if pink_tinted and dy <= -1:
                            blk = "pink_wool" if rnd < 0.45 else "white_wool"
                        elif dy >= 1:
                            blk = "snow_block" if rnd < 0.55 else "white_wool"
                        else:
                            blk = "white_wool" if rnd < 0.78 else "snow_block"
                        reg.set(wx, wy, wz, blk)


def balloon_launchpad(
    reg: SubRegion,
    cx: int,
    y_ground: int,
    cz: int,
    radius: int = 8,
) -> Set[Tuple[int, int]]:
    """Build an elevated (`y_ground + 1`) circular stone & cherry-timber Hot Air Balloon Launch Pad
    with smooth `cherry_slab` perimeter steps, target medallion, 4 mooring bollards, fuel barrels,
    windsock mast, and warm boarding lanterns! Returns reserved `(x, z)` footprint.
    """
    reserved: Set[Tuple[int, int]] = set()
    deck_y = y_ground + 1

    for dz in range(-(radius + 2), radius + 3):
        for dx in range(-(radius + 2), radius + 3):
            wx, wz = cx + dx, cz + dz
            if not reg.in_bounds(wx, deck_y + 6, wz):
                continue
            d = math.hypot(dx, dz)
            if d > radius + 1.4:
                continue
            reserved.add((wx, wz))
            reg.fill(wx, deck_y, wz, wx, deck_y + 5, wz, "air")

            if radius < d <= radius + 1.25:
                # Smooth 0.5-block boarding step ring all the way around!
                reg.set(wx, deck_y, wz, "cherry_slab", type="bottom")
            elif d <= radius:
                if d <= 1.6:
                    reg.set(wx, deck_y, wz, "pearlescent_froglight", axis="y")
                elif 3.2 <= d <= 4.3:
                    reg.set(wx, deck_y, wz, "pink_terracotta")
                elif d >= radius - 1.1:
                    reg.set(wx, deck_y, wz, "stripped_cherry_wood", axis="y")
                elif abs(dx) <= 1 or abs(dz) <= 1:
                    reg.set(wx, deck_y, wz, "smooth_quartz")
                else:
                    reg.set(wx, deck_y, wz, "calcite")

    # 4 Corner Mooring Bollards + Lanterns
    for sdx, sdz in ((-5, -5), (5, -5), (-5, 5), (5, 5)):
        bx, bz = cx + sdx, cz + sdz
        reg.set(bx, deck_y + 1, bz, "stripped_cherry_log", axis="y")
        reg.set(bx, deck_y + 2, bz, "lantern", hanging="false")

    # Fuel / Ballast Crates + Pink Windsock Mast on NW edge of deck
    reg.set_container(cx - 6, deck_y + 1, cz - 2, "barrel", facing="up")
    reg.set_container(cx - 6, deck_y + 1, cz - 1, "barrel", facing="east")
    reg.set(cx - 6, deck_y + 2, cz - 2, "pink_candle", candles="4", lit="true")

    mx, mz = cx + 6, cz - 3
    for my in range(deck_y + 1, deck_y + 6):
        reg.set(mx, my, mz, "cherry_fence")
    reg.set(mx + 1, deck_y + 5, mz, "pink_wool")
    reg.set(mx + 2, deck_y + 5, mz, "white_wool")
    reg.set(mx + 3, deck_y + 5, mz, "pink_stained_glass")

    return reserved


def hot_air_balloon(
    reg: SubRegion,
    cx: int,
    y_basket: int,
    cz: int,
    scale: float = 1.0,
) -> None:
    """Sculpt a true teardrop Hot-Air Balloon actively rising into the sky:
    - Woven `5x4x5` timber & trapdoor passenger gondola with sandbags & boarding gate
    - 4 `iron_chain` rigging lines up to the burner ring + roaring `campfire` & `shroomlight` flame
    - Revolved pear-shaped balloon envelope (`12` vertical gores in `pink_wool`, `white_wool`,
      `pink_concrete`, and `magenta_terracotta` + gold trim equator!).
    """
    # 1. Wicker Gondola Basket (`cx-2..cx+2, y_basket..y_basket+2, cz-2..cz+2`)
    for z in range(cz - 2, cz + 3):
        for x in range(cx - 2, cx + 3):
            on_rim = x in (cx - 2, cx + 2) or z in (cz - 2, cz + 2)
            reg.set(x, y_basket, z, "stripped_spruce_wood" if on_rim else "spruce_planks")
            if on_rim:
                reg.set(x, y_basket + 1, z, "cherry_planks" if (x in (cx - 2, cx + 2) and z in (cz - 2, cz + 2)) else "spruce_stairs", **({} if (x in (cx - 2, cx + 2) and z in (cz - 2, cz + 2)) else {
                    "facing": ("north" if z == cz - 2 else ("south" if z == cz + 2 else ("west" if x == cx - 2 else "east"))),
                    "half": "top",
                }))
                reg.set(x, y_basket + 2, z, "cherry_fence" if (x in (cx - 2, cx + 2) and z in (cz - 2, cz + 2)) else "cherry_trapdoor", **({} if (x in (cx - 2, cx + 2) and z in (cz - 2, cz + 2)) else {
                    "facing": ("north" if z == cz - 2 else ("south" if z == cz + 2 else ("west" if x == cx - 2 else "east"))),
                    "half": "bottom",
                    "open": "true",
                }))

    # Exterior sandbag barrels & slack trailing mooring line (shows dynamic liftoff motion!)
    reg.set(cx - 1, y_basket + 1, cz - 1, "barrel", facing="up")
    for dy_trail in range(1, 5):
        reg.set(cx + 2, y_basket - dy_trail, cz + 2, "iron_chain", axis="y")

    # 2. Rigging Chains (`y_basket+3 .. y_throat`) & Roaring Burner
    y_throat = y_basket + 6
    for rdx, rdz in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
        for ry in range(y_basket + 3, y_throat + 1):
            reg.set(cx + rdx, ry, cz + rdz, "iron_chain", axis="y")

    # Central burner frame suspended at `y_throat - 1`
    reg.fill(cx - 2, y_throat, cz - 2, cx + 2, y_throat, cz + 2, "air")
    for bdx in (-2, 2):
        reg.set(cx + bdx, y_throat, cz, "stripped_cherry_wood", axis="x")
    for bdz in (-2, 2):
        reg.set(cx, y_throat, cz + bdz, "stripped_cherry_wood", axis="z")
    reg.set(cx, y_throat - 1, cz, "hopper", facing="down")
    reg.set(cx, y_throat, cz, "campfire", lit="true", signal_fire="false")
    reg.set(cx, y_throat + 1, cz, "shroomlight")

    # 3. Teardrop / Pear-Shaped Envelope (`y_throat + 1 .. y_throat + 19`)
    profile = [
        (0.0, 2.8 * scale),
        (2.0, 4.6 * scale),
        (5.0, 6.8 * scale),
        (8.5, 8.4 * scale),
        (11.5, 8.6 * scale),
        (14.5, 7.6 * scale),
        (17.0, 5.4 * scale),
        (18.5, 2.8 * scale),
        (19.2, 0.0),
    ]

    def gore_selector(wx: int, wy: int, wz: int) -> str:
        rel_y = wy - (y_throat + 1)
        if rel_y in (8, 9):
            return "gold_block" if (wx + wz) % 3 == 0 else "pink_concrete"
        ang = math.atan2(wz - cz, wx - cx)
        gore = int(((ang + math.pi) / (2.0 * math.pi)) * 12.0) % 4
        return ("pink_wool", "white_wool", "pink_concrete", "cherry_planks")[gore]

    revolve_profile(
        reg, cx=cx, y_base=y_throat + 1, cz=cz,
        profile_yr=profile,
        block=gore_selector,
        hollow=True,
        wall_thickness=1.35,
    )
    # Open throat mouth at bottom of envelope so burner glow shines inside
    for dz in range(-1, 2):
        for dx in range(-1, 2):
            reg.set(cx + dx, y_throat + 1, cz + dz, "air")


def small_biplane(
    reg: SubRegion,
    cx: int,
    cy: int,
    cz: int,
    heading_positive_x: bool = True,
) -> None:
    """Sculpt a crisp Minecraft-scale Small Propeller Biplane (`19` blocks long, `19` blocks wingspan):
    - Tapered `smooth_quartz` + `pink_terracotta` + `cherry` fuselage
    - Swept upper parasol wing & lower wing braced by `cherry_fence` interplane struts
    - Radial engine nose + 4-blade spinning propeller + `tinted_glass` cockpit + pilot seat
    - Vertical fin, horizontal tailplane, wingtip navigation lights & contrail puffs!
    """
    sgn = 1 if heading_positive_x else -1
    fwd = "east" if sgn > 0 else "west"
    aft = "west" if sgn > 0 else "east"

    # 1. Fuselage (`u = -8` tail to `+7` nose along X)
    for u in range(-8, 8):
        fx = cx + u * sgn
        if u <= -5:
            # Tapered empennage tailcone
            reg.set(fx, cy, cz, "pink_terracotta")
            reg.set(fx, cy + 1, cz, "smooth_quartz_slab", type="bottom")
        elif -4 <= u <= 3:
            # Main cabin fuselage (`3` wide at `u=-1..2`)
            reg.fill(fx, cy, cz - 1, fx, cy, cz + 1, "pink_concrete")
            reg.set(fx, cy - 1, cz, "smooth_quartz_slab", type="top")
            if -1 <= u <= 1:
                # Open/glazed cockpit bay
                reg.set(fx, cy + 1, cz - 1, "cherry_trapdoor", facing="north", half="bottom", open="true")
                reg.set(fx, cy + 1, cz + 1, "cherry_trapdoor", facing="south", half="bottom", open="true")
            else:
                reg.fill(fx, cy + 1, cz - 1, fx, cy + 1, cz + 1, "smooth_quartz")
        else:
            # Forward engine cowling (`u = 4..7`)
            reg.fill(fx, cy, cz - 1, fx, cy + 1, cz + 1, "smooth_quartz" if u < 6 else "pink_terracotta")

    # Cockpit windscreen, pilot stair seat & control stick
    reg.set(cx + 2 * sgn, cy + 2, cz, "tinted_glass")
    reg.set(cx + 1 * sgn, cy + 2, cz - 1, "tinted_glass")
    reg.set(cx + 1 * sgn, cy + 2, cz + 1, "tinted_glass")
    reg.set(cx, cy + 1, cz, "cherry_stairs", facing=aft, half="bottom")
    reg.set(cx + 1 * sgn, cy + 1, cz, "lever", face="floor", facing=aft, powered="false")

    # 2. Radial Nose & 4-Blade Propeller (`u = 8`)
    nx = cx + 8 * sgn
    reg.set(nx, cy + 1, cz, "polished_deepslate")
    for dy, dz in ((1, 0), (2, 0), (-1, 0), (0, -1), (0, 1)):
        if (dy, dz) == (0, 0):
            continue
    # Crisp 5x5 cross propeller blades (`end_rod` + `birch_trapdoor`)
    for step in (1, 2):
        reg.set(nx, cy + 1 + step, cz, "end_rod", facing="up")
        reg.set(nx, cy + 1 - step, cz, "end_rod", facing="down")
        reg.set(nx, cy + 1, cz - step, "end_rod", facing="north")
        reg.set(nx, cy + 1, cz + step, "end_rod", facing="south")

    # 3. Lower Main Wing (`y = cy`) & Upper Parasol Biplane Wing (`y = cy + 3`)
    for z_off in range(-9, 10):
        wz = cz + z_off
        az = abs(z_off)
        if az >= 2:
            # Lower wing (`u = 0..3`)
            for u in (0, 1, 2, 3):
                wx = cx + u * sgn
                blk = "pink_concrete" if u in (1, 2) else "smooth_quartz_slab"
                if blk.endswith("_slab"):
                    reg.set(wx, cy, wz, blk, type="top")
                else:
                    reg.set(wx, cy, wz, blk)

        # Upper wing (`y = cy + 3`, spans complete `-9..+9` with pink chevron stripe!)
        for u in (1, 2, 3, 4):
            wx = cx + u * sgn
            if u in (2, 3) and az <= 8:
                reg.set(wx, cy + 3, wz, "pink_wool" if (az % 3 != 0) else "white_wool")
            else:
                reg.set(wx, cy + 3, wz, "smooth_quartz_slab", type="bottom")

    # Interplane `cherry_fence` wing struts & landing-gear floats/wheels underneath!
    for z_st in (-6, -2, 2, 6):
        for sy_s in (cy + 1, cy + 2):
            reg.set(cx + 2 * sgn, sy_s, cz + z_st, "cherry_fence")
    for z_wh in (-2, 2):
        reg.set(cx + 2 * sgn, cy - 1, cz + z_wh, "cherry_fence")
        reg.set(cx + 2 * sgn, cy - 2, cz + z_wh, "polished_blackstone")

    # Wingtip navigation lights (Port = Red `-Z`, Starboard = Green `+Z`)
    reg.set(cx + 2 * sgn, cy + 3, cz - 9, "sea_lantern")
    reg.set(cx + 2 * sgn, cy + 3, cz + 9, "sea_lantern")

    # 4. Vertical Tail Fin & Horizontal Stabilizers (`u = -8..-6`)
    for u_t, h_fin in ((-6, 2), (-7, 3), (-8, 4)):
        tx = cx + u_t * sgn
        for dy in range(1, h_fin + 1):
            reg.set(tx, cy + dy, cz, "pink_concrete" if dy < h_fin else "smooth_quartz_slab", **({} if dy < h_fin else {"type": "bottom"}))
    for z_tail in range(-4, 5):
        if z_tail == 0:
            continue
        reg.set(cx - 7 * sgn, cy + 1, cz + z_tail, "smooth_quartz_slab", type="top")
        reg.set(cx - 8 * sgn, cy + 1, cz + z_tail, "pink_terracotta")

    # Wispy contrail puffs behind tail (`u = -10..-13`)
    for trail_i, u_tr in enumerate((-10, -12, -14)):
        reg.set(cx + u_tr * sgn, cy + (trail_i % 2), cz + (trail_i - 1), "white_stained_glass")

#!/usr/bin/env python3
"""Showcase 01: Clockwork Astronomical Observatory (`29 x 38 x 29`).

Demonstrates:
- Multi-region Litematica composition (`plinth_and_library`, `clockwork_gallery`, `copper_dome_and_telescope`)
- Dithered vertical stone gradient + proud basalt/spruce pilasters (`+1 / 0 / -1` wall relief)
- Playable central spiral staircase (`headroom=3`) connecting ground astrolabe library to upper gallery
- Exterior copper clockwork `gear_wheel`s, revolved patina-copper dome, and angled refractor telescope
- Exports working `.litematic` (V7 with 120x120 preview) + Sponge `.schem` (V3) with `0` verifier errors!
"""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, "..", "..", "scripts"))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from litkit import LitematicaProject, arch, organics, verify_schematic  # noqa: E402


def build() -> LitematicaProject:
    proj = LitematicaProject(
        name="Clockwork Observatory",
        author="litkit-v3",
        description="Steampunk astronomical tower with copper dome, refractor telescope, clockwork gears & library.",
        mc_version="26.3",
    )

    # 1. SubRegion 1: Plinth & Ground Library (`y = 0..14`)
    base = proj.create_region("plinth_and_library", 29, 15, 29, position=(0, 0, 0))
    cx, cz = 14, 14
    stone_grad = arch.gradient(
        ["deepslate_tiles", "deepslate_bricks", "tuff_bricks", "andesite", "stone_bricks"],
        y_min=0, y_max=14,
    )
    floor_mix = arch.mix({"spruce_planks": 65, "dark_oak_planks": 25, "stripped_spruce_wood": 10}, seed=11)

    # Grounded octagonal masonry plinth (`y = 0..2`)
    for y in range(0, 3):
        r_plinth = 12.2 - y * 0.45
        for z in range(29):
            for x in range(29):
                if abs(x - cx) + abs(z - cz) * 0.42 <= r_plinth and abs(z - cz) + abs(x - cx) * 0.42 <= r_plinth:
                    base.set(x, y, z, stone_grad(x, y, z))

    # Octagonal library drum (`y = 3..14`)
    for y in range(3, 15):
        for z in range(29):
            for x in range(29):
                dx, dz = abs(x - cx), abs(z - cz)
                oct_d = max(dx, dz, (dx + dz) * 0.707)
                if y == 3 and oct_d <= 9.6:
                    base.set(x, y, z, floor_mix(x, y, z))
                elif 8.7 <= oct_d <= 9.8:
                    # Proud timber/basalt corner ribs on octagon vertices
                    if dx in (4, 9) and dz in (4, 9):
                        base.set(x, y, z, "polished_basalt", axis="y")
                    elif y == 14:
                        base.set(x, y, z, "stripped_dark_oak_log", axis="x" if dx < dz else "z")
                    else:
                        base.set(x, y, z, stone_grad(x, y, z))

    # South entrance steps & arched spruce doorway (`z = 24..27`)
    for step_i, sy in enumerate((0, 1, 2)):
        sz_row = 27 - step_i
        for x in range(cx - 2, cx + 3):
            base.fill(x, 0, sz_row, x, sy, sz_row, "deepslate_bricks")
            base.set(x, sy + 1 if sy < 2 else 3, sz_row, "deepslate_tile_stairs", facing="north", half="bottom")
    for z_clear in range(22, 26):
        base.fill(cx - 1, 4, z_clear, cx + 1, 7, z_clear, "air")
    base.set_door(cx, 4, 23, "spruce_door", facing="north", hinge="left")
    base.set_sign(cx + 2, 5, 24, ["Clockwork", "Observatory", "Est. 26.3", ""], wood="spruce", wall_facing="south", glowing=True)

    # Tall recessed stained-glass windows on N, E, W faces
    for wx, wz, f_dir in ((cx, 5, "north"), (5, cz, "west"), (23, cz, "east")):
        arch.framed_window(
            base, wx, 6, wz, facing=f_dir, width=3, height=6,
            glass="amber_stained_glass_pane".replace("amber_", "orange_"),
            sill_stair="deepslate_brick_stairs", header_stair="deepslate_brick_stairs",
            shutter_trapdoor="spruce_trapdoor",
        )

    # Interior bookshelves, lecterns & glowing lanterns along inner ring
    for off in (-6, -5, 5, 6):
        for y_bk in (4, 5, 6):
            base.set(cx + off, y_bk, 7, "bookshelf" if (off + y_bk) % 2 else "chiseled_bookshelf", **({} if (off + y_bk) % 2 else {"facing": "south"}))
    base.set(cx - 4, 4, 10, "lectern", facing="south")
    base.set(cx + 4, 4, 10, "cartography_table")
    arch.ceiling_beams(base, 6, 14, 6, 22, 22, beam_block="stripped_spruce_log", axis="x", spacing=5)
    for lx, lz in ((cx - 5, cz - 5), (cx + 5, cz - 5), (cx - 5, cz + 5), (cx + 5, cz + 5)):
        base.set(lx, 14, lz, "stripped_spruce_log", axis="x")
        base.set(lx, 13, lz, "iron_chain", axis="y")
        base.set(lx, 12, lz, "lantern", hanging="true")

    # Playable central spiral staircase (`y = 3..14`)
    arch.spiral_staircase(base, cx=cx, y_base=4, y_top=14, cz=cz, radius=3, newel_block="stripped_spruce_log", slab_block="spruce_slab", headroom=3)

    # 2. SubRegion 2: Upper Clockwork Gallery (`y = 15..23`)
    gal = proj.create_region("clockwork_gallery", 29, 9, 29, position=(0, 15, 0))
    gal_wall = arch.mix({"stone_bricks": 55, "tuff_bricks": 25, "andesite": 20}, seed=33)
    for y in range(0, 9):
        for z in range(29):
            for x in range(29):
                dx, dz = abs(x - cx), abs(z - cz)
                d = math.hypot(dx, dz)
                if y == 0 and 3.4 < d <= 10.2:
                    gal.set(x, y, z, "spruce_planks" if d <= 8.5 else "deepslate_tiles")
                elif y == 1 and 9.4 <= d <= 10.4:
                    # Exterior observation balcony balustrade
                    gal.set(x, y, z, "deepslate_brick_wall")
                elif 7.4 <= d <= 8.5 and y >= 1:
                    gal.set(x, y, z, "polished_deepslate" if y == 8 else gal_wall(x, y, z))

    # Continue spiral stair up through gallery (`y = 0..8` local => `15..23` world)
    arch.spiral_staircase(gal, cx=cx, y_base=0, y_top=8, cz=cz, radius=3, newel_block="stripped_spruce_log", slab_block="spruce_slab", headroom=3)

    # Twin exterior brass/copper clockwork gears mounted on East & West gallery walls!
    organics.gear_wheel(
        gal, cx=5, cy=4, cz=cz, plane="zy", radius=4,
        rim_block="waxed_copper_block", spoke_block="stripped_spruce_log",
        hub_block="chiseled_copper", tooth_block="waxed_cut_copper_slab", teeth=8,
    )
    organics.gear_wheel(
        gal, cx=23, cy=4, cz=cz, plane="zy", radius=4,
        rim_block="waxed_exposed_copper", spoke_block="stripped_spruce_log",
        hub_block="chiseled_copper", tooth_block="waxed_exposed_cut_copper_slab", teeth=8,
    )
    # Connect gear axles into tower masonry so zero tooth blocks float!
    gal.fill(5, 4, cz - 4, 7, 4, cz + 4, "stripped_spruce_log", axis="x")
    gal.fill(21, 4, cz - 4, 23, 4, cz + 4, "stripped_spruce_log", axis="x")

    for lx, lz in ((cx, cz - 6), (cx, cz + 6), (cx - 6, cz), (cx + 6, cz)):
        gal.set(lx, 7, lz, "lantern", hanging="true")
        gal.set(lx, 8, lz, "polished_deepslate")

    # 3. SubRegion 3: Patina Copper Dome & Refractor Telescope (`y = 24..37`)
    dome = proj.create_region("copper_dome_and_telescope", 29, 14, 29, position=(0, 24, 0))
    copper_patina = arch.gradient(
        ["waxed_copper_block", "waxed_exposed_copper", "waxed_weathered_copper", "waxed_oxidized_copper"],
        y_min=0, y_max=9, dither=0.4,
    )
    # Observatory floor (`d <= 8.6`) leaving a crescent stair stairwell on the North-West (`x < cx, z < cz`)
    for z in range(29):
        for x in range(29):
            d = math.hypot(x - cx, z - cz)
            in_stair_opening = (1.1 <= d <= 3.3) and (x <= cx) and (z < cz)
            if d <= 8.6 and not in_stair_opening:
                dome.set(x, 0, z, "dark_oak_planks")

    arch.dome_roof(
        dome, cx=cx, y_base=1, cz=cz, radius=8.6, height=9.2,
        shell_block=copper_patina, rib_block="deepslate_tiles", oculus_radius=0.0,
    )
    # Carve open astronomical viewing slit on the South-East quadrant (`z > cz, y = 3..8`)
    for dy in range(3, 9):
        for z in range(cz + 1, cz + 10):
            dome.fill(cx - 1, dy, z, cx + 1, dy, z, "air")

    # Central brass/copper Refractor Telescope mount + angled barrel protruding through the slit!
    dome.fill(cx - 1, 1, cz - 1, cx + 1, 2, cz + 1, "polished_deepslate")
    organics.spline_tube(
        dome,
        control_pts=[(cx, 3.0, cz - 2.0), (cx, 5.2, cz + 3.0), (cx, 8.2, cz + 10.0)],
        r_start=1.15,
        r_end=0.85,
        block=arch.mix({"waxed_copper_block": 70, "gold_block": 30}, seed=99),
    )
    dome.set(cx, 8, cz + 10, "sea_lantern")
    dome.set(cx, 11, cz, "deepslate_tile_wall")
    dome.set(cx, 12, cz, "lightning_rod", facing="up")

    return proj


def main() -> int:
    proj = build()
    ver = verify_schematic(proj)
    if not ver["ok"]:
        raise RuntimeError(f"Verification failed: {ver['errors']}")
    out = proj.export_all(os.path.join(HERE, "clockwork-observatory"))
    print("Built Clockwork Observatory:", out["litematic"]["path"], "&", out["schem"]["path"])
    print("Metrics:", ver["metrics"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Showcase 03: Sunken Dwarven Forge (`33 x 22 x 33`).

Demonstrates:
- Industrial underground hall thinking purely in Minecraft textures (`polished_basalt` columns,
  `blackstone` / `deepslate` / `tuff` strata, `anvil` + `hopper` + `grindstone` trip-hammers,
  overhead `iron_chain` gantry crane + glowing crucible)
- 100% leak-free contained molten `lava` smelting channels passing `fluid.containment`
- Exports working `.litematic` + `.schem` with `0` verifier errors!
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, "..", "..", "scripts"))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from litkit import LitematicaProject, arch, organics, verify_schematic  # noqa: E402


def build() -> LitematicaProject:
    proj = LitematicaProject(
        name="Sunken Dwarven Forge",
        author="litkit-v3",
        description="Subterranean basalt & copper dwarven foundry with molten lava channels, trip-hammers & gantry crane.",
        mc_version="26.3",
    )

    # 1. Foundry Floor & Molten Lava Channels (`y = 0..5`)
    floor = proj.create_region("foundry_floor_and_channels", 33, 6, 33, position=(0, 0, 0))
    slag_floor = arch.mix({
        "polished_deepslate": 42,
        "deepslate_tiles": 28,
        "blackstone": 18,
        "tuff_bricks": 12,
    }, seed=303)

    # Solid 3-block deep basalt/blackstone foundation so deep lava troughs are 100% sealed!
    floor.fill(0, 0, 0, 32, 2, 32, "polished_blackstone_bricks")
    for z in range(1, 32):
        for x in range(1, 32):
            floor.set(x, 3, z, slag_floor(x, 3, z))

    # Carve watertight molten lava channels (`y = 2` lava enclosed by `y = 1` solid & `y = 3` stone/stairs)
    # Two longitudinal channels at `x = 8` and `x = 24` (`z = 5..27`) + central cross-channel at `z = 10` (`x = 8..24`)
    for z in range(5, 28):
        for lx in (8, 24):
            floor.set(lx, 2, z, "lava")
            floor.set(lx, 3, z, "iron_bars")
            floor.set(lx - 1, 3, z, "polished_blackstone_brick_stairs", facing="west", half="bottom")
            floor.set(lx + 1, 3, z, "polished_blackstone_brick_stairs", facing="east", half="bottom")

    for x in range(8, 25):
        floor.set(x, 2, 10, "lava")
        floor.set(x, 3, 10, "air")
        floor.set(x, 3, 9, "polished_blackstone_brick_stairs", facing="north", half="bottom")
        floor.set(x, 3, 11, "polished_blackstone_brick_stairs", facing="south", half="bottom")
    # Walkable stone bridge slab across central lava channel (`x = 15..17, z = 9..11`)
    floor.fill(15, 3, 9, 17, 3, 11, "polished_deepslate")

    # 2. Vaulted Foundry Hall, Basalt Pillars & Mezzanine Walkways (`y = 4..21`)
    hall = proj.create_region("vaulted_hall_and_furnaces", 33, 18, 33, position=(0, 4, 0))
    wall_mix = arch.gradient(
        ["blackstone", "polished_blackstone_bricks", "deepslate_bricks", "tuff_bricks"],
        y_min=0, y_max=17,
    )
    arch.wall_box(
        hall, 1, 0, 1, 31, 16, 31,
        wall_block=wall_mix,
        corner_pillar="polished_basalt",
        top_beam="deepslate_tiles",
        clear_interior=True,
    )
    # Grand South Entrance Portal (`z = 31, x = 13..19`)
    arch.arch(
        hall, 13, 31, 19, 31, y_base=0, y_crown=7,
        block="polished_blackstone_bricks", stair_block="polished_blackstone_brick_stairs",
        slab_block="polished_blackstone_brick_slab", style="segmental", carve_opening=True,
    )

    # Mighty fluted basalt columns along `x = 5` and `x = 27` supporting mezzanine & ceiling ribs
    for pz in (6, 12, 18, 24):
        for px in (5, 27):
            arch.column(
                hall, px, 0, 15, pz,
                shaft="polished_basalt",
                base_stair="polished_blackstone_brick_stairs",
                capital_stair="polished_blackstone_brick_stairs",
            )

    # East & West industrial mezzanine catwalks (`y = 6`, i.e., 10 world Y) + playable straight stairs!
    hall.fill(2, 6, 4, 5, 6, 28, "deepslate_tiles")
    hall.fill(27, 6, 4, 30, 6, 28, "deepslate_tiles")
    for z in range(4, 29):
        hall.set(5, 7, z, "iron_bars")
        hall.set(27, 7, z, "iron_bars")
    arch.straight_staircase(hall, x_start=3, y_start=0, z_start=27, direction="north", rise=6, width=2, stair_block="deepslate_tile_stairs", headroom=4)
    arch.straight_staircase(hall, x_start=28, y_start=0, z_start=27, direction="north", rise=6, width=2, stair_block="deepslate_tile_stairs", headroom=4)

    # Twin Revolved Dwarven Blast Furnaces along the North foundry wall (`z = 5, x = 12 & 20`)
    furnace_skin = arch.mix({"polished_blackstone_bricks": 60, "waxed_copper_block": 25, "waxed_exposed_copper": 15}, seed=71)
    for fx in (12, 20):
        organics.revolve_profile(
            hall, cx=fx, y_base=0, cz=5,
            profile_yr=[(0, 3.2), (3, 3.0), (6, 2.4), (10, 1.8), (15, 1.5)],
            block=furnace_skin,
            hollow=True,
            wall_thickness=1.25,
        )
        hall.fill(fx - 1, 0, 4, fx + 1, 0, 6, "magma_block")
        hall.set(fx, 1, 5, "lava_cauldron")
        hall.set(fx, 1, 8, "blast_furnace", facing="south", lit="true")
        hall.set(fx, 2, 8, "iron_bars")

    # Mechanical Trip-Hammer Anvil Bays (`x = 12 & 20, z = 16`)
    for ax in (12, 20):
        hall.set(ax, 0, 16, "anvil", facing="east")
        hall.set(ax, 2, 16, "hopper", facing="down")
        hall.set(ax, 3, 16, "grindstone", face="ceiling", facing="south")
        hall.fill(ax, 4, 15, ax, 4, 17, "stripped_dark_oak_log", axis="z")
        hall.fill(ax, 0, 14, ax, 4, 14, "polished_basalt", axis="y")
        hall.fill(ax, 0, 18, ax, 4, 18, "polished_basalt", axis="y")
        hall.set_container(ax + 2, 0, 16, "barrel", facing="up", items=[(0, "raw_iron", 64), (1, "coal", 64)])

    # Overhead Gantry Crane Beam (`y = 13`, `z = 13`) + Suspended Glowing Molten Crucible!
    hall.fill(2, 13, 13, 30, 13, 13, "stripped_dark_oak_log", axis="x")
    hall.fill(2, 14, 13, 30, 14, 13, "rail", shape="east_west")
    for cy_chain in range(9, 13):
        hall.set(16, cy_chain, 13, "iron_chain", axis="y")
    # Suspended 3x3 Crucible (`x = 15..17, y = 7..8, z = 12..14`)
    hall.fill(15, 7, 12, 17, 8, 14, "polished_blackstone_bricks")
    hall.set(16, 8, 13, "shroomlight")
    hall.set(16, 6, 13, "hopper", facing="down")

    # Vaulted Industrial Ceiling Arches (`y = 15..17`) + Hanging Soul/Copper Lanterns
    for rz in (5, 11, 17, 23, 29):
        hall.fill(2, 16, rz, 30, 16, rz, "deepslate_tiles")
        for lx in (9, 16, 23):
            hall.set(lx, 15, rz, "iron_chain", axis="y")
            hall.set(lx, 14, rz, "lantern", hanging="true")
    hall.fill(1, 17, 1, 31, 17, 31, "deepslate_bricks")

    return proj


def main() -> int:
    proj = build()
    ver = verify_schematic(proj)
    if not ver["ok"]:
        raise RuntimeError(f"Verification failed: {ver['errors']}")
    out = proj.export_all(os.path.join(HERE, "sunken-dwarven-forge"))
    print("Built Sunken Dwarven Forge:", out["litematic"]["path"], "&", out["schem"]["path"])
    print("Metrics:", ver["metrics"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

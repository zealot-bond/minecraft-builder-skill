#!/usr/bin/env python3
"""Showcase 02: Gothic Reliquary Chapel (`39 x 34 x 31`).

Demonstrates:
- True Litematica parametric instancing & mirroring (`buttress_bay` built ONCE and instantiated
  6 times across North & South nave walls via `place_instance(..., mirror="LEFT_RIGHT")`!)
- Pointed lancet arches (`arch(..., style="pointed")`), quadripartite `rib_vault` nave ceiling,
  stained-glass rose window, steep 2:1 Gothic slate gable roof, and crossing flèche (`cone_spire`)
- Exports working `.litematic` + `.schem` with `0` verifier errors!
"""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, "..", "..", "scripts"))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from litkit import LitematicaProject, arch, verify_schematic  # noqa: E402


def build() -> LitematicaProject:
    proj = LitematicaProject(
        name="Gothic Reliquary Chapel",
        author="litkit-v3",
        description="Pointed-arch Gothic chapel with mirrored flying-buttress sub-regions, ribbed vaults & rose window.",
        mc_version="26.3",
    )

    # 1. Main Nave & Sanctuary (`39 x 18 x 31` at `y = 0..17`)
    nave = proj.create_region("nave_and_sanctuary", 39, 18, 31, position=(0, 0, 0))
    wall_grad = arch.gradient(
        ["deepslate_bricks", "tuff_bricks", "andesite", "stone_bricks", "calcite"],
        y_min=0, y_max=16, dither=0.35,
    )
    aisle_floor = arch.mix({"polished_deepslate": 50, "polished_andesite": 50}, seed=7)

    # Stepped stone podium (`y = 0..1`) acrossnave footprint (`x=3..35, z=5..25`)
    nave.fill(2, 0, 4, 36, 0, 26, "deepslate_tiles")
    nave.fill(3, 1, 5, 35, 1, 25, "polished_deepslate")
    arch.floor_plate(nave, 5, 1, 8, 33, 22, fill_block=aisle_floor, border_block="deepslate_tiles")

    # Nave exterior walls (`x=4..34, z=7..23, y=2..15`)
    arch.wall_box(
        nave, 4, 2, 7, 34, 15, 23,
        wall_block=wall_grad,
        corner_pillar="polished_basalt",
        base_trim="chiseled_deepslate",
        top_beam="deepslate_tiles",
        proud_pillars=True,
    )

    # West entrance portal (`x = 4, z = 12..18`) + Rose Window above (`y = 9..14`)
    arch.arch(
        nave, 4, 12, 4, 18, y_base=2, y_crown=8,
        block="deepslate_bricks", stair_block="deepslate_brick_stairs",
        slab_block="deepslate_brick_slab", style="pointed", carve_opening=True,
    )
    # Recessed oak double door inside portal vestibule
    nave.fill(5, 2, 13, 5, 6, 17, "stone_bricks")
    nave.set_door(5, 2, 14, "dark_oak_door", facing="east", hinge="left")
    nave.set_door(5, 2, 16, "dark_oak_door", facing="east", hinge="right")
    nave.set(5, 2, 15, "chiseled_stone_bricks")
    nave.set(5, 3, 15, "chiseled_stone_bricks")
    # West entry steps
    for sx_step, top_y in ((1, 0), (2, 1), (3, 1)):
        nave.fill(sx_step, 0, 12, sx_step, top_y, 18, "deepslate_tile_stairs" if sx_step in (1, 3) else "deepslate_tiles", **({"facing": "east", "half": "bottom"} if sx_step in (1, 3) else {}))

    # Circular Stained-Glass Rose Window (`x = 4, y = 9..14, z = 12..18`)
    for dy in range(-3, 4):
        for dz in range(-3, 4):
            r = math.hypot(dy, dz)
            if r <= 2.6:
                pane = "red_stained_glass_pane" if (abs(dy) + abs(dz)) % 2 == 0 else "purple_stained_glass_pane"
                if r <= 0.8:
                    pane = "yellow_stained_glass_pane"
                nave.set(4, 11 + dy, 15 + dz, pane)

    # Tall pointed lancet stained-glass windows along North (`z=7`) and South (`z=23`) bays
    for bx in (10, 18, 26):
        for wz, f_dir in ((7, "north"), (23, "south")):
            arch.framed_window(
                nave, bx, 4, wz, facing=f_dir, width=3, height=8,
                glass="cyan_stained_glass_pane" if bx != 18 else "magenta_stained_glass_pane",
                sill_stair="stone_brick_stairs", header_stair="stone_brick_stairs",
            )

    # Three quadripartite Gothic Ribbed Vault bays (`y = 12..16`) with hanging lanterns!
    for x0, x1 in ((5, 14), (14, 24), (24, 33)):
        arch.rib_vault(
            nave, x0, 8, x1, 22, y_spring=12, y_apex=16,
            rib_block="deepslate_bricks", web_block="calcite",
            boss_block="gilded_blackstone", lantern_hang="lantern",
        )

    # Interior dark-oak pews (`x = 8..22`), nave sconce lanterns & raised East Reliquary Altar (`x = 28..33`)
    for sx_l in (8, 14, 20, 26):
        for sz_w, f_in in ((8, "south"), (22, "north")):
            nave.set(sx_l, 6, sz_w, "stone_brick_wall")
            nave.set(sx_l, 7, sz_w, "lantern", hanging="false")
    for px in (9, 13, 17, 21):
        for z_range in (range(9, 13), range(18, 22)):
            for pz in z_range:
                nave.set(px, 2, pz, "dark_oak_stairs", facing="west", half="bottom")
    nave.fill(28, 2, 11, 33, 2, 19, "polished_blackstone_bricks")
    nave.fill(30, 3, 13, 32, 3, 17, "quartz_bricks")
    nave.set(31, 4, 15, "gold_block")
    nave.set(31, 5, 15, "amethyst_cluster", facing="up")
    nave.set(30, 4, 13, "yellow_candle", candles="4", lit="true")
    nave.set(30, 4, 17, "yellow_candle", candles="4", lit="true")
    nave.set_banner(33, 6, 12, color="purple", wall_facing="west", patterns=[("cross", "yellow")])
    nave.set_banner(33, 6, 18, color="purple", wall_facing="west", patterns=[("cross", "yellow")])

    # 2. Reusable Flying-Buttress Template SubRegion (`place=False`), instantiated 6x with Litematica Mirroring!
    bt_tpl = proj.create_region("buttress_bay_tpl", 3, 16, 6, position=(0, 0, 0), place=False)
    # Pier at `z = 0..1` (North outer pier), attaching to nave wall at `z = 5`
    bt_tpl.fill(0, 0, 0, 2, 0, 5, "deepslate_tiles")
    arch.flying_buttress(
        bt_tpl,
        pier_xz=(1, 1),
        wall_xz=(1, 5),
        y_base=1,
        y_spring=8,
        y_wall_attach=13,
        pier_block="stone_bricks",
        stair_block="stone_brick_stairs",
        slab_block="stone_brick_slab",
        pinnacle_wall="stone_brick_wall",
    )

    for idx, bx in enumerate((6, 14, 22)):
        proj.place_instance(f"buttress_north_{idx+1}", "buttress_bay_tpl", position=(bx, 0, 2), rotation="NONE", mirror="NONE")
        proj.place_instance(f"buttress_south_{idx+1}", "buttress_bay_tpl", position=(bx, 0, 28), rotation="NONE", mirror="LEFT_RIGHT")

    # 3. Steep Gothic Slate Gable Roof & Crossing Flèche Spire (`y = 16..33`)
    roof = proj.create_region("steep_roof_and_fleche", 39, 18, 31, position=(0, 16, 0))
    arch.gable_roof(
        roof, 4, 7, 34, 23, y_eave=0, ridge_axis="x",
        stair_block="deepslate_tile_stairs",
        slab_block="deepslate_tile_slab",
        ridge_block="deepslate_tiles",
        trim_stair="polished_blackstone_brick_stairs",
        trim_slab="polished_blackstone_brick_slab",
        gable_wall=wall_grad,
        overhang=1,
        pitch="standard",
    )
    # Slender Gothic Flèche Spire embedded cleanly into the roof ridge (`x = 19, z = 15`)
    arch.cone_spire(
        roof, cx=19, y_base=4, cz=15, base_radius=2.2, height=11,
        block=arch.mix({"waxed_oxidized_copper": 70, "deepslate_tiles": 30}, seed=55),
        finial_wall="deepslate_tile_wall", finial_rod="lightning_rod",
    )

    return proj


def main() -> int:
    proj = build()
    ver = verify_schematic(proj)
    if not ver["ok"]:
        raise RuntimeError(f"Verification failed: {ver['errors']}")
    out = proj.export_all(os.path.join(HERE, "gothic-reliquary-chapel"))
    print("Built Gothic Reliquary Chapel:", out["litematic"]["path"], "&", out["schem"]["path"])
    print("Metrics:", ver["metrics"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

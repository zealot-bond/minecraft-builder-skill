import os
import sys
import tempfile
import unittest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts"))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from litkit import LitematicaProject, load_schematic  # noqa: E402
from litkit.bitarray import pack_litematica_bits  # noqa: E402
from litkit.nbt_io import (  # noqa: E402
    TAG_COMPOUND,
    TagCompound,
    TagInt,
    TagList,
    TagLong,
    TagShort,
    read_nbt_file,
    write_nbt_file,
)


class TestLitematicaAndSchemIO(unittest.TestCase):
    def test_multi_region_litematic_v7_and_sponge_v3_v2_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            proj = LitematicaProject(name="Test Keep", author="UnitTester", mc_version="26.3")
            hall = proj.create_region("hall", 9, 8, 9, position=(0, 0, 0))
            hall.fill(0, 0, 0, 8, 0, 8, "stone_bricks")
            hall.set_door(4, 1, 0, "spruce_door", facing="south")
            hall.set_bed(2, 1, 6, color="red", facing="north")
            hall.set_sign(4, 3, 0, ["Grand Hall", "Est. 2026"], wood="spruce", wall_facing="north")
            hall.add_item_frame(6, 2, 0, facing="north", item_id="clock")

            # Mirrored tower template placed twice!
            tower = proj.create_region("tower_tpl", 5, 10, 5, position=(0, 0, 0), place=False)
            tower.fill(0, 0, 0, 4, 0, 4, "deepslate_bricks")
            tower.set(1, 1, 1, "stone_brick_stairs", facing="north", half="bottom", shape="outer_left")
            proj.place_instance("tower_west", "tower_tpl", position=(-5, 0, 2), rotation="NONE", mirror="NONE")
            proj.place_instance("tower_east", "tower_tpl", position=(9, 0, 2), rotation="NONE", mirror="FRONT_BACK")

            exports = proj.export_all(os.path.join(td, "keep"), schem_version=3, include_schem_v2=True, include_nbt=True)
            self.assertTrue(exports["roundtrip_verified"])

            # Inspect raw .litematic NBT invariants
            _, lit_raw = read_nbt_file(exports["litematic"]["path"])
            self.assertEqual(int(lit_raw["Version"]), 7)
            self.assertEqual(int(lit_raw["SubVersion"]), 1)
            self.assertEqual(int(lit_raw["MinecraftDataVersion"]), 5023)
            self.assertEqual(len(lit_raw["Metadata"]["PreviewImageData"]), 120 * 120)
            self.assertEqual(int(lit_raw["Metadata"]["RegionCount"]), 3)
            for rtag in lit_raw["Regions"].values():
                self.assertEqual(rtag["BlockStatePalette"][0]["Name"], "minecraft:air")
                # MC 26.3: ZERO `minecraft:bed` TileEntities allowed!
                for te in rtag["TileEntities"]:
                    self.assertNotEqual(te.get("id"), "minecraft:bed")

            # Inspect raw Sponge V3 .schem NBT invariants (`TAG_Short` Width/Height/Length + inner `Data.id`)
            _, v3_raw = read_nbt_file(exports["schem"]["path"])
            sch3 = v3_raw["Schematic"]
            self.assertIsInstance(sch3["Width"], TagShort)
            self.assertIsInstance(sch3["Height"], TagShort)
            self.assertIsInstance(sch3["Length"], TagShort)
            self.assertEqual(list(sch3["Offset"]), [0, 0, 0])
            self.assertGreaterEqual(len(sch3["Blocks"]["BlockEntities"]), 1)
            self.assertEqual(sch3["Blocks"]["BlockEntities"][0]["Data"]["id"], "minecraft:sign")

            # Inspect Sponge V2 .schem roundtrip
            v2_loaded = load_schematic(exports["schem_v2"]["path"])
            self.assertEqual(v2_loaded.flatten().non_air_blocks, proj.flatten().non_air_blocks)

    def test_negative_size_litematic_import(self):
        """Verify third-party `.litematic` files with negative `Size` axes load accurately."""
        with tempfile.TemporaryDirectory() as td:
            pal = TagList([
                TagCompound({"Name": "minecraft:air"}),
                TagCompound({"Name": "minecraft:gold_block"}),
            ], elem_type=TAG_COMPOUND)
            # 3x2x4 = 24 voxels, put gold_block at normalized (0,0,0) and (2,1,3)
            grid = [0] * 24
            grid[0] = 1
            grid[(1 * 4 + 3) * 3 + 2] = 1
            root = TagCompound({
                "MinecraftDataVersion": TagInt(5023),
                "Version": TagInt(7),
                "SubVersion": TagInt(1),
                "Metadata": TagCompound({
                    "Name": "NegBox",
                    "Author": "Litematica",
                    "Description": "",
                    "RegionCount": TagInt(1),
                    "TotalVolume": TagInt(24),
                    "TotalBlocks": TagInt(2),
                    "TimeCreated": TagLong(1000),
                    "TimeModified": TagLong(1000),
                    "EnclosingSize": TagCompound({"x": TagInt(3), "y": TagInt(2), "z": TagInt(4)}),
                }),
                "Regions": TagCompound({
                    "neg_region": TagCompound({
                        "Position": TagCompound({"x": TagInt(10), "y": TagInt(5), "z": TagInt(12)}),
                        "Size": TagCompound({"x": TagInt(-3), "y": TagInt(2), "z": TagInt(-4)}),
                        "BlockStatePalette": pal,
                        "BlockStates": pack_litematica_bits(grid, 2),
                        "TileEntities": TagList([], elem_type=TAG_COMPOUND),
                        "Entities": TagList([], elem_type=TAG_COMPOUND),
                        "PendingBlockTicks": TagList([], elem_type=TAG_COMPOUND),
                        "PendingFluidTicks": TagList([], elem_type=TAG_COMPOUND),
                    }),
                }),
            })
            fpath = os.path.join(td, "neg.litematic")
            write_nbt_file(fpath, root)

            loaded = load_schematic(fpath)
            reg = loaded.get_region("neg_region")
            # pos1=(10,5,12), size=(-3,2,-4) => endRel=(-2,1,-3) => pos2=(8,6,9) => min=(8,5,9)
            self.assertEqual(reg.position, (8, 5, 9))
            self.assertEqual((reg.sx, reg.sy, reg.sz), (3, 2, 4))
            self.assertEqual(reg.get(0, 0, 0), "gold_block")
            self.assertEqual(reg.get(2, 1, 3), "gold_block")


if __name__ == "__main__":
    unittest.main()

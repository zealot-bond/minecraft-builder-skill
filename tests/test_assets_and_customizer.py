from collections import Counter
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts"))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from litkit import LitematicaProject, assets  # noqa: E402
from litkit.registry import short_name  # noqa: E402


def _counts(reg):
    c = Counter()
    pal = reg.palette
    for v in reg.grid:
        if v != 0:
            c[short_name(pal[v][0])] += 1
    return c


class TestAssetsAndCustomizer(unittest.TestCase):
    def test_catalog_loads_and_excludes_showcase_baseplate(self):
        cat = assets.load_catalog()
        self.assertGreater(len(cat.get("assets", [])), 200)
        ids = {a["id"] for a in cat["assets"]}
        self.assertNotIn("trees_colossal/trees_colossal_01", ids)
        self.assertIn("houses/house_14", ids)
        self.assertIn("trees_oak/trees_oak_05", ids)
        self.assertIn("spawn_points/spawn_point_06", ids)
        self.assertIn("sky_islands", cat["categories"])

    def test_customize_asset_remaps_and_preserves_properties(self):
        h = assets.load_asset("houses/house_14")
        custom = assets.customize_asset(
            h,
            remap={"hay_block": "pink_terracotta", "spruce_stairs": "cherry_stairs"},
            rotation="CW_90",
        )
        counts = _counts(custom)
        self.assertNotIn("hay_block", counts)
        self.assertNotIn("spruce_stairs", counts)
        self.assertGreater(counts.get("pink_terracotta", 0), 50)
        self.assertGreater(counts.get("cherry_stairs", 0), 50)
        facings = {dict(pr_t).get("facing") for nm, pr_t in custom.palette if nm == "minecraft:cherry_stairs"}
        self.assertGreaterEqual(len(facings), 2)

    def test_attach_swing_and_furnish_house_interior(self):
        tree = assets.load_asset("trees_oak/trees_oak_05")
        ok = assets.attach_swing_to_tree(tree, wood="cherry", swing_direction="south")
        self.assertTrue(ok)
        tcounts = _counts(tree)
        self.assertGreater(tcounts.get("iron_chain", 0), 4)
        self.assertGreater(tcounts.get("cherry_slab", 0), 3)

        house = assets.load_asset("houses/house_14")
        info = assets.furnish_studio_house_interior(house, wood="cherry", accent_color="pink")
        self.assertTrue(info["furnished"])
        self.assertGreater(info["interior_cells"], 40)
        hcounts = _counts(house)
        self.assertGreater(hcounts.get("pink_carpet", 0), 0)

    def test_stamp_asset_into_region(self):
        proj = LitematicaProject(name="test_stamp")
        world = proj.create_region("world", 40, 60, 40)
        tree = assets.load_asset("trees_oak/trees_oak_60")
        ox, oy, oz = assets.stamp_asset_into_region(world, tree, 20, 6, 20, anchor="trunk")
        self.assertGreater(world.non_air_blocks, 400)
        self.assertEqual(oy, 6)


if __name__ == "__main__":
    unittest.main()

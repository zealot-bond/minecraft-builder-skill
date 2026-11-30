import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts"))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from litkit import LitematicaProject, arch, compute_material_list, editor, verify_schematic  # noqa: E402
from litkit.transforms import transform_blockstate  # noqa: E402


class TestTransformsJoineryVerifier(unittest.TestCase):
    def test_litematica_three_vanilla_bugfix_mixins(self):
        # 1. MixinStairsBlock: mirroring corner stairs across X or Z swaps handedness cleanly
        st = {"facing": "north", "half": "bottom", "shape": "outer_left", "waterlogged": "false"}
        m_fb = transform_blockstate("minecraft:oak_stairs", st, main_mirror="FRONT_BACK")
        self.assertEqual(m_fb["facing"], "north")
        self.assertEqual(m_fb["shape"], "outer_right")

        m_lr = transform_blockstate("minecraft:oak_stairs", st, main_mirror="LEFT_RIGHT")
        self.assertEqual(m_lr["facing"], "south")
        self.assertEqual(m_lr["shape"], "outer_right")

        # 2. MixinRailBlocks: 180° rotation keeps straight north_south / east_west rails intact
        rl = {"shape": "north_south", "waterlogged": "false"}
        r180 = transform_blockstate("minecraft:rail", rl, main_rotation="CLOCKWISE_180")
        self.assertEqual(r180["shape"], "north_south")

        # 3. MixinChestBlock: mirroring flips double-chest left <-> right
        ch = {"facing": "north", "type": "left", "waterlogged": "false"}
        ch_m = transform_blockstate("minecraft:chest", ch, main_mirror="FRONT_BACK")
        self.assertEqual(ch_m["type"], "right")

    def test_auto_stair_corners_and_material_list(self):
        proj = LitematicaProject("RoofTest")
        reg = proj.create_region("roof", 9, 8, 9)
        reg.fill(0, 0, 0, 8, 0, 8, "stone_bricks")
        arch.hip_roof(reg, 1, 1, 7, 7, y_eave=1, stair_block="spruce_stairs", slab_block="spruce_slab", overhang=0)
        # NW corner (1, 1, 1) must auto-connect to an outer corner stair!
        _, pr = reg.get_state(1, 1, 1)
        self.assertIn(pr["shape"], ("outer_left", "outer_right"))

        # Material list rules: double slab = 2, door = 1, waterlogged slab = +1 water_bucket
        reg.set(4, 1, 4, "oak_slab", type="double", waterlogged="false")
        reg.set(5, 1, 4, "oak_slab", type="bottom", waterlogged="true")
        reg.set_door(4, 1, 1, "oak_door", facing="south")
        mats = {m["short"]: m["total"] for m in compute_material_list(proj)}
        self.assertEqual(mats["oak_slab"], 3)
        self.assertEqual(mats["oak_door"], 1)
        self.assertEqual(mats["water_bucket"], 1)

    def test_verifier_catches_defects_and_editor_replaces_keeping_props(self):
        proj = LitematicaProject("VerifyTest")
        reg = proj.create_region("main", 8, 8, 8)
        reg.fill(0, 0, 0, 7, 0, 7, "stone_bricks")
        # Deliberate defects: floating block + half door + leaking water
        reg.set(4, 6, 4, "gold_block")
        reg.set(2, 1, 2, "oak_door", facing="north", half="lower")
        reg.set(6, 1, 6, "water")

        bad = verify_schematic(proj)
        self.assertFalse(bad["ok"])
        self.assertIn("structure.floating_cluster", bad["error_summary"])
        self.assertIn("multiblock.door_half", bad["error_summary"])
        self.assertIn("fluid.leak_side", bad["error_summary"])

        # Checkpoint + surgical replace keeping properties
        proj2 = LitematicaProject("EditTest")
        r2 = proj2.create_region("roof", 6, 4, 6)
        r2.set(2, 0, 2, "oak_stairs", facing="west", half="top", shape="inner_left")
        v1 = proj2.checkpoint("initial oak")
        rep = editor.replace_blocks(proj2, "oak_stairs", "dark_oak_stairs", keep_props=True, region_name="roof")
        self.assertEqual(rep["replaced"], 1)
        nm, pr = r2.get_state(2, 0, 2)
        self.assertEqual(nm, "minecraft:dark_oak_stairs")
        self.assertEqual(pr["facing"], "west")
        self.assertEqual(pr["half"], "top")
        self.assertEqual(pr["shape"], "inner_left")

        proj2.rollback(v1)
        nm_old, _ = proj2.get_region("roof").get_state(2, 0, 2)
        self.assertEqual(nm_old, "minecraft:oak_stairs")

    def test_mcp_stdio_server_initialize_and_inspect(self):
        with tempfile.TemporaryDirectory() as td:
            proj = LitematicaProject("McpCheck")
            reg = proj.create_region("core", 5, 4, 5)
            reg.fill(0, 0, 0, 4, 0, 4, "polished_deepslate")
            lpath = os.path.join(td, "mcp.litematic")
            proj.save_litematic(lpath)

            mcp_py = os.path.join(SCRIPTS, "lit_mcp.py")
            reqs = "\n".join([
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
                json.dumps({
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "lit_inspect", "arguments": {"path": lpath}},
                }),
            ]) + "\n"
            proc = subprocess.run([sys.executable, mcp_py], input=reqs, text=True, capture_output=True, check=True)
            lines = [json.loads(ln) for ln in proc.stdout.strip().splitlines() if ln.strip()]
            self.assertEqual(len(lines), 3)
            self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "lit-mcp")
            self.assertGreaterEqual(len(lines[1]["result"]["tools"]), 8)
            inspected = json.loads(lines[2]["result"]["content"][0]["text"])
            self.assertEqual(inspected["name"], "McpCheck")
            self.assertEqual(inspected["total_blocks"], 25)


if __name__ == "__main__":
    unittest.main()

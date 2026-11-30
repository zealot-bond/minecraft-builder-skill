#!/usr/bin/env python3
"""Zero-Dependency Stdio MCP Server (`lit-mcp`) for `minecraft-builder-skill` v3.

Works out of the box with Python 3.10+ stdlib (zero `pip install` needed!) in:
- Antigravity (`~/.gemini/config/mcp_config.json`)
- Claude Code / Claude Desktop
- Cursor / Windsurf / Codex / OpenCode

Supports both newline-delimited JSON-RPC 2.0 (MCP 2024-11-05 / 2025-03-26 stdio spec)
and `Content-Length` header-framed JSON-RPC automatically!
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import traceback
from typing import Any, Dict, Optional

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from litkit import (  # noqa: E402
    LayerRange,
    assets,
    ccvaults,
    compute_material_list,
    diff_schematics,
    editor,
    load_schematic,
    resolve_data_version,
    slice_ascii,
    slice_blueprint_png,
    spatial_map,
    verify_schematic,
)

TOOLS = [
    {
        "name": "lit_inspect",
        "description": "Inspect a .litematic, .schem, or .nbt file and return its 3D Spatial & Coordinate Map (enclosing bounds, all Litematica sub-regions with exact [min..max] coordinates, elevation bands, and symmetry metrics).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to .litematic, .schem, or .nbt file"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "lit_slice",
        "description": "Slice a schematic along X, Y (floorplan), or Z (elevation/cross-section) like Litematica LayerRange. Returns a coordinate-ruled ASCII map + legend, and optionally saves an annotated Blueprint PNG with directional stair/door arrows and light/headroom overlays.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to schematic file"},
                "axis": {"type": "string", "enum": ["x", "y", "z"], "default": "y"},
                "at": {"type": "integer", "description": "Slice coordinate along axis"},
                "png_out": {"type": "string", "description": "Optional output path for annotated Blueprint PNG"},
                "overlay": {"type": "string", "enum": ["blocks", "light", "headroom"], "default": "blocks"},
            },
            "required": ["path", "at"],
        },
    },
    {
        "name": "lit_verify",
        "description": "Run Litematica SchematicVerifier + Minecraft 26.3 physical support, fluid containment, door/bed/chest multi-block, persistent leaves, floating cluster, and lighting verification. Returns exact (x,y,z) defect coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to schematic file"},
                "allow_floating": {"type": "boolean", "default": False},
            },
            "required": ["path"],
        },
    },
    {
        "name": "lit_diff",
        "description": "Compare two schematics voxel-by-voxel (Litematica SchematicVerifier) classifying MISSING, EXTRA, WRONG_BLOCK, and WRONG_STATE counts + coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expected_path": {"type": "string"},
                "actual_path": {"type": "string"},
            },
            "required": ["expected_path", "actual_path"],
        },
    },
    {
        "name": "lit_materials",
        "description": "Compute exact Survival Minecraft Material List (accounting for 2x double slabs, 0x upper doors/beds/plants, waterlogged buckets, candles/pickles/layers, stacks, and Shulker Boxes).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to schematic file"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "lit_palette_preview",
        "description": "Render a real Minecraft 16x16 pixel-art texture moodboard PNG for a list of blocks (or search CCVaults https://ccvaults.com/ for icons/assets) so you can verify how block colors & textures blend in Minecraft before building.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "blocks": {"type": "array", "items": {"type": "string"}, "description": "Block IDs to preview"},
                "out_path": {"type": "string", "description": "PNG path to write"},
                "ccvaults_query": {"type": "string", "description": "Optional search query on ccvaults.com"},
            },
        },
    },
    {
        "name": "lit_edit",
        "description": "Surgically edit a .litematic/.schem/.nbt in-place without rebuilding: replace blocks while keeping properties (facing/half/shape/waterlogged), fill/hollow boxes, draw 3D lines, clone/mirror/rotate Litematica sub-regions, or run autofix.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "op": {
                    "type": "string",
                    "enum": ["replace", "box", "set", "clone_region", "transform_region", "delete_region", "autofix"],
                },
                "from_block": {"type": "string"},
                "to_block": {"type": "string"},
                "keep_props": {"type": "boolean", "default": True},
                "box": {"type": "array", "items": {"type": "integer"}, "description": "[x1,y1,z1,x2,y2,z2] or [x,y,z]"},
                "block": {"type": "string"},
                "hollow": {"type": "boolean", "default": False},
                "region": {"type": "string"},
                "new_region": {"type": "string"},
                "position": {"type": "array", "items": {"type": "integer"}},
                "rotation": {"type": "string", "enum": ["NONE", "CW_90", "CW_180", "CCW_90"]},
                "mirror": {"type": "string", "enum": ["NONE", "LEFT_RIGHT", "FRONT_BACK"]},
                "layer_axis": {"type": "string", "enum": ["x", "y", "z"]},
                "layer_min": {"type": "integer"},
                "layer_max": {"type": "integer"},
                "out_path": {"type": "string"},
            },
            "required": ["path", "op"],
        },
    },
    {
        "name": "lit_convert",
        "description": "Convert any schematic losslessly between .litematic (V7/V6 with 120x120 preview thumbnail), Sponge .schem (V3 or V2 for WorldEdit/FAWE), and Vanilla .nbt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {"type": "string"},
                "output_path": {"type": "string"},
                "mc_version": {"type": "string", "description": "e.g. '26.3', '1.21.4', '1.20.4'"},
                "schem_version": {"type": "integer", "enum": [2, 3], "default": 3},
            },
            "required": ["input_path", "output_path"],
        },
    },
    {
        "name": "lit_render",
        "description": "Render HD real-texture 3D WebGL photographs of any .litematic, .schem, or .nbt file. Use rig='full' for 24+ studio shots (establishing, aerial, low cinematic, night, 4 player eye-level walkthroughs, AND automatic 2-angle close-ups of every SubRegion structure!) or rig='asset' for 4 close-up angles of a single structure.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "outdir": {"type": "string"},
                "rig": {"type": "string", "enum": ["full", "asset"], "description": "Recommended: 'full' (24+ shots) for full builds/spawns, 'asset' (4 close-ups) for individual structures"},
                "shots": {"type": "string", "default": "hero,top,ne,nw,se,sw,night"},
                "ground_y": {"type": "number", "description": "Ground surface Y for eye-level walkthrough cameras"},
                "grid": {"type": "boolean", "default": False},
                "bboxes": {"type": "boolean", "default": False},
                "cutaway": {"type": "string", "description": "Optional 3D LayerRange slice for interior inspection, e.g. 'y:0..12'"},
            },
            "required": ["path", "outdir"],
        },
    },
    {
        "name": "lit_assets",
        "description": "Browse the bundled pro studio asset library (266 curated .litematic assets: trees_oak, trees_colossal, trees_mixed, houses, spawn_points, rocks, sky_islands). Always customize assets via litkit.assets.customize_asset before stamping!",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": ["trees_oak", "trees_colossal", "trees_mixed", "houses", "spawn_points", "rocks", "sky_islands"]},
                "min_y": {"type": "integer", "default": 0},
                "max_y": {"type": "integer", "default": 999},
                "max_xz": {"type": "integer", "default": 999},
                "contains_block": {"type": "string"},
                "limit": {"type": "integer", "default": 25},
            },
        },
    },
    {
        "name": "lit_shot_asset",
        "description": "Take 4 tight HD close-up verification photographs of a single customized structure or bundled studio asset (with optional interior cutaway) so you can visually inspect it before placing it in a build.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Bundled asset ID (e.g. 'houses/house_14') or path to a .litematic/.schem file"},
                "outdir": {"type": "string"},
                "cutaway": {"type": "string", "description": "Optional LayerRange cutaway for interior check, e.g. 'y:0..7'"},
            },
            "required": ["target", "outdir"],
        },
    },
]


def _save_any(proj, path: str, schem_version: int = 3) -> Dict[str, Any]:
    ext = os.path.splitext(path)[1].lower()
    if ext in (".litematic", ".litematica"):
        return proj.save_litematic(path)
    if ext == ".schem":
        return proj.save_schem(path, version=schem_version)
    if ext == ".nbt":
        return proj.save_nbt(path)
    raise ValueError(f"Unsupported extension {ext!r}")


def _dispatch_tool(name: str, args: Dict[str, Any]) -> Any:
    if name == "lit_inspect":
        return spatial_map(load_schematic(args["path"]))

    if name == "lit_slice":
        proj = load_schematic(args["path"])
        axis = args.get("axis", "y")
        at = int(args["at"])
        res = slice_ascii(proj, axis=axis, index=at)
        if args.get("png_out"):
            res["blueprint_png"] = slice_blueprint_png(
                proj, axis=axis, index=at, out_path=args["png_out"], overlay=args.get("overlay", "blocks")
            )
        return res

    if name == "lit_verify":
        proj = load_schematic(args["path"])
        return verify_schematic(proj, allow_floating=bool(args.get("allow_floating", False)))

    if name == "lit_diff":
        return diff_schematics(load_schematic(args["expected_path"]), load_schematic(args["actual_path"]))

    if name == "lit_materials":
        return compute_material_list(load_schematic(args["path"]))

    if name == "lit_palette_preview":
        if args.get("ccvaults_query"):
            return ccvaults.search_ccvaults_assets(args["ccvaults_query"])
        blocks = args.get("blocks") or []
        out_p = args.get("out_path") or "palette_preview.png"
        return ccvaults.render_palette_moodboard(blocks, out_p)

    if name == "lit_edit":
        proj = load_schematic(args["path"])
        op = args["op"]
        lr = None
        if args.get("layer_axis"):
            lr = LayerRange(args["layer_axis"], args.get("layer_min"), args.get("layer_max"))

        if op == "replace":
            ed = editor.replace_blocks(
                proj,
                args["from_block"],
                args["to_block"],
                keep_props=bool(args.get("keep_props", True)),
                region_name=args.get("region"),
                layer_range=lr,
            )
        elif op in ("box", "set"):
            b = [int(v) for v in args["box"]]
            if len(b) == 3:
                b = [b[0], b[1], b[2], b[0], b[1], b[2]]
            ed = editor.fill_box(
                proj, b[0], b[1], b[2], b[3], b[4], b[5],
                args["block"], region_name=args.get("region"), hollow=bool(args.get("hollow", False)),
            )
        elif op == "clone_region":
            pos = tuple(int(v) for v in args["position"])
            ed = editor.clone_region(
                proj, args["region"], args["new_region"], pos,
                rotation=args.get("rotation", "NONE"), mirror=args.get("mirror", "NONE"),
            )
        elif op == "transform_region":
            pos = tuple(int(v) for v in args["position"]) if args.get("position") else None
            ed = editor.transform_region(
                proj, args["region"], move_to=pos, rotation=args.get("rotation"), mirror=args.get("mirror")
            )
        elif op == "delete_region":
            ed = editor.delete_region(proj, args["region"])
        elif op == "autofix":
            ed = editor.auto_fix(proj)
        else:
            raise ValueError(f"Unsupported op {op!r}")

        target_out = args.get("out_path") or args["path"]
        saved = _save_any(proj, target_out)
        return {"edit": ed, "saved": saved}

    if name == "lit_convert":
        proj = load_schematic(args["input_path"])
        if args.get("mc_version"):
            proj.data_version = resolve_data_version(args["mc_version"])
        return _save_any(proj, args["output_path"], schem_version=int(args.get("schem_version", 3)))

    if name == "lit_render":
        render_mjs = os.path.join(SCRIPT_DIR, "render_textured.mjs")
        cmd = ["node", render_mjs, args["path"], "--outdir", args["outdir"]]
        if args.get("rig"):
            cmd.extend(["--rig", str(args["rig"])])
        else:
            cmd.extend(["--shots", args.get("shots", "hero,top,ne,nw,se,sw,night")])
        if args.get("ground_y") is not None:
            cmd.extend(["--ground-y", str(args["ground_y"])])
        if args.get("grid", False):
            cmd.append("--grid")
        else:
            cmd.append("--no-grid")
        if args.get("bboxes"):
            cmd.append("--bboxes")
        if args.get("cutaway"):
            cmd.extend(["--cutaway", str(args["cutaway"])])
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return {
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }

    if name == "lit_assets":
        rows = assets.list_assets(
            category=args.get("category"),
            min_y=int(args.get("min_y", 0)),
            max_y=int(args.get("max_y", 999)),
            max_xz=int(args.get("max_xz", 999)),
            contains_block=args.get("contains_block"),
        )
        limit = int(args.get("limit", 25))
        return {"count": len(rows), "assets": rows[:limit]}

    if name == "lit_shot_asset":
        target = args["target"]
        if not os.path.exists(target):
            rel = target if target.endswith(".litematic") else f"{target}.litematic"
            cand = os.path.join(assets.ASSETS_DIR, rel)
            if not os.path.exists(cand):
                raise FileNotFoundError(f"Asset or file not found: {target!r}")
            target = cand
        render_mjs = os.path.join(SCRIPT_DIR, "render_textured.mjs")
        cmd = ["node", render_mjs, target, "--rig", "asset", "--outdir", args["outdir"], "--no-grid"]
        if args.get("cutaway"):
            cmd.extend(["--cutaway", str(args["cutaway"])])
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return {
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }

    raise ValueError(f"Unknown tool: {name}")


def _handle_rpc(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = msg.get("method")
    req_id = msg.get("id")

    # Notifications have no `id` and expect no response
    if req_id is None:
        return None

    try:
        if method == "initialize":
            client_proto = msg.get("params", {}).get("protocolVersion", "2024-11-05")
            result = {
                "protocolVersion": client_proto,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "lit-mcp", "version": "3.0.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            params = msg.get("params", {})
            t_name = params.get("name", "")
            t_args = params.get("arguments") or {}
            try:
                out = _dispatch_tool(t_name, t_args)
                text = out if isinstance(out, str) else json.dumps(out, indent=2)
                result = {"content": [{"type": "text", "text": text}], "isError": False}
            except Exception as tool_err:
                result = {
                    "content": [{"type": "text", "text": f"Error: {tool_err}\n{traceback.format_exc()}"}],
                    "isError": True,
                }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except Exception as exc:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32603, "message": str(exc)},
        }


def serve_stdio() -> None:
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer

    while True:
        line = stdin.readline()
        if not line:
            break
        stripped = line.strip()
        if not stripped:
            continue

        # Auto-detect Content-Length framing vs newline-delimited JSON-RPC
        if stripped.lower().startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = stdin.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = stdin.read(length)
            msg = json.loads(body.decode("utf-8"))
            resp = _handle_rpc(msg)
            if resp is not None:
                payload = json.dumps(resp).encode("utf-8")
                stdout.write(f"Content-Length: {len(payload)}\r\n\r\n".encode("ascii") + payload)
                stdout.flush()
        else:
            msg = json.loads(stripped.decode("utf-8"))
            resp = _handle_rpc(msg)
            if resp is not None:
                stdout.write(json.dumps(resp).encode("utf-8") + b"\n")
                stdout.flush()


if __name__ == "__main__":
    serve_stdio()

#!/usr/bin/env python3
"""`lit` — Unified Litematica 26.3 CLI for AI Agents & Minecraft Builders.

Subcommands:
  lit inspect <file>                       # 3D spatial map, sub-regions, elevation bands, symmetry
  lit slice <file> --axis y --at 4         # Annotated ASCII + Blueprint PNG cross-section
  lit verify <file>                        # Litematica SchematicVerifier + support/fluid/multiblock gate
  lit diff <expected> <actual>             # Block-by-block Litematica mismatch breakdown
  lit materials <file>                     # Survival Material List (Total, Stacks, Shulker Boxes)
  lit palette <block1> <block2> ...        # Render Minecraft pixel-art palette moodboard + CCVaults search
  lit edit <file> ...                      # Surgical in-place schematic edits (replace, box, line, clone, transform, autofix)
  lit convert <input> <output>             # Lossless convert between .litematic, .schem (v3/v2), and .nbt
  lit render <file> --outdir renders/      # Real-texture 3D WebGL views with coordinate rulers & cutaways
  lit studio <file> [--port 4173]          # Launch interactive Litematica Web Studio in browser
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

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


def cmd_inspect(args: argparse.Namespace) -> int:
    proj = load_schematic(args.file)
    info = spatial_map(proj)
    print(json.dumps(info, indent=2))
    return 0


def cmd_slice(args: argparse.Namespace) -> int:
    proj = load_schematic(args.file)
    asc = slice_ascii(proj, axis=args.axis, index=args.at, step=args.step)
    print(asc["ascii"])
    print("\nLEGEND:", json.dumps(asc["legend"], indent=2))
    if args.png:
        png_res = slice_blueprint_png(
            proj,
            axis=args.axis,
            index=args.at,
            out_path=args.png,
            overlay=args.overlay,
            cell_px=args.cell_px,
        )
        print("\nBLUEPRINT_PNG:", json.dumps(png_res))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    proj = load_schematic(args.file)
    res = verify_schematic(proj, allow_floating=args.allow_floating)
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 2


def cmd_diff(args: argparse.Namespace) -> int:
    exp = load_schematic(args.expected)
    act = load_schematic(args.actual)
    yr = (args.min_y, args.max_y) if (args.min_y is not None and args.max_y is not None) else None
    res = diff_schematics(exp, act, y_range=yr)
    print(json.dumps(res, indent=2))
    return 0 if res["ok"] else 2


def cmd_materials(args: argparse.Namespace) -> int:
    proj = load_schematic(args.file)
    rows = compute_material_list(proj)
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"{'ITEM':<32} {'TOTAL':>8} {'STACKS':>14} {'SHULKERS':>9}")
    print("-" * 67)
    for r in rows:
        print(f"{r['short']:<32} {r['total']:>8d} {r['formatted_stacks']:>14} {r['shulker_boxes']:>9.2f}")
    return 0


def cmd_palette(args: argparse.Namespace) -> int:
    if args.ccvaults_search:
        res = ccvaults.search_ccvaults_assets(args.ccvaults_search, limit=args.limit)
        print(json.dumps(res, indent=2))
        return 0
    if not args.blocks:
        raise SystemExit("Provide block names or --ccvaults-search <query>")
    res = ccvaults.render_palette_moodboard(args.blocks, args.out)
    print(json.dumps(res, indent=2))
    return 0


def _save_back(proj, out_path: str, schem_version: int = 3) -> dict:
    ext = os.path.splitext(out_path)[1].lower()
    if ext in (".litematic", ".litematica"):
        return proj.save_litematic(out_path)
    if ext == ".schem":
        return proj.save_schem(out_path, version=schem_version)
    if ext == ".nbt":
        return proj.save_nbt(out_path)
    raise ValueError(f"Unsupported output extension {ext!r}; use .litematic, .schem, or .nbt")


def cmd_edit(args: argparse.Namespace) -> int:
    proj = load_schematic(args.file)
    out_target = args.out or args.file
    lr = None
    if args.layer_axis and (args.layer_min is not None or args.layer_max is not None):
        lr = LayerRange(args.layer_axis, args.layer_min, args.layer_max)

    if args.op == "replace":
        if not (args.src and args.dst):
            raise SystemExit("lit edit replace requires --from <block> --to <block>")
        res = editor.replace_blocks(
            proj,
            args.src,
            args.dst,
            keep_props=not args.drop_props,
            region_name=args.region,
            layer_range=lr,
        )
    elif args.op == "box":
        coords = [int(v) for v in args.coords.split(",")]
        if len(coords) != 6 or not args.block:
            raise SystemExit("lit edit box requires --coords x1,y1,z1,x2,y2,z2 --block <spec>")
        res = editor.fill_box(
            proj, *coords, args.block,
            region_name=args.region, hollow=args.hollow, only_air=args.only_air,
        )
    elif args.op == "set":
        coords = [int(v) for v in args.coords.split(",")]
        if len(coords) != 3 or not args.block:
            raise SystemExit("lit edit set requires --coords x,y,z --block <spec>")
        res = editor.fill_box(proj, coords[0], coords[1], coords[2], coords[0], coords[1], coords[2], args.block, region_name=args.region)
    elif args.op == "line":
        coords = [int(v) for v in args.coords.split(",")]
        if len(coords) != 6 or not args.block:
            raise SystemExit("lit edit line requires --coords x1,y1,z1,x2,y2,z2 --block <spec>")
        res = editor.draw_line(proj, (coords[0], coords[1], coords[2]), (coords[3], coords[4], coords[5]), args.block, region_name=args.region)
    elif args.op == "clone-region":
        pos = tuple(int(v) for v in args.pos.split(","))
        res = editor.clone_region(proj, args.src, args.dst, pos, rotation=args.rotate or "NONE", mirror=args.mirror or "NONE")
    elif args.op == "transform-region":
        move_to = tuple(int(v) for v in args.pos.split(",")) if args.pos else None
        res = editor.transform_region(proj, args.region, move_to=move_to, rotation=args.rotate, mirror=args.mirror)
    elif args.op == "delete-region":
        res = editor.delete_region(proj, args.region)
    elif args.op == "autofix":
        res = editor.auto_fix(proj)
    else:
        raise SystemExit(f"Unknown edit op {args.op!r}")

    saved = _save_back(proj, out_target, schem_version=args.schem_version)
    print(json.dumps({"edit": res, "saved": saved}, indent=2))
    return 0


def cmd_convert(args: argparse.Namespace) -> int:
    proj = load_schematic(args.input)
    if args.mc_version:
        proj.data_version = resolve_data_version(args.mc_version)
    saved = _save_back(proj, args.output, schem_version=args.schem_version)
    print(json.dumps(saved, indent=2))
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    render_mjs = os.path.join(SCRIPT_DIR, "render_textured.mjs")
    cmd = ["node", render_mjs, args.file, "--outdir", args.outdir]
    if args.rig:
        cmd.extend(["--rig", args.rig])
    else:
        cmd.extend(["--shots", args.shots])
    if args.grid:
        cmd.append("--grid")
    else:
        cmd.append("--no-grid")
    if args.bboxes:
        cmd.append("--bboxes")
    if args.cutaway:
        cmd.extend(["--cutaway", args.cutaway])
    if args.ground_y is not None:
        cmd.extend(["--ground-y", str(args.ground_y)])
    if args.caption:
        cmd.append("--caption")
    if args.width:
        cmd.extend(["--width", str(args.width)])
    if args.height:
        cmd.extend(["--height", str(args.height)])
    proc = subprocess.run(cmd, check=False)
    return proc.returncode


def cmd_assets(args: argparse.Namespace) -> int:
    rows = assets.list_assets(
        category=args.category,
        min_y=args.min_y,
        max_y=args.max_y,
        max_xz=args.max_xz,
        contains_block=args.contains,
    )
    if args.json:
        print(json.dumps({"count": len(rows), "assets": rows[: args.limit]}, indent=2))
        return 0
    print(f"Found {len(rows)} studio assets (showing up to {args.limit}):")
    print(f"{'ID':<32} {'SIZE (XxYxZ)':<16} {'BLOCKS':>8}  TOP BLOCKS")
    print("-" * 92)
    for r in rows[: args.limit]:
        sz = f"{r['size'][0]}x{r['size'][1]}x{r['size'][2]}"
        tops = ", ".join(r.get("top_blocks", [])[:4])
        print(f"{r['id']:<32} {sz:<16} {r['blocks']:>8d}  {tops}")
    return 0


def cmd_shot_asset(args: argparse.Namespace) -> int:
    target = args.target
    if not os.path.exists(target):
        rel = target if target.endswith(".litematic") else f"{target}.litematic"
        cand = os.path.join(assets.ASSETS_DIR, rel)
        if os.path.exists(cand):
            target = cand
        else:
            raise SystemExit(f"Asset or file not found: {target!r}")
    render_mjs = os.path.join(SCRIPT_DIR, "render_textured.mjs")
    cmd = [
        "node", render_mjs, target,
        "--rig", "asset",
        "--outdir", args.outdir,
        "--width", str(args.width),
        "--height", str(args.height),
        "--no-grid",
    ]
    if args.cutaway:
        cmd.extend(["--cutaway", args.cutaway])
    proc = subprocess.run(cmd, check=False)
    return proc.returncode


def cmd_studio(args: argparse.Namespace) -> int:
    studio_mjs = os.path.join(SCRIPT_DIR, "studio_server.mjs")
    cmd = ["node", studio_mjs, args.file, "--port", str(args.port)]
    proc = subprocess.run(cmd, check=False)
    return proc.returncode


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lit", description="Litematica 26.3 Schematic Engine & Architect CLI")
    sub = p.add_subparsers(dest="command", required=True)

    sp_ins = sub.add_parser("inspect", aliases=["map"], help="3D spatial coordinate & sub-region map")
    sp_ins.add_argument("file")
    sp_ins.set_defaults(func=cmd_inspect)

    sp_sl = sub.add_parser("slice", help="Cross-section floorplan/elevation (ASCII + Blueprint PNG)")
    sp_sl.add_argument("file")
    sp_sl.add_argument("--axis", choices=["x", "y", "z"], default="y")
    sp_sl.add_argument("--at", type=int, default=1)
    sp_sl.add_argument("--step", type=int, default=1)
    sp_sl.add_argument("--png", default=None, help="Output path for annotated Blueprint PNG")
    sp_sl.add_argument("--overlay", choices=["blocks", "light", "headroom"], default="blocks")
    sp_sl.add_argument("--cell-px", type=int, default=16)
    sp_sl.set_defaults(func=cmd_slice)

    sp_vf = sub.add_parser("verify", help="Run Litematica SchematicVerifier + physics/support/fluid gate")
    sp_vf.add_argument("file")
    sp_vf.add_argument("--allow-floating", action="store_true")
    sp_vf.set_defaults(func=cmd_verify)

    sp_df = sub.add_parser("diff", help="Compare expected vs actual schematic (Litematica Verifier)")
    sp_df.add_argument("expected")
    sp_df.add_argument("actual")
    sp_df.add_argument("--min-y", type=int, default=None)
    sp_df.add_argument("--max-y", type=int, default=None)
    sp_df.set_defaults(func=cmd_diff)

    sp_mt = sub.add_parser("materials", help="Compute Litematica Survival Material List (Stacks & Shulkers)")
    sp_mt.add_argument("file")
    sp_mt.add_argument("--json", action="store_true")
    sp_mt.set_defaults(func=cmd_materials)

    sp_pl = sub.add_parser("palette", help="Render Minecraft block palette moodboard or search CCVaults")
    sp_pl.add_argument("blocks", nargs="*")
    sp_pl.add_argument("--out", default="palette_preview.png")
    sp_pl.add_argument("--ccvaults-search", default=None)
    sp_pl.add_argument("--limit", type=int, default=20)
    sp_pl.set_defaults(func=cmd_palette)

    sp_ed = sub.add_parser("edit", help="Surgical in-place schematic edit")
    sp_ed.add_argument("file")
    sp_ed.add_argument("op", choices=["replace", "box", "set", "line", "clone-region", "transform-region", "delete-region", "autofix"])
    sp_ed.add_argument("--from", dest="src", default=None)
    sp_ed.add_argument("--to", dest="dst", default=None)
    sp_ed.add_argument("--drop-props", action="store_true")
    sp_ed.add_argument("--coords", default=None, help="x,y,z or x1,y1,z1,x2,y2,z2")
    sp_ed.add_argument("--pos", default=None, help="x,y,z region anchor")
    sp_ed.add_argument("--block", default=None)
    sp_ed.add_argument("--region", default=None)
    sp_ed.add_argument("--rotate", default=None)
    sp_ed.add_argument("--mirror", default=None)
    sp_ed.add_argument("--hollow", action="store_true")
    sp_ed.add_argument("--only-air", action="store_true")
    sp_ed.add_argument("--layer-axis", choices=["x", "y", "z"], default=None)
    sp_ed.add_argument("--layer-min", type=int, default=None)
    sp_ed.add_argument("--layer-max", type=int, default=None)
    sp_ed.add_argument("--out", default=None)
    sp_ed.add_argument("--schem-version", type=int, choices=[2, 3], default=3)
    sp_ed.set_defaults(func=cmd_edit)

    sp_cv = sub.add_parser("convert", help="Convert between .litematic, .schem (v3/v2), and .nbt")
    sp_cv.add_argument("input")
    sp_cv.add_argument("output")
    sp_cv.add_argument("--mc-version", default=None, help="Target MC version, e.g. 26.3, 1.21.4, 1.20.4")
    sp_cv.add_argument("--schem-version", type=int, choices=[2, 3], default=3)
    sp_cv.set_defaults(func=cmd_convert)

    sp_rn = sub.add_parser("render", help="Render real-texture 3D views (supports --rig full for 24+ shots & --rig asset)")
    sp_rn.add_argument("file")
    sp_rn.add_argument("--outdir", default="renders")
    sp_rn.add_argument("--rig", choices=["full", "asset"], default=None, help="'full' = 24+ HD establishing/eye-level/subregion closeup shots; 'asset' = 4 closeups")
    sp_rn.add_argument("--shots", default="hero,top,ne,nw,se,sw,night")
    sp_rn.add_argument("--grid", action="store_true", default=False, help="Show 3D X/Y/Z coordinate rulers")
    sp_rn.add_argument("--no-grid", dest="grid", action="store_false")
    sp_rn.add_argument("--bboxes", action="store_true", help="Show Litematica Sub-Region wireframes")
    sp_rn.add_argument("--cutaway", default=None, help="Litematica LayerRange 3D cutaway, e.g. y:0..14")
    sp_rn.add_argument("--ground-y", type=float, default=None, help="Ground elevation Y for eye-level walkthrough cameras")
    sp_rn.add_argument("--caption", action="store_true", help="Overlay coordinate badge")
    sp_rn.add_argument("--width", type=int, default=1440)
    sp_rn.add_argument("--height", type=int, default=920)
    sp_rn.set_defaults(func=cmd_render)

    sp_as = sub.add_parser("assets", help="Browse bundled studio asset library (trees, houses, spawn points, rocks, sky islands)")
    sp_as.add_argument("--category", default=None, choices=["trees_oak", "trees_colossal", "trees_mixed", "houses", "spawn_points", "rocks", "sky_islands"])
    sp_as.add_argument("--min-y", type=int, default=0)
    sp_as.add_argument("--max-y", type=int, default=999)
    sp_as.add_argument("--max-xz", type=int, default=999)
    sp_as.add_argument("--contains", default=None, help="Filter by block substring, e.g. cherry_leaves")
    sp_as.add_argument("--limit", type=int, default=30)
    sp_as.add_argument("--json", action="store_true")
    sp_as.set_defaults(func=cmd_assets)

    sp_sa = sub.add_parser("shot-asset", help="Take 4 close-up HD verification photos of a single structure or bundled asset")
    sp_sa.add_argument("target", help="Asset ID (e.g. houses/house_14) or path to .litematic/.schem")
    sp_sa.add_argument("--outdir", default="asset_shots")
    sp_sa.add_argument("--cutaway", default=None, help="Optional cutaway for interior inspection, e.g. y:0..7")
    sp_sa.add_argument("--width", type=int, default=1200)
    sp_sa.add_argument("--height", type=int, default=860)
    sp_sa.set_defaults(func=cmd_shot_asset)

    sp_st = sub.add_parser("studio", help="Launch interactive local Litematica Web Studio")
    sp_st.add_argument("file")
    sp_st.add_argument("--port", type=int, default=4173)
    sp_st.set_defaults(func=cmd_studio)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

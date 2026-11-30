#!/usr/bin/env python3
"""Cross-Platform 1-Command Installer for `minecraft-builder-skill` v3 (`install.py`).

Installs the skill & registers the zero-dependency `lit-mcp` server across popular AI agents:
- Antigravity (`~/.gemini/config/skills/` + `~/.gemini/config/mcp_config.json`)
- OpenCode & OpenCode Rune (`~/.config/opencode/skills/` real directory + `~/.config/opencode/opencode.jsonc` `mcp.servers`)
- Claude Code (`~/.claude/skills/`)
- Codex (`~/.codex/skills/`)
- Cursor (`~/.cursor/mcp.json`)

Usage:
  python3 scripts/install.py                   # Auto-detects installed agent directories
  python3 scripts/install.py --target all      # Installs to all supported agent paths
  python3 scripts/install.py --target opencode # Installs Skill + MCP into OpenCode / OpenCode Rune
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from typing import Any, Dict, List

SKILL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILL_NAME = "minecraft-builder-skill"
MCP_SCRIPT = os.path.join(SKILL_ROOT, "scripts", "lit_mcp.py")


def _link_or_copy(src: str, dst: str, force_copy: bool = False) -> str:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.islink(dst) or os.path.exists(dst):
        if os.path.islink(dst) or os.path.isfile(dst):
            os.unlink(dst)
        elif os.path.abspath(dst) != os.path.abspath(src):
            shutil.rmtree(dst)
    if not force_copy:
        try:
            os.symlink(src, dst, target_is_directory=True)
            return f"symlinked -> {dst}"
        except OSError:
            pass
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("node_modules", ".git", ".cache", "__pycache__"),
    )
    src_nm = os.path.join(src, "node_modules")
    dst_nm = os.path.join(dst, "node_modules")
    if os.path.isdir(src_nm) and not os.path.exists(dst_nm):
        try:
            os.symlink(src_nm, dst_nm, target_is_directory=True)
        except OSError:
            pass
    return f"copied -> {dst}"


def _strip_jsonc_comments(raw: str) -> str:
    out: List[str] = []
    i = 0
    n = len(raw)
    in_str = False
    esc = False
    while i < n:
        ch = raw[i]
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
        else:
            if ch == '"':
                in_str = True
                out.append(ch)
                i += 1
            elif raw[i : i + 2] == "//":
                while i < n and raw[i] != "\n":
                    i += 1
            elif raw[i : i + 2] == "/*":
                i += 2
                while i + 1 < n and raw[i : i + 2] != "*/":
                    i += 1
                i += 2
            else:
                out.append(ch)
                i += 1
    cleaned = "".join(out)
    return re.sub(r",(\s*[}\]])", r"\1", cleaned)


def _merge_standard_mcp_json(config_path: str) -> str:
    os.makedirs(os.path.dirname(config_path), exist_ok=True)
    data: Dict[str, Any] = {}
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}

    servers = data.setdefault("mcpServers", {})
    py_cmd = sys.executable or ("python" if os.name == "nt" else "python3")
    servers["lit-mcp"] = {
        "command": py_cmd,
        "args": [MCP_SCRIPT],
        "disabled": False,
    }
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return f"registered lit-mcp in {config_path}"


def _merge_opencode_config(config_dir: str) -> str:
    """Register `lit-mcp` under `mcp.servers` in OpenCode V2 / OpenCode Rune `opencode.jsonc`."""
    os.makedirs(config_dir, exist_ok=True)
    jsonc_path = os.path.join(config_dir, "opencode.jsonc")
    json_path = os.path.join(config_dir, "opencode.json")
    cfg_path = jsonc_path if (os.path.exists(jsonc_path) or not os.path.exists(json_path)) else json_path

    data: Dict[str, Any] = {"$schema": "https://opencode.ai/config.json"}
    if os.path.exists(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                parsed = json.loads(_strip_jsonc_comments(f.read()))
            if isinstance(parsed, dict):
                data = parsed
        except Exception:
            pass

    data.setdefault("$schema", "https://opencode.ai/config.json")
    py_cmd = sys.executable or ("python" if os.name == "nt" else "python3")

    mcp_cfg = data.setdefault("mcp", {})
    # Clean up any legacy root-level `mcp["lit-mcp"]` so V2 `mcp.servers` stays unambiguous
    mcp_cfg.pop("lit-mcp", None)
    servers_cfg = mcp_cfg.setdefault("servers", {})
    servers_cfg["lit-mcp"] = {
        "type": "local",
        "command": [py_cmd, MCP_SCRIPT],
    }

    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return f"registered mcp.servers.lit-mcp in {cfg_path}"


def _reload_opencode_if_running() -> str | None:
    home = os.path.expanduser("~")
    candidates = sorted(
        glob.glob(os.path.join(home, ".local", "share", "rune-opencode", "cli", "*", "opencode-cli")),
        reverse=True,
    )
    sh_bin = shutil.which("opencode")
    if sh_bin:
        candidates.append(sh_bin)
    for cli in candidates:
        if os.path.exists(cli):
            try:
                res = subprocess.run([cli, "reload"], capture_output=True, text=True, timeout=6, check=False)
                if res.returncode == 0:
                    return f"live-reloaded OpenCode daemon via {cli}"
            except Exception:
                pass
    return None


def install(target: str) -> List[str]:
    home = os.path.expanduser("~")
    actions: List[str] = []

    opencode_cfg_dir = (
        os.path.join(os.environ["APPDATA"], "opencode")
        if os.name == "nt" and "APPDATA" in os.environ
        else os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.join(home, ".config")), "opencode")
    )
    # Note: OpenCode V2 `SkillScan.scan` filters on `E.type === "Directory"` (skipping symlinks),
    # so we always `force_copy=True` into `~/.config/opencode/skills/<name>`!
    opencode_skills_dir = os.path.join(opencode_cfg_dir, "skills")

    probes = {
        "antigravity": os.path.exists(os.path.join(home, ".gemini")),
        "opencode": (
            os.path.exists(opencode_cfg_dir)
            or os.path.exists(os.path.join(home, ".opencode"))
            or os.path.exists(os.path.join(home, ".local", "share", "rune-opencode"))
        ),
        "claude": os.path.exists(os.path.join(home, ".claude")),
        "codex": os.path.exists(os.path.join(home, ".codex")),
        "cursor": os.path.exists(os.path.join(home, ".cursor")),
    }

    selected = (
        list(probes.keys())
        if target == "all"
        else ([target] if target != "auto" else [k for k, ok in probes.items() if ok])
    )
    if not selected:
        selected = ["antigravity"]

    for name in selected:
        if name == "antigravity":
            actions.append(
                f"[antigravity] {_link_or_copy(SKILL_ROOT, os.path.join(home, '.gemini', 'config', 'skills', SKILL_NAME))}"
            )
            actions.append(
                f"[antigravity] {_merge_standard_mcp_json(os.path.join(home, '.gemini', 'config', 'mcp_config.json'))}"
            )
        elif name == "opencode":
            actions.append(
                f"[opencode/rune] {_link_or_copy(SKILL_ROOT, os.path.join(opencode_skills_dir, SKILL_NAME), force_copy=True)}"
            )
            actions.append(f"[opencode/rune] {_merge_opencode_config(opencode_cfg_dir)}")
            reloaded = _reload_opencode_if_running()
            if reloaded:
                actions.append(f"[opencode/rune] {reloaded}")
        elif name == "claude":
            actions.append(f"[claude] {_link_or_copy(SKILL_ROOT, os.path.join(home, '.claude', 'skills', SKILL_NAME))}")
        elif name == "codex":
            actions.append(f"[codex] {_link_or_copy(SKILL_ROOT, os.path.join(home, '.codex', 'skills', SKILL_NAME))}")
        elif name == "cursor":
            actions.append(f"[cursor] {_merge_standard_mcp_json(os.path.join(home, '.cursor', 'mcp.json'))}")

    return actions


def main() -> int:
    ap = argparse.ArgumentParser(description="Install minecraft-builder-skill v3 + lit-mcp")
    ap.add_argument(
        "--target",
        choices=["auto", "all", "antigravity", "opencode", "claude", "codex", "cursor"],
        default="auto",
    )
    args = ap.parse_args()
    done = install(args.target)
    print("minecraft-builder-skill v3 setup complete:")
    for line in done:
        print("  ✓", line)
    return 0


if __name__ == "__main__":
    sys.exit(main())

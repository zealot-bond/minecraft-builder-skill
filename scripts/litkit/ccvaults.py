"""CCVaults (`https://ccvaults.com/`) + Local Minecraft Atlas Icon & Texture Resolver (`litkit.ccvaults`).

Provides:
- Instant 16x16 real Minecraft block texture extraction from the bundled Lodestone `atlas.png`
  (works 100% offline on every user's machine!)
- Optional live search & icon/asset download from `https://ccvaults.com/` (McIcons / Vault by ccLeaf)
  and player head/skin renders via `mineatar.io` with disk caching in `.cache/ccvaults/`
- **Palette Moodboard Generator (`render_palette_moodboard`)**: renders side-by-side upscaled
  Minecraft pixel-art swatches so the AI visually checks block color/texture harmony *in Minecraft*
  before building!
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .registry import block_rgb, short_name

_SKILL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_DEFAULT_PACK_DIR = os.path.join(
    _SKILL_ROOT, "node_modules", "@mattzh72", "lodestone", "assets", "default-pack"
)
_CACHE_DIR = os.path.join(_SKILL_ROOT, ".cache", "ccvaults")

CCVAULTS_BASE = "https://ccvaults.com"
# Public web-client API key bundled in ccvaults.com SPA for read-only catalog queries
_CCVAULTS_PUBLIC_CLIENT_KEY = "242gag58XGJjOfPPl9nFE8xz92YjMHysKyvVaJ"

# Fallback aliases for newer 1.21.4–26.3 block names to closest 1.21 atlas sprite
_SPRITE_ALIASES: Dict[str, str] = {
    "iron_chain": "chain",
    "pale_oak_planks": "birch_planks",
    "pale_oak_log": "birch_log",
    "stripped_pale_oak_log": "stripped_birch_log",
    "pale_oak_leaves": "azalea_leaves",
    "resin_bricks": "red_nether_bricks",
    "chiseled_resin_bricks": "chiseled_red_sandstone",
    "resin_block": "orange_concrete_powder",
}

_ATLAS_META: Optional[Dict[str, Any]] = None
_ATLAS_IMAGE: Any = None


def _load_local_atlas():
    global _ATLAS_META, _ATLAS_IMAGE
    if _ATLAS_META is not None and _ATLAS_IMAGE is not None:
        return _ATLAS_META, _ATLAS_IMAGE
    meta_path = os.path.join(_DEFAULT_PACK_DIR, "assets.json")
    png_path = os.path.join(_DEFAULT_PACK_DIR, "atlas.png")
    if not (os.path.exists(meta_path) and os.path.exists(png_path)):
        return None, None
    try:
        from PIL import Image

        with open(meta_path, "r", encoding="utf-8") as f:
            _ATLAS_META = json.load(f)
        _ATLAS_IMAGE = Image.open(png_path).convert("RGBA")
        return _ATLAS_META, _ATLAS_IMAGE
    except Exception:
        return None, None


def _candidate_texture_keys(block_id: str) -> List[str]:
    s = short_name(block_id)
    s = _SPRITE_ALIASES.get(s, s)
    # Strip stair/slab/wall/fence suffixes to find base material texture when needed
    base = s
    for suf in ("_stairs", "_slab", "_wall", "_fence_gate", "_fence", "_pressure_plate", "_button"):
        if base.endswith(suf):
            base = base[: -len(suf)]
            break
    wood_planks = f"{base}_planks"
    return [
        f"block/{s}",
        f"block/{s}_side",
        f"block/{s}_front",
        f"block/{s}_top",
        f"block/{s}_bottom",
        f"block/{base}",
        f"block/{base}s",
        f"block/{base}_bricks",
        f"block/{base}_block",
        f"block/{wood_planks}",
    ]


def get_block_sprite_image(block_id: str, size: int = 64):
    """Return a crisp `size x size` nearest-neighbor PIL `RGBA` Image of `block_id`'s real Minecraft texture,
    or a shaded procedural fallback tile if the atlas is unavailable.
    """
    from PIL import Image, ImageDraw

    meta, atlas = _load_local_atlas()
    if meta is not None and atlas is not None:
        tex_map = meta.get("textures", {})
        for key in _candidate_texture_keys(block_id):
            rect = tex_map.get(key)
            if rect and len(rect) == 4:
                x, y, w, h = rect
                tile = atlas.crop((x, y, x + w, y + h)).copy()
                # Tint biome-grayscale foliage & grass textures so they look natural, not gray!
                s = short_name(block_id)
                if "leaves" in s and "cherry" not in s and "azalea" not in s and "pale" not in s:
                    tile = _tint_rgba(tile, (98, 168, 72))
                elif s in ("grass_block", "short_grass", "tall_grass", "fern", "large_fern"):
                    if key.endswith("_top") or s != "grass_block":
                        tile = _tint_rgba(tile, (112, 178, 76))
                return tile.resize((size, size), resample=Image.Resampling.NEAREST)

    # Procedural crisp 16x16 pixel-art fallback
    r, g, b = block_rgb(block_id)
    tile = Image.new("RGBA", (16, 16), (r, g, b, 255))
    dr = ImageDraw.Draw(tile)
    dr.rectangle([0, 0, 15, 15], outline=(max(0, r - 28), max(0, g - 28), max(0, b - 28), 255))
    dr.line([(1, 1), (14, 1)], fill=(min(255, r + 26), min(255, g + 26), min(255, b + 26), 255))
    return tile.resize((size, size), resample=Image.Resampling.NEAREST)


def _tint_rgba(img, rgb: Tuple[int, int, int]):
    from PIL import Image

    tr, tg, tb = rgb
    px = list(img.getdata())
    tinted = [
        (min(255, (r * tr) // 200), min(255, (g * tg) // 200), min(255, (b * tb) // 200), a)
        for (r, g, b, a) in px
    ]
    out = Image.new("RGBA", img.size)
    out.putdata(tinted)
    return out


def render_palette_moodboard(
    blocks: Sequence[str],
    out_path: str,
    tile_px: int = 72,
    title: str = "Minecraft Block Palette & Gradient Check",
) -> Dict[str, Any]:
    """Render a side-by-side Minecraft texture moodboard PNG so the AI visually checks
    how its chosen block palette and gradients read in Minecraft before building!
    """
    from PIL import Image, ImageDraw

    if not blocks:
        raise ValueError("render_palette_moodboard requires at least 1 block")

    cols = min(8, len(blocks))
    rows = (len(blocks) + cols - 1) // cols
    cell_w = max(tile_px + 28, 128)
    cell_h = tile_px + 42
    pad = 20
    header_h = 38

    img_w = pad * 2 + cols * cell_w
    img_h = header_h + pad + rows * cell_h
    board = Image.new("RGB", (img_w, img_h), (20, 24, 32))
    draw = ImageDraw.Draw(board)
    draw.text((pad, 12), title, fill=(230, 238, 248))

    resolved: List[Dict[str, Any]] = []
    for i, blk in enumerate(blocks):
        r_idx = i // cols
        c_idx = i % cols
        x0 = pad + c_idx * cell_w
        y0 = header_h + r_idx * cell_h
        tx = x0 + (cell_w - tile_px) // 2

        sprite = get_block_sprite_image(blk, size=tile_px)
        # Checkerboard backing for translucent glass/leaves
        chk = Image.new("RGBA", (tile_px, tile_px), (36, 42, 54, 255))
        chk_draw = ImageDraw.Draw(chk)
        step = max(8, tile_px // 8)
        for cy in range(0, tile_px, step):
            for cx in range(0, tile_px, step):
                if ((cx // step) + (cy // step)) % 2 == 1:
                    chk_draw.rectangle([cx, cy, cx + step - 1, cy + step - 1], fill=(50, 58, 72, 255))
        chk.alpha_composite(sprite)
        board.paste(chk.convert("RGB"), (tx, y0))
        draw.rectangle([tx - 1, y0 - 1, tx + tile_px, y0 + tile_px], outline=(92, 108, 132))

        sname = short_name(blk)
        label = sname if len(sname) <= 18 else (sname[:17] + "…")
        draw.text((x0 + 6, y0 + tile_px + 6), label, fill=(212, 222, 236))
        rgb = block_rgb(sname)
        draw.text((x0 + 6, y0 + tile_px + 20), f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}", fill=(134, 152, 178))
        resolved.append({"block": sname, "approx_hex": f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"})

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    board.save(out_path)
    return {
        "path": os.path.abspath(out_path),
        "count": len(blocks),
        "blocks": resolved,
        "size_px": [img_w, img_h],
    }


# ------------------------------------------------------------ Live CCVaults.com Catalog & Asset Fetcher
def search_ccvaults_assets(query: str, limit: int = 20, timeout: float = 8.0) -> Dict[str, Any]:
    """Search `https://ccvaults.com` (McIcons / Vault by ccLeaf) for Minecraft icons & assets.
    Caches the catalog index locally in `.cache/ccvaults/catalog.json` for fast repeat lookups.
    Gracefully reports offline status if network is restricted.
    """
    os.makedirs(_CACHE_DIR, exist_ok=True)
    cache_index = os.path.join(_CACHE_DIR, "assets_all.json")
    data = None

    if os.path.exists(cache_index):
        try:
            with open(cache_index, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = None

    if data is None:
        try:
            tok_req = urllib.request.Request(
                f"{CCVAULTS_BASE}/api/token",
                data=b"{}",
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": _CCVAULTS_PUBLIC_CLIENT_KEY,
                    "User-Agent": "minecraft-builder-skill/3.0",
                },
                method="POST",
            )
            with urllib.request.urlopen(tok_req, timeout=timeout) as resp:
                tok_payload = json.loads(resp.read().decode("utf-8"))
            token = tok_payload.get("token", "")

            cat_req = urllib.request.Request(
                f"{CCVAULTS_BASE}/api/assets/all",
                headers={
                    "Authorization": f"Bearer {token}",
                    "User-Agent": "minecraft-builder-skill/3.0",
                },
            )
            with urllib.request.urlopen(cat_req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            with open(cache_index, "w", encoding="utf-8") as f:
                json.dump(data, f)
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
            return {
                "online": False,
                "source": CCVAULTS_BASE,
                "note": f"CCVaults live API unreachable ({exc}); using local Lodestone atlas sprites.",
                "matches": [],
            }

    files: List[Dict[str, Any]] = []
    if isinstance(data, list) and len(data) >= 2 and isinstance(data[1], dict):
        files = data[1].get("files", [])
    elif isinstance(data, dict):
        files = data.get("files", [])

    q = query.lower().strip()
    matches: List[Dict[str, str]] = []
    for entry in files:
        fname = str(entry.get("file", ""))
        cat = str(entry.get("category", ""))
        sub = entry.get("subcategory")
        hay = f"{cat}/{sub or ''}/{fname}".lower()
        if q in hay:
            rel = f"{cat}/{sub}/{fname}" if sub else f"{cat}/{fname}"
            encoded_rel = "/".join(urllib.parse.quote(p) for p in rel.split("/"))
            matches.append({
                "name": fname,
                "category": cat,
                "subcategory": sub or "",
                "asset_url": f"{CCVAULTS_BASE}/assets/{encoded_rel}",
                "thumbnail_url": f"{CCVAULTS_BASE}/thumbnails/{encoded_rel}",
            })
            if len(matches) >= limit:
                break

    return {
        "online": True,
        "source": CCVAULTS_BASE,
        "query": query,
        "count": len(matches),
        "matches": matches,
    }


def download_ccvaults_icon(asset_url: str, out_path: Optional[str] = None, timeout: float = 8.0) -> str:
    """Download an icon/asset URL from `https://ccvaults.com/` or `https://api.mineatar.io/` into disk cache."""
    if not asset_url.startswith(("https://ccvaults.com/", "https://mcicons.ccleaf.com/", "https://api.mineatar.io/")):
        raise ValueError(f"URL must be on ccvaults.com or mineatar.io, got {asset_url!r}")
    os.makedirs(_CACHE_DIR, exist_ok=True)
    if out_path is None:
        safe = os.path.basename(urllib.parse.unquote(urllib.parse.urlparse(asset_url).path)) or "icon.png"
        out_path = os.path.join(_CACHE_DIR, safe)
    req = urllib.request.Request(asset_url, headers={"User-Agent": "minecraft-builder-skill/3.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(raw)
    return os.path.abspath(out_path)

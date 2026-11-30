"""Exact port of `sakura-ryoko/litematica` `MaterialCache.java` & `MaterialListUtils.java`.

Computes accurate Survival Minecraft Bill of Materials from any `LitematicaProject` or `SubRegion`:
- 0x items for upper door halves, bed heads, upper double plants, piston heads, portals, flowing fluids
- 2x items for `type=double` slabs
- Exact multi-count states: snow layers (`1..8`), candles (`1..4`), sea pickles (`1..4`),
  turtle eggs (`1..4`), pink petals / wildflowers / leaf litter (`1..4`), multiface blocks (`1..6`)
- Compound states: `waterlogged=true` (+1 `water_bucket`), `potted_*` (`flower_pot` + plant),
  filled cauldrons (`cauldron` + bucket/bottles), item frames + framed items, armor stands, paintings
- Formats counts into **Total**, **Stacks** (`64` / `16` / `1`), and **Shulker Boxes** (`27` stacks).
"""

from __future__ import annotations

from collections import Counter
import math
from typing import TYPE_CHECKING, Any, Dict, List

from .registry import (
    AIR_NAMES,
    DOUBLE_PLANTS,
    is_banner,
    is_bed,
    is_candle,
    is_door,
    is_sign,
    is_slab,
    short_name,
)

if TYPE_CHECKING:
    from .schematic import LitematicaProject, SubRegion

STACK_16_ITEMS = frozenset({
    "ender_pearl", "egg", "snowball", "Honey_bottle", "honey_bottle", "armor_stand",
})

STACK_1_ITEMS = frozenset({
    "water_bucket", "lava_bucket", "powder_snow_bucket", "milk_bucket",
    "minecart", "chest_minecart", "hopper_minecart", "tnt_minecart", "furnace_minecart",
})

MULTIFACE_BLOCKS = frozenset({"glow_lichen", "sculk_vein", "resin_clump"})


def max_stack_size(item_id: str) -> int:
    s = short_name(item_id)
    if s in STACK_1_ITEMS or s.endswith("_bed") or s.endswith("_boat") or s.endswith("_raft") or s.endswith("_shulker_box"):
        return 1
    if s in STACK_16_ITEMS or is_sign(s) or is_banner(s):
        return 16
    return 64


def _wall_to_item(short_id: str) -> str:
    if short_id == "wall_torch":
        return "torch"
    if short_id == "soul_wall_torch":
        return "soul_torch"
    if short_id == "redstone_wall_torch":
        return "redstone_torch"
    if short_id.endswith("_wall_hanging_sign"):
        return short_id.replace("_wall_hanging_sign", "_hanging_sign")
    if short_id.endswith("_wall_sign"):
        return short_id.replace("_wall_sign", "_sign")
    if short_id.endswith("_wall_banner"):
        return short_id.replace("_wall_banner", "_banner")
    if short_id.endswith("_wall_skull"):
        return short_id.replace("_wall_skull", "_skull")
    if short_id.endswith("_wall_head"):
        return short_id.replace("_wall_head", "_head")
    if short_id == "tripwire":
        return "string"
    if short_id == "redstone_wire":
        return "redstone"
    if short_id in ("farmland", "dirt_path"):
        return "dirt"
    if short_id in ("cave_vines", "cave_vines_plant"):
        return "glow_berries"
    if short_id == "weeping_vines_plant":
        return "weeping_vines"
    if short_id == "twisting_vines_plant":
        return "twisting_vines"
    if short_id == "kelp_plant":
        return "kelp"
    if short_id == "bamboo_sapling":
        return "bamboo"
    if short_id == "tall_seagrass":
        return "seagrass"
    return short_id


def count_region_materials(region: "SubRegion") -> Counter:
    counts: Counter = Counter()
    pal = region.palette
    grid = region.grid
    for v in grid:
        if v == 0:
            continue
        nm, pr_tuple = pal[v]
        s = short_name(nm)
        if s in AIR_NAMES or s in (
            "piston_head", "moving_piston", "nether_portal", "end_portal",
            "end_gateway", "fire", "soul_fire", "structure_void", "light", "barrier",
        ):
            continue
        props = dict(pr_tuple)

        # Skip secondary halves of 2-block structures (`MaterialCache.java:282-342`)
        if is_door(s) and props.get("half") == "upper":
            continue
        if is_bed(s) and props.get("part") == "head":
            continue
        if s in DOUBLE_PLANTS and props.get("half") == "upper":
            continue

        # Fluids: only source (`level == 0`) counts as 1 bucket
        if s == "water":
            if props.get("level", "0") == "0":
                counts["minecraft:water_bucket"] += 1
            continue
        if s == "lava":
            if props.get("level", "0") == "0":
                counts["minecraft:lava_bucket"] += 1
            continue

        # Waterlogged blocks require an extra water bucket
        if props.get("waterlogged") == "true":
            counts["minecraft:water_bucket"] += 1

        # Potted plants (`FlowerPotBlock`)
        if s.startswith("potted_"):
            counts["minecraft:flower_pot"] += 1
            plant = s[len("potted_") :]
            plant = plant.replace("azalea_bush", "azalea")
            counts[f"minecraft:{plant}"] += 1
            continue

        # Filled cauldrons
        if s == "lava_cauldron":
            counts["minecraft:cauldron"] += 1
            counts["minecraft:lava_bucket"] += 1
            continue
        if s == "powder_snow_cauldron":
            counts["minecraft:cauldron"] += 1
            counts["minecraft:powder_snow_bucket"] += 1
            continue
        if s == "water_cauldron":
            counts["minecraft:cauldron"] += 1
            if props.get("level") == "3":
                counts["minecraft:water_bucket"] += 1
            else:
                counts["minecraft:potion"] += int(props.get("level", "1"))
            continue

        # Stack-multiplier blocks (`MaterialCache.overrideStackSize`)
        qty = 1
        if is_slab(s) and props.get("type") == "double":
            qty = 2
        elif s == "snow" and props.get("layers", "1").isdigit():
            qty = int(props["layers"])
        elif is_candle(s) and props.get("candles", "1").isdigit():
            qty = int(props["candles"])
        elif s == "sea_pickle" and props.get("pickles", "1").isdigit():
            qty = int(props["pickles"])
        elif s == "turtle_egg" and props.get("eggs", "1").isdigit():
            qty = int(props["eggs"])
        elif s in ("pink_petals", "wildflowers", "leaf_litter") and props.get("flower_amount", "1").isdigit():
            qty = int(props["flower_amount"])
        elif s in MULTIFACE_BLOCKS:
            faces = sum(1 for f in ("north", "south", "east", "west", "up", "down") if props.get(f) == "true")
            qty = max(1, faces)

        item_short = _wall_to_item(s)
        counts[f"minecraft:{item_short}"] += qty

    # Entities (`armor_stand`, `item_frame`, `glow_item_frame`, `painting`, boats, minecarts)
    for ent in region.entities:
        eid = short_name(ent.get("id", ""))
        if eid in ("armor_stand", "painting", "item_frame", "glow_item_frame", "end_crystal") or eid.endswith(("_boat", "_raft", "minecart")):
            counts[f"minecraft:{eid}"] += 1
            if eid in ("item_frame", "glow_item_frame") and isinstance(ent.get("Item"), dict):
                held = ent["Item"].get("id")
                if held:
                    counts[f"minecraft:{short_name(held)}"] += int(ent["Item"].get("count", 1))

    return counts


def compute_material_list(target: "LitematicaProject | SubRegion") -> List[Dict[str, Any]]:
    """Return sorted Litematica Material List entries with Total, Stacks, Remainder, and Shulker Boxes."""
    if hasattr(target, "flatten"):
        flat = target.flatten()
        counts = count_region_materials(flat)
    else:
        counts = count_region_materials(target)

    rows: List[Dict[str, Any]] = []
    for item_id, total in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        st_max = max_stack_size(item_id)
        stacks = total // st_max
        rem = total % st_max
        shulkers = round(total / (27.0 * st_max), 2)
        stack_str = f"{stacks}x{st_max} + {rem}" if stacks > 0 and rem > 0 else (f"{stacks}x{st_max}" if stacks > 0 else str(rem))
        rows.append({
            "item": item_id,
            "short": short_name(item_id),
            "total": int(total),
            "stack_size": st_max,
            "stacks": int(stacks),
            "remainder": int(rem),
            "formatted_stacks": stack_str,
            "shulker_boxes": shulkers,
            "shulker_boxes_ceil": int(math.ceil(total / (27.0 * st_max))),
        })
    return rows

"""Minecraft Java 26.3 (`DataVersion = 5023`) + Multi-Version BlockState, Support,
Light-Level, Color, and Material-Family Registry for `litkit`.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

MC_VERSIONS: Dict[str, int] = {
    "26.3": 5023,
    "26.2": 4903,
    "26.1": 4786,
    "1.21.11": 4671,
    "1.21.10": 4556,
    "1.21.8": 4440,
    "1.21.5": 4325,
    "1.21.4": 4189,
    "1.21.3": 4082,
    "1.21.1": 3955,
    "1.21": 3953,
    "1.20.6": 3839,
    "1.20.4": 3700,
    "1.20.1": 3465,
}

DEFAULT_MC_VERSION = "26.3"
DEFAULT_DATA_VERSION = MC_VERSIONS[DEFAULT_MC_VERSION]  # 5023


def resolve_data_version(mc_version: Optional[str | int] = None) -> int:
    if mc_version is None:
        return DEFAULT_DATA_VERSION
    if isinstance(mc_version, int):
        return mc_version
    s = str(mc_version).strip()
    if s.isdigit():
        return int(s)
    if s in MC_VERSIONS:
        return MC_VERSIONS[s]
    raise ValueError(f"Unknown Minecraft version {mc_version!r}. Supported: {', '.join(MC_VERSIONS)}")


AIR_NAMES = frozenset({"air", "cave_air", "void_air"})
FLUID_NAMES = frozenset({"water", "lava"})

DYE_COLORS = (
    "white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
    "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black",
)

WOOD_SPECIES = (
    "oak", "spruce", "birch", "jungle", "acacia", "dark_oak",
    "mangrove", "cherry", "pale_oak", "bamboo", "crimson", "warped",
)

CARDINALS = ("north", "east", "south", "west")
OPPOSITE_DIR = {
    "north": "south",
    "south": "north",
    "east": "west",
    "west": "east",
    "up": "down",
    "down": "up",
}
DIR_DELTA = {
    "north": (0, 0, -1),
    "south": (0, 0, 1),
    "west": (-1, 0, 0),
    "east": (1, 0, 0),
    "up": (0, 1, 0),
    "down": (0, -1, 0),
}

DOUBLE_PLANTS = frozenset({
    "tall_grass", "large_fern", "sunflower", "lilac", "rose_bush",
    "peony", "pitcher_plant", "tall_seagrass",
})

GROUNDED_PLANTS = frozenset({
    "short_grass", "grass", "fern", "dead_bush", "bush", "firefly_bush",
    "short_dry_grass", "tall_dry_grass", "cactus_flower",
    "poppy", "dandelion", "red_tulip", "orange_tulip", "white_tulip", "pink_tulip",
    "blue_orchid", "allium", "azure_bluet", "oxeye_daisy", "cornflower",
    "lily_of_the_valley", "wither_rose", "torchflower", "closed_eyeblossom", "open_eyeblossom",
    "pink_petals", "wildflowers", "leaf_litter", "moss_carpet", "pale_moss_carpet",
    "small_dripleaf", "big_dripleaf", "crimson_roots", "warped_roots", "nether_sprouts",
    "brown_mushroom", "red_mushroom", "crimson_fungus", "warped_fungus",
    "carrots", "potatoes", "wheat", "beetroots", "sweet_berry_bush",
    "bamboo_sapling", "oak_sapling", "spruce_sapling", "birch_sapling",
    "jungle_sapling", "acacia_sapling", "dark_oak_sapling", "cherry_sapling", "pale_oak_sapling",
    "azalea", "flowering_azalea", "mangrove_propagule", "sugar_cane", "bamboo",
    "kelp", "kelp_plant", "seagrass", "sea_pickle", "lily_pad",
}) | DOUBLE_PLANTS

SOIL_BLOCKS = frozenset({
    "grass_block", "dirt", "coarse_dirt", "rooted_dirt", "moss_block", "pale_moss_block",
    "podzol", "mycelium", "farmland", "mud", "muddy_mangrove_roots", "dirt_path",
    "clay", "sand", "red_sand", "gravel", "soul_soil", "soul_sand",
    "netherrack", "crimson_nylium", "warped_nylium",
})

HANGING_ONLY = frozenset({
    "hanging_roots", "pale_hanging_moss", "spore_blossom",
    "cave_vines", "cave_vines_plant", "weeping_vines", "weeping_vines_plant",
})

CHAIN_IDS = frozenset({
    "chain", "iron_chain",
    "copper_chain", "exposed_copper_chain", "weathered_copper_chain", "oxidized_copper_chain",
    "waxed_copper_chain", "waxed_exposed_copper_chain", "waxed_weathered_copper_chain", "waxed_oxidized_copper_chain",
})

LANTERN_IDS = frozenset({
    "lantern", "soul_lantern",
    "copper_lantern", "exposed_copper_lantern", "weathered_copper_lantern", "oxidized_copper_lantern",
    "waxed_copper_lantern", "waxed_exposed_copper_lantern", "waxed_weathered_copper_lantern", "waxed_oxidized_copper_lantern",
})

BAR_IDS = frozenset({
    "iron_bars",
    "copper_bars", "exposed_copper_bars", "weathered_copper_bars", "oxidized_copper_bars",
    "waxed_copper_bars", "waxed_exposed_copper_bars", "waxed_weathered_copper_bars", "waxed_oxidized_copper_bars",
})

LIGHT_LEVELS: Dict[str, int] = {
    "beacon": 15, "conduit": 15, "end_gateway": 15, "end_portal": 15,
    "fire": 15, "glowstone": 15, "jack_o_lantern": 15, "lava": 15,
    "lava_cauldron": 15, "lantern": 15, "sea_lantern": 15, "shroomlight": 15,
    "ochre_froglight": 15, "verdant_froglight": 15, "pearlescent_froglight": 15,
    "campfire": 15, "redstone_lamp": 15, "copper_bulb": 15, "waxed_copper_bulb": 15,
    "copper_lantern": 15, "waxed_copper_lantern": 15,
    "end_rod": 14, "torch": 14, "wall_torch": 14, "glow_berries": 14,
    "cave_vines": 14, "cave_vines_plant": 14,
    "exposed_copper_bulb": 12, "waxed_exposed_copper_bulb": 12,
    "exposed_copper_lantern": 12, "waxed_exposed_copper_lantern": 12,
    "nether_portal": 11,
    "soul_campfire": 10, "soul_fire": 10, "soul_lantern": 10,
    "soul_torch": 10, "soul_wall_torch": 10, "crying_obsidian": 10,
    "weathered_copper_bulb": 8, "waxed_weathered_copper_bulb": 8,
    "weathered_copper_lantern": 8, "waxed_weathered_copper_lantern": 8,
    "enchanting_table": 7, "ender_chest": 7, "glow_lichen": 7, "redstone_torch": 7, "redstone_wall_torch": 7,
    "sea_pickle": 6, "sculk_catalyst": 6,
    "amethyst_cluster": 5,
    "oxidized_copper_bulb": 4, "waxed_oxidized_copper_bulb": 4,
    "oxidized_copper_lantern": 4, "waxed_oxidized_copper_lantern": 4,
    "large_amethyst_bud": 4,
    "candle": 3, "magma_block": 3,
    "firefly_bush": 2, "medium_amethyst_bud": 2,
    "brewing_stand": 1, "brown_mushroom": 1, "small_amethyst_bud": 1,
}
for _c in DYE_COLORS:
    LIGHT_LEVELS[f"{_c}_candle"] = 3


def short_name(name: str) -> str:
    s = str(name).split("[", 1)[0].strip()
    return s.split(":", 1)[-1]


def full_name(name: str, data_version: int = DEFAULT_DATA_VERSION) -> str:
    b = short_name(name)
    if b in ("chain", "iron_chain"):
        b = "iron_chain" if data_version >= 4600 else "chain"
    elif b == "grass" and data_version >= 3700:
        b = "short_grass"
    return f"minecraft:{b}"


def is_air(name: str) -> bool:
    return short_name(name) in AIR_NAMES


def is_stairs(name: str) -> bool:
    return short_name(name).endswith("_stairs")


def is_slab(name: str) -> bool:
    s = short_name(name)
    return s.endswith("_slab")


def is_wall(name: str) -> bool:
    return short_name(name).endswith("_wall")


def is_fence(name: str) -> bool:
    return short_name(name).endswith("_fence")


def is_fence_gate(name: str) -> bool:
    return short_name(name).endswith("_fence_gate")


def is_pane_or_bar(name: str) -> bool:
    s = short_name(name)
    return s.endswith("_pane") or s in BAR_IDS


def is_trapdoor(name: str) -> bool:
    return short_name(name).endswith("_trapdoor")


def is_door(name: str) -> bool:
    return short_name(name).endswith("_door")


def is_bed(name: str) -> bool:
    return short_name(name).endswith("_bed")


def is_leaves(name: str) -> bool:
    s = short_name(name)
    return s.endswith("_leaves") or s in ("azalea_leaves", "flowering_azalea_leaves", "mangrove_leaves")


def is_log_or_pillar(name: str) -> bool:
    s = short_name(name)
    return (
        s.endswith(("_log", "_wood", "_stem", "_hyphae", "_pillar"))
        or s in ("bamboo_block", "stripped_bamboo_block", "basalt", "polished_basalt", "bone_block", "hay_block", "deepslate", "ochre_froglight", "verdant_froglight", "pearlescent_froglight")
        or s in CHAIN_IDS
    )


def is_sign(name: str) -> bool:
    s = short_name(name)
    return s.endswith(("_sign", "_wall_sign", "_hanging_sign", "_wall_hanging_sign"))


def is_banner(name: str) -> bool:
    s = short_name(name)
    return s.endswith(("_banner", "_wall_banner"))


def is_button(name: str) -> bool:
    return short_name(name).endswith("_button")


def is_pressure_plate(name: str) -> bool:
    return short_name(name).endswith("_pressure_plate")


def is_carpet(name: str) -> bool:
    s = short_name(name)
    return s.endswith("_carpet")


def is_candle(name: str) -> bool:
    s = short_name(name)
    return s == "candle" or s.endswith("_candle")


def is_glass(name: str) -> bool:
    s = short_name(name)
    return s in ("glass", "tinted_glass") or s.endswith(("_stained_glass", "_glass_pane"))


def is_passable(name: str, props: Optional[Dict[str, str]] = None) -> bool:
    """True if a 1.8m player can stand inside this block space without suffocating/colliding."""
    s = short_name(name)
    if s in AIR_NAMES or s in GROUNDED_PLANTS or s in HANGING_ONLY or s == "water":
        return True
    if s in ("torch", "wall_torch", "soul_torch", "soul_wall_torch", "redstone_torch", "redstone_wall_torch"):
        return True
    if is_sign(s) or is_banner(s) or is_button(s) or is_pressure_plate(s) or is_carpet(s):
        return True
    if s in ("ladder", "vine", "glow_lichen", "sculk_vein", "cobweb", "light", "structure_void", "tripwire"):
        return True
    if is_door(s) or is_fence_gate(s):
        return True
    if is_trapdoor(s) and props and props.get("open") == "true":
        return True
    return False


def is_full_solid(name: str, props: Optional[Dict[str, str]] = None) -> bool:
    """Conservative full-cube solid check for support, wall connection, and fluid retention."""
    s = short_name(name)
    if s in AIR_NAMES or s in FLUID_NAMES or s in GROUNDED_PLANTS or s in HANGING_ONLY:
        return False
    if s in CHAIN_IDS or s in LANTERN_IDS or s in BAR_IDS:
        return False
    if (
        is_stairs(s) or is_fence_like(s) or is_pane_or_bar(s) or is_trapdoor(s)
        or is_door(s) or is_bed(s) or is_sign(s) or is_banner(s)
        or is_button(s) or is_pressure_plate(s) or is_carpet(s) or is_candle(s)
    ):
        return False
    if is_slab(s):
        return bool(props and props.get("type") == "double")
    if s in (
        "torch", "wall_torch", "soul_torch", "soul_wall_torch", "redstone_torch", "redstone_wall_torch",
        "end_rod", "lightning_rod", "ladder", "vine", "glow_lichen", "sculk_vein",
        "campfire", "soul_campfire", "lectern", "anvil", "chipped_anvil", "damaged_anvil",
        "grindstone", "bell", "cauldron", "water_cauldron", "lava_cauldron", "powder_snow_cauldron",
        "hopper", "brewing_stand", "enchanting_table", "end_portal_frame", "chest", "trapped_chest",
        "ender_chest", "decorated_pot", "flower_pot", "Snow", "snow", "scaffolding", "Bamboo",
        "rail", "powered_rail", "detector_rail", "activator_rail", "repeater", "comparator",
        "lever", "tripwire_hook", "tripwire", "cobweb", "pointed_dripstone", "amethyst_cluster",
        "large_amethyst_bud", "medium_amethyst_bud", "small_amethyst_bud",
    ) or s.startswith("potted_") or s.endswith(("_skull", "_head")):
        return False
    return True


def is_fence_like(name: str) -> bool:
    s = short_name(name)
    return is_fence(s) or is_fence_gate(s) or is_wall(s)


def has_sturdy_top(name: str, props: Optional[Dict[str, str]] = None) -> bool:
    """True if torches, lanterns, rails, carpets, or doors can rest on top of this block."""
    s = short_name(name)
    if is_full_solid(s, props):
        return True
    if is_slab(s) and props and props.get("type") in ("top", "double"):
        return True
    if is_stairs(s) and props and props.get("half") == "top":
        return True
    if s in ("hopper", "scaffolding", "Dirt_path", "dirt_path", "farmland", "soul_sand"):
        return True
    if is_fence(s) or is_wall(s):
        return True
    return False


def has_sturdy_bottom(name: str, props: Optional[Dict[str, str]] = None) -> bool:
    """True if chains, hanging lanterns, or hanging signs can hang underneath this block."""
    s = short_name(name)
    if is_full_solid(s, props) or is_leaves(s):
        return True
    if s in CHAIN_IDS or is_fence(s) or is_wall(s):
        return True
    if is_slab(s) and props and props.get("type") in ("bottom", "double"):
        return True
    if is_stairs(s) and props and props.get("half") == "bottom":
        return True
    if is_trapdoor(s) and props and props.get("half") == "top" and props.get("open") == "false":
        return True
    return False


def block_light_emission(name: str, props: Optional[Dict[str, str]] = None) -> int:
    s = short_name(name)
    if props and props.get("lit") == "false" and s in (
        "campfire", "soul_campfire", "redstone_lamp", " furnace", "blast_furnace", "smoker",
        "copper_bulb", "exposed_copper_bulb", "weathered_copper_bulb", "oxidized_copper_bulb",
        "waxed_copper_bulb", "waxed_exposed_copper_bulb", "waxed_weathered_copper_bulb", "waxed_oxidized_copper_bulb",
    ):
        return 0
    if is_candle(s):
        if props and props.get("lit") != "true":
            return 0
        cnt = int(props.get("candles", "1")) if props and props.get("candles", "1").isdigit() else 1
        return min(12, 3 * cnt)
    if s == "sea_pickle" and props:
        if props.get("waterlogged") == "false":
            return 0
        cnt = int(props.get("pickles", "1")) if props.get("pickles", "1").isdigit() else 1
        return 3 + 3 * cnt
    return LIGHT_LEVELS.get(s, 0)


def default_props(name: str) -> Dict[str, str]:
    """Canonical default blockstate properties so exported schematics never omit mandatory keys."""
    s = short_name(name)
    if s in AIR_NAMES:
        return {}
    if is_stairs(s):
        return {"facing": "north", "half": "bottom", "shape": "straight", "waterlogged": "false"}
    if is_slab(s):
        return {"type": "bottom", "waterlogged": "false"}
    if is_wall(s):
        return {"east": "none", "north": "none", "south": "none", "up": "true", "waterlogged": "false", "west": "none"}
    if is_fence(s) or is_pane_or_bar(s):
        return {"east": "false", "north": "false", "south": "false", "waterlogged": "false", "west": "false"}
    if is_fence_gate(s):
        return {"facing": "north", "in_wall": "false", "open": "false", "powered": "false"}
    if is_trapdoor(s):
        return {"facing": "north", "half": "bottom", "open": "false", "powered": "false", "waterlogged": "false"}
    if is_door(s):
        return {"facing": "north", "half": "lower", "hinge": "left", "open": "false", "powered": "false"}
    if is_bed(s):
        return {"facing": "north", "occupied": "false", "part": "foot"}
    if is_leaves(s):
        return {"distance": "7", "persistent": "true", "waterlogged": "false"}
    if is_log_or_pillar(s):
        if s in CHAIN_IDS:
            return {"axis": "y", "waterlogged": "false"}
        return {"axis": "y"}
    if s in LANTERN_IDS:
        return {"hanging": "false", "waterlogged": "false"}
    if s in ("campfire", "soul_campfire"):
        return {"facing": "north", "lit": "true", "signal_fire": "false", "waterlogged": "false"}
    if is_candle(s):
        return {"candles": "1", "lit": "true", "waterlogged": "false"}
    if s in ("wall_torch", "soul_wall_torch"):
        return {"facing": "north"}
    if s == "redstone_wall_torch":
        return {"facing": "north", "lit": "true"}
    if s.endswith("_wall_hanging_sign"):
        return {"facing": "north", "waterlogged": "false"}
    if s.endswith("_hanging_sign"):
        return {"attached": "false", "rotation": "0", "waterlogged": "false"}
    if s.endswith("_wall_sign"):
        return {"facing": "north", "waterlogged": "false"}
    if s.endswith("_sign"):
        return {"rotation": "0", "waterlogged": "false"}
    if s.endswith("_wall_banner"):
        return {"facing": "north"}
    if s.endswith("_banner"):
        return {"rotation": "0"}
    if s in ("chest", "trapped_chest") or s.endswith("copper_chest"):
        return {"facing": "north", "type": "single", "waterlogged": "false"}
    if s == "ender_chest":
        return {"facing": "north", "waterlogged": "false"}
    if s == "barrel":
        return {"facing": "north", "open": "false"}
    if s == "lectern":
        return {"facing": "north", "has_book": "false", "powered": "false"}
    if s in ("furnace", "blast_furnace", "smoker"):
        return {"facing": "north", "lit": "false"}
    if s in ("anvil", "chipped_anvil", "damaged_anvil"):
        return {"facing": "north"}
    if s == "grindstone":
        return {"face": "floor", "facing": "north"}
    if s == "bell":
        return {"attachment": "floor", "facing": "north", "powered": "false"}
    if s == "hopper":
        return {"enabled": "true", "facing": "down"}
    if s in ("end_rod", "lightning_rod"):
        out = {"facing": "up"}
        if s == "lightning_rod":
            out["powered"] = "false"
            out["waterlogged"] = "false"
        return out
    if s == "ladder":
        return {"facing": "north", "waterlogged": "false"}
    if s in ("grass_block", "podzol", "mycelium"):
        return {"snowy": "false"}
    if s in DOUBLE_PLANTS:
        return {"half": "lower"}
    if s in FLUID_NAMES:
        return {"level": "0"}
    if s == "decorated_pot":
        return {"cracked": "false", "facing": "north", "waterlogged": "false"}
    if s == "chiseled_bookshelf":
        return {
            "facing": "north",
            "slot_0_occupied": "false", "slot_1_occupied": "false", "slot_2_occupied": "false",
            "slot_3_occupied": "false", "slot_4_occupied": "false", "slot_5_occupied": "false",
        }
    return {}


def parse_block_spec(
    spec: str | Tuple[str, Dict[str, str]],
    extra_props: Optional[Dict[str, object]] = None,
    data_version: int = DEFAULT_DATA_VERSION,
) -> Tuple[str, Dict[str, str]]:
    """Parse `'minecraft:spruce_stairs[facing=east,half=top]'` + overrides -> `(full_name, props)`."""
    if isinstance(spec, tuple) and len(spec) == 2:
        raw_nm, raw_pr = spec
        nm = full_name(raw_nm, data_version=data_version)
        props = dict(default_props(nm))
        if raw_pr:
            for k, v in raw_pr.items():
                if v is not None:
                    props[str(k)] = str(v).lower() if isinstance(v, bool) else str(v)
    else:
        raw = str(spec).strip()
        inline: Dict[str, str] = {}
        if "[" in raw and raw.endswith("]"):
            raw, rest = raw[:-1].split("[", 1)
            for kv in rest.split(","):
                kv = kv.strip()
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    inline[k.strip()] = v.strip()
        nm = full_name(raw, data_version=data_version)
        props = dict(default_props(nm))
        props.update(inline)

    if extra_props:
        for k, v in extra_props.items():
            if v is None:
                continue
            props[str(k)] = str(v).lower() if isinstance(v, bool) else str(v)

    if is_air(nm):
        return "minecraft:air", {}
    return nm, props


def format_blockstate(name: str, props: Optional[Dict[str, str]] = None) -> str:
    if not props:
        return name
    kv = ",".join(f"{k}={props[k]}" for k in sorted(props))
    return f"{name}[{kv}]"


# Representative RGB colors for fast 2D blueprints & 120x120 Litematica PreviewImageData thumbnails
_DYE_RGB: Dict[str, Tuple[int, int, int]] = {
    "white": (235, 238, 240), "orange": (224, 118, 30), "magenta": (184, 68, 178),
    "light_blue": (72, 168, 218), "yellow": (240, 198, 44), "lime": (116, 188, 34),
    "pink": (234, 142, 172), "gray": (68, 74, 78), "light_gray": (152, 152, 146),
    "cyan": (24, 148, 156), "purple": (126, 48, 174), "blue": (52, 68, 168),
    "brown": (118, 76, 44), "green": (88, 118, 32), "red": (164, 42, 38), "black": (28, 30, 35),
}

_MATERIAL_RGB: Tuple[Tuple[str, Tuple[int, int, int]], ...] = (
    ("pale_oak_leaves", (148, 156, 144)),
    ("pale_oak", (222, 214, 206)),
    ("dark_oak", (68, 46, 26)),
    ("spruce", (112, 82, 48)),
    ("birch", (210, 196, 148)),
    ("jungle", (162, 116, 82)),
    ("acacia", (176, 94, 52)),
    ("mangrove", (118, 52, 48)),
    ("cherry_leaves", (242, 168, 196)),
    ("cherry", (222, 168, 164)),
    ("bamboo", (196, 178, 78)),
    ("crimson", (118, 46, 76)),
    ("warped", (44, 132, 126)),
    ("oak_leaves", (72, 134, 54)),
    ("azalea_leaves", (92, 146, 62)),
    ("leaves", (68, 128, 52)),
    ("oak", (162, 130, 78)),
    ("oxidized_copper", (78, 164, 136)),
    ("weathered_copper", (104, 152, 112)),
    ("exposed_copper", (162, 124, 102)),
    ("copper", (194, 108, 76)),
    ("resin", (214, 96, 36)),
    ("deepslate", (74, 76, 82)),
    ("blackstone", (46, 42, 50)),
    ("basalt", (78, 78, 86)),
    ("tuff", (114, 116, 108)),
    ("mossy_stone_brick", (108, 128, 102)),
    ("stone_brick", (128, 128, 132)),
    ("nether_brick", (58, 32, 38)),
    ("mud_brick", (142, 108, 82)),
    ("packed_mud", (144, 112, 84)),
    ("brick", (156, 86, 68)),
    ("granite", (154, 108, 92)),
    ("diorite", (206, 206, 210)),
    ("andesite", (136, 138, 138)),
    ("calcite", (226, 228, 224)),
    ("quartz", (236, 232, 224)),
    ("sandstone", (218, 204, 156)),
    ("red_sand", (188, 102, 42)),
    ("sand", (222, 212, 164)),
    ("prismarine", (96, 164, 152)),
    ("dark_prismarine", (54, 96, 84)),
    ("nether_brick", (58, 32, 38)),
    ("purpur", (168, 124, 168)),
    ("amethyst", (142, 96, 196)),
    ("gold", (242, 204, 62)),
    ("iron", (196, 198, 202)),
    ("anvil", (72, 72, 76)),
    ("hopper", (82, 82, 88)),
    ("chain", (68, 72, 80)),
    ("lantern", (246, 196, 92)),
    ("campfire", (236, 148, 56)),
    ("glowstone", (244, 214, 122)),
    ("sea_lantern", (198, 234, 228)),
    ("shroomlight", (242, 154, 82)),
    ("froglight", (244, 232, 176)),
    ("water", (52, 112, 214)),
    ("lava", (238, 104, 28)),
    ("grass_block", (98, 158, 66)),
    ("moss", (88, 138, 52)),
    ("podzol", (108, 76, 46)),
    ("dirt", (134, 96, 66)),
    ("cobblestone", (126, 126, 128)),
    ("stone", (132, 132, 136)),
    ("glass", (182, 218, 232)),
)


def block_rgb(name: str) -> Tuple[int, int, int]:
    s = short_name(name)
    if s in AIR_NAMES:
        return (0, 0, 0)
    for col, rgb in _DYE_RGB.items():
        if s.startswith(col + "_"):
            if "terracotta" in s:
                return (int(rgb[0] * 0.78 + 30), int(rgb[1] * 0.72 + 22), int(rgb[2] * 0.68 + 18))
            return rgb
    for token, rgb in _MATERIAL_RGB:
        if token in s:
            return rgb
    return (148, 148, 154)

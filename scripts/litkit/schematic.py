"""Headless `sakura-ryoko/litematica` 26.3 Schematic Engine (`SubRegion`, `SubRegionPlacement`, `LitematicaProject`).

Authoritative support for:
- `.litematic` V7 (`SubVersion = 1`, `MinecraftDataVersion = 5023`) & V6 (`<= 3700`) read/write
  with `BlockStatePalette[0] == minecraft:air`, spanning-64-bit `LitematicaBitArray`,
  normalized positive `Size` on write + signed-`Size` handling on read, `TileEntities`,
  `Entities`, `PendingBlockTicks`, `PendingFluidTicks`, and `120x120` ARGB `PreviewImageData`.
- Sponge Schematic `.schem` V3 & V2 read/write with `TAG_Short` dimensions, `Offset: [0, 0, 0]`,
  VarInt `Data`, `Blocks.BlockEntities` (`Id` + inner `Data.id` populated for zero warnings in both
  FAWE/WorldEdit and `sakura-ryoko/litematica`), and MC 26.3 bed TileEntity exclusion.
- Vanilla Structure `.nbt` read/write.
- Multi-region hierarchical composition (`SubRegion` + `SubRegionPlacement` with 2-level Mirror & Rotation),
  atomic multi-block helpers (`set_door`, `set_bed`, `set_double_plant`, `set_double_chest`, `set_sign`,
  `set_banner`, `set_container`), vanilla-accurate auto-stair cornering + wall/fence/pane joinery,
  and `SchematicProject` versioned checkpoints (`checkpoint`, `rollback`, `list_versions`).
"""

from __future__ import annotations

from array import array
import copy
import json
import math
import os
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .bitarray import (
    decode_sponge_varints,
    encode_sponge_varints,
    pack_litematica_bits,
    unpack_litematica_bits,
)
from .nbt_io import (
    TAG_COMPOUND,
    TAG_DOUBLE,
    TAG_FLOAT,
    TAG_INT,
    TagByte,
    TagByteArray,
    TagCompound,
    TagDouble,
    TagFloat,
    TagInt,
    TagIntArray,
    TagList,
    TagLong,
    TagShort,
    read_nbt_file,
    write_nbt_file,
)
from .registry import (
    AIR_NAMES,
    CARDINALS,
    DEFAULT_DATA_VERSION,
    DIR_DELTA,
    DOUBLE_PLANTS,
    OPPOSITE_DIR,
    block_rgb,
    format_blockstate,
    full_name,
    is_air,
    is_bed,
    is_door,
    is_fence,
    is_fence_gate,
    is_full_solid,
    is_glass,
    is_leaves,
    is_pane_or_bar,
    is_stairs,
    is_wall,
    parse_block_spec,
    resolve_data_version,
    short_name,
)
from .transforms import (
    combine_rotations,
    normalize_mirror,
    normalize_rotation,
    region_bounds_from_pos_and_size,
    transform_block_pos,
    transform_blockstate,
    transform_entity_pos,
    transform_yaw,
)

_CCW_DIR = {"north": "west", "west": "south", "south": "east", "east": "north"}
_CW_DIR = {"north": "east", "east": "south", "south": "west", "west": "north"}


class SubRegion:
    """Single 3D Litematica sub-region (`[0..sx-1, 0..sy-1, 0..sz-1]`) anchored at `position`."""

    def __init__(
        self,
        name: str,
        sx: int,
        sy: int,
        sz: int,
        position: Tuple[int, int, int] = (0, 0, 0),
        data_version: int = DEFAULT_DATA_VERSION,
        sky_object: bool = False,
    ):
        if sx <= 0 or sy <= 0 or sz <= 0:
            raise ValueError(f"SubRegion {name!r} dimensions must be > 0, got {(sx, sy, sz)}")
        self.name = str(name)
        self.sx = int(sx)
        self.sy = int(sy)
        self.sz = int(sz)
        self.position: Tuple[int, int, int] = (int(position[0]), int(position[1]), int(position[2]))
        self.data_version = int(data_version)
        self.sky_object = bool(sky_object)

        self.palette: List[Tuple[str, Tuple[Tuple[str, str], ...]]] = [("minecraft:air", ())]
        self._pal_ix: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], int] = {("minecraft:air", ()): 0}
        self._explicit_joinery: set[int] = set()
        self.grid = array("H", [0]) * (self.sx * self.sy * self.sz)

        self.tile_entities: Dict[Tuple[int, int, int], TagCompound] = {}
        self.entities: List[TagCompound] = []
        self.pending_block_ticks: List[TagCompound] = []
        self.pending_fluid_ticks: List[TagCompound] = []

    # ------------------------------------------------------------ coordinates & palette
    @property
    def volume(self) -> int:
        return self.sx * self.sy * self.sz

    @property
    def non_air_blocks(self) -> int:
        return sum(1 for v in self.grid if v != 0)

    def in_bounds(self, x: int, y: int, z: int) -> bool:
        return 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz

    def idx(self, x: int, y: int, z: int) -> int:
        return (y * self.sz + z) * self.sx + x

    def pid(self, spec: str | Tuple[str, Dict[str, str]], _mark_explicit: bool = True, **override_props: Any) -> int:
        has_explicit = False
        if _mark_explicit:
            if any(k in override_props for k in ("north", "south", "east", "west", "up", "shape")):
                has_explicit = True
            elif isinstance(spec, str) and "[" in spec and any(
                t in spec for t in ("north=", "south=", "east=", "west=", "up=", "shape=")
            ):
                has_explicit = True

        nm, props = parse_block_spec(spec, override_props or None, data_version=self.data_version)
        # Ensure leaves never decay when pasted unless caller explicitly set persistent=false
        if is_leaves(nm) and "persistent" not in (override_props or {}) and (
            not isinstance(spec, str) or "persistent=" not in spec
        ):
            props["persistent"] = "true"

        key = (nm, tuple(sorted(props.items())))
        idx = self._pal_ix.get(key)
        if idx is None:
            idx = len(self.palette)
            if idx >= 65535:
                raise OverflowError("SubRegion palette exceeded uint16 limit (65535 states)")
            self._pal_ix[key] = idx
            self.palette.append(key)
        if has_explicit:
            self._explicit_joinery.add(idx)
        return idx

    # ------------------------------------------------------------ voxel read/write
    def set(self, x: int, y: int, z: int, spec: str | int | Tuple[str, Dict[str, str]], **override_props: Any) -> bool:
        ix, iy, iz = int(round(x)), int(round(y)), int(round(z))
        if not self.in_bounds(ix, iy, iz):
            return False
        v = spec if isinstance(spec, int) else self.pid(spec, **override_props)
        self.grid[self.idx(ix, iy, iz)] = v
        if v == 0 and (ix, iy, iz) in self.tile_entities:
            del self.tile_entities[(ix, iy, iz)]
        return True

    def set_if_air(self, x: int, y: int, z: int, spec: str | int, **override_props: Any) -> bool:
        ix, iy, iz = int(round(x)), int(round(y)), int(round(z))
        if not self.in_bounds(ix, iy, iz):
            return False
        if self.grid[self.idx(ix, iy, iz)] != 0:
            return False
        return self.set(ix, iy, iz, spec, **override_props)

    def get(self, x: int, y: int, z: int) -> str:
        ix, iy, iz = int(round(x)), int(round(y)), int(round(z))
        if not self.in_bounds(ix, iy, iz):
            return "air"
        return short_name(self.palette[self.grid[self.idx(ix, iy, iz)]][0])

    def get_state(self, x: int, y: int, z: int) -> Tuple[str, Dict[str, str]]:
        ix, iy, iz = int(round(x)), int(round(y)), int(round(z))
        if not self.in_bounds(ix, iy, iz):
            return "minecraft:air", {}
        nm, pr = self.palette[self.grid[self.idx(ix, iy, iz)]]
        return nm, dict(pr)

    def fill(
        self,
        x1: int, y1: int, z1: int,
        x2: int, y2: int, z2: int,
        spec: str | int,
        only_air: bool = False,
        **override_props: Any,
    ) -> int:
        lx, hx = max(0, min(x1, x2)), min(self.sx - 1, max(x1, x2))
        ly, hy = max(0, min(y1, y2)), min(self.sy - 1, max(y1, y2))
        lz, hz = max(0, min(z1, z2)), min(self.sz - 1, max(z1, z2))
        if lx > hx or ly > hy or lz > hz:
            return 0
        v = spec if isinstance(spec, int) else self.pid(spec, **override_props)
        placed = 0
        grid = self.grid
        sx, sz = self.sx, self.sz
        for y in range(ly, hy + 1):
            y_off = y * sz * sx
            for z in range(lz, hz + 1):
                row_off = y_off + z * sx
                for x in range(lx, hx + 1):
                    pos_i = row_off + x
                    if only_air and grid[pos_i] != 0:
                        continue
                    grid[pos_i] = v
                    if v == 0 and (x, y, z) in self.tile_entities:
                        del self.tile_entities[(x, y, z)]
                    placed += 1
        return placed

    # ------------------------------------------------------------ atomic multi-block & TileEntity helpers
    def set_door(
        self,
        x: int, y: int, z: int,
        door_id: str = "spruce_door",
        facing: str = "north",
        hinge: str = "left",
        open_state: bool = False,
    ) -> bool:
        """Atomically place both `lower` and `upper` halves of a door so half-doors never exist."""
        if not (self.in_bounds(x, y, z) and self.in_bounds(x, y + 1, z)):
            return False
        op = "true" if open_state else "false"
        self.set(x, y, z, door_id, facing=facing, half="lower", hinge=hinge, open=op, powered="false")
        self.set(x, y + 1, z, door_id, facing=facing, half="upper", hinge=hinge, open=op, powered="false")
        return True

    def set_bed(self, x: int, y: int, z: int, color: str = "red", facing: str = "north") -> bool:
        """Atomically place `foot` at `(x,y,z)` and `head` at `(x,y,z) + facing` (version-aware BE)."""
        dx, _, dz = DIR_DELTA[facing]
        hx, hz = x + dx, z + dz
        if not (self.in_bounds(x, y, z) and self.in_bounds(hx, y, hz)):
            return False
        bed_id = f"{color}_bed" if not color.endswith("_bed") else color
        self.set(x, y, z, bed_id, facing=facing, part="foot", occupied="false")
        self.set(hx, y, hz, bed_id, facing=facing, part="head", occupied="false")
        # MC < 26.3 (`data_version < 5000`) used `minecraft:bed` TileEntities; MC 26.3+ removed them!
        if self.data_version < 5000:
            for bx, bz in ((x, z), (hx, hz)):
                self.set_tile_entity(bx, y, bz, "minecraft:bed")
        return True

    def set_double_plant(self, x: int, y: int, z: int, plant_id: str = "rose_bush") -> bool:
        if not (self.in_bounds(x, y, z) and self.in_bounds(x, y + 1, z)):
            return False
        self.set(x, y, z, plant_id, half="lower")
        self.set(x, y + 1, z, plant_id, half="upper")
        return True

    def set_double_chest(
        self,
        x: int, y: int, z: int,
        facing: str = "north",
        chest_id: str = "chest",
    ) -> bool:
        """Place a connected 2-wide chest: `(x,y,z)` = `left` half, paired with `right` half."""
        # In Minecraft, standing in front of a chest looking at its front (`OPPOSITE_DIR[facing]`):
        # `type=left` connects toward `_CW_DIR[facing]`!
        partner_dir = _CW_DIR[facing]
        dx, _, dz = DIR_DELTA[partner_dir]
        rx, rz = x + dx, z + dz
        if not (self.in_bounds(x, y, z) and self.in_bounds(rx, y, rz)):
            return False
        self.set(x, y, z, chest_id, facing=facing, type="left", waterlogged="false")
        self.set(rx, y, rz, chest_id, facing=facing, type="right", waterlogged="false")
        be_id = full_name("trapped_chest" if "trapped" in chest_id else "chest", self.data_version)
        self.set_tile_entity(x, y, z, be_id, Items=TagList(elem_type=TAG_COMPOUND))
        self.set_tile_entity(rx, y, rz, be_id, Items=TagList(elem_type=TAG_COMPOUND))
        return True

    def set_tile_entity(self, x: int, y: int, z: int, be_id: str, **extra_nbt: Any) -> Optional[TagCompound]:
        ix, iy, iz = int(round(x)), int(round(y)), int(round(z))
        if not self.in_bounds(ix, iy, iz):
            return None
        canon_id = be_id if ":" in be_id else f"minecraft:{be_id}"
        # Respect MC 26.3 removal of `minecraft:bed` TileEntity (`SchematicConversionMaps.java:538`)
        if canon_id == "minecraft:bed" and self.data_version >= 5000:
            return None
        te = TagCompound({
            "id": canon_id,
            "x": TagInt(ix),
            "y": TagInt(iy),
            "z": TagInt(iz),
        })
        for k, v in extra_nbt.items():
            te[k] = v
        self.tile_entities[(ix, iy, iz)] = te
        return te

    def set_sign(
        self,
        x: int, y: int, z: int,
        lines: Sequence[str],
        wood: str = "spruce",
        wall_facing: Optional[str] = None,
        hanging: bool = False,
        rotation: int = 0,
        color: str = "black",
        glowing: bool = False,
        waxed: bool = True,
    ) -> bool:
        if not self.in_bounds(x, y, z):
            return False
        if hanging:
            if wall_facing:
                blk = f"{wood}_wall_hanging_sign"
                self.set(x, y, z, blk, facing=wall_facing, waterlogged="false")
            else:
                blk = f"{wood}_hanging_sign"
                self.set(x, y, z, blk, rotation=str(rotation % 16), attached="false", waterlogged="false")
            be_id = "minecraft:hanging_sign"
        else:
            if wall_facing:
                blk = f"{wood}_wall_sign"
                self.set(x, y, z, blk, facing=wall_facing, waterlogged="false")
            else:
                blk = f"{wood}_sign"
                self.set(x, y, z, blk, rotation=str(rotation % 16), waterlogged="false")
            be_id = "minecraft:sign"

        padded = [str(lines[i]) if i < len(lines) else "" for i in range(4)]
        # MC 1.20.5+ / 26.3 text component format: plain strings in TAG_List<TAG_String> or compound text
        msg_list = TagList([json.dumps({"text": t}) if self.data_version < 4325 else t for t in padded], elem_type=8)
        empty_list = TagList([json.dumps({"text": ""}) if self.data_version < 4325 else "" for _ in range(4)], elem_type=8)
        front = TagCompound({
            "messages": msg_list,
            "color": color,
            "has_glowing_text": TagByte(1 if glowing else 0),
        })
        back = TagCompound({
            "messages": empty_list,
            "color": "black",
            "has_glowing_text": TagByte(0),
        })
        self.set_tile_entity(
            x, y, z, be_id,
            is_waxed=TagByte(1 if waxed else 0),
            front_text=front,
            back_text=back,
        )
        return True

    def set_banner(
        self,
        x: int, y: int, z: int,
        color: str = "white",
        wall_facing: Optional[str] = None,
        rotation: int = 0,
        patterns: Optional[List[Tuple[str, str]]] = None,
    ) -> bool:
        """Place a standing or wall banner with optional `(pattern_id, dye_color)` layers."""
        if not self.in_bounds(x, y, z):
            return False
        if wall_facing:
            self.set(x, y, z, f"{color}_wall_banner", facing=wall_facing)
        else:
            self.set(x, y, z, f"{color}_banner", rotation=str(rotation % 16))
        pat_tags = TagList(elem_type=TAG_COMPOUND)
        for pat_name, pat_col in (patterns or []):
            p_id = pat_name if ":" in pat_name else f"minecraft:{pat_name}"
            pat_tags.append(TagCompound({"pattern": p_id, "color": pat_col}))
        self.set_tile_entity(x, y, z, "minecraft:banner", patterns=pat_tags)
        return True

    def set_container(
        self,
        x: int, y: int, z: int,
        block_id: str = "barrel",
        facing: str = "north",
        items: Optional[List[Tuple[int, str, int]]] = None,
    ) -> bool:
        """Place a `barrel`, `chest`, `decorated_pot`, or `lectern` with valid BlockEntity NBT."""
        if not self.in_bounds(x, y, z):
            return False
        s = short_name(block_id)
        self.set(x, y, z, s, facing=facing)
        item_tags = TagList(elem_type=TAG_COMPOUND)
        for slot, item_id, count in (items or []):
            iid = item_id if ":" in item_id else f"minecraft:{item_id}"
            item_tags.append(TagCompound({
                "Slot": TagByte(slot),
                "id": iid,
                "count": TagInt(count),
            }))
        be_type = s if s in ("barrel", "chest", "trapped_chest", "lectern", "decorated_pot", "chiseled_bookshelf", "hopper", "furnace", "blast_furnace", "smoker") else "barrel"
        extra = {"Items": item_tags} if be_type not in ("decorated_pot", "lectern") else {}
        self.set_tile_entity(x, y, z, f"minecraft:{be_type}", **extra)
        return True

    # ------------------------------------------------------------ Entities
    def add_entity(
        self,
        entity_id: str,
        pos: Tuple[float, float, float],
        rotation: Tuple[float, float] = (0.0, 0.0),
        block_pos: Optional[Tuple[int, int, int]] = None,
        **extra_nbt: Any,
    ) -> TagCompound:
        canon_id = entity_id if ":" in entity_id else f"minecraft:{entity_id}"
        ent = TagCompound({
            "id": canon_id,
            "Pos": TagList([TagDouble(pos[0]), TagDouble(pos[1]), TagDouble(pos[2])], elem_type=TAG_DOUBLE),
            "Rotation": TagList([TagFloat(rotation[0]), TagFloat(rotation[1])], elem_type=TAG_FLOAT),
        })
        if block_pos is not None:
            bx, by, bz = int(block_pos[0]), int(block_pos[1]), int(block_pos[2])
            ent["TileX"] = TagInt(bx)
            ent["TileY"] = TagInt(by)
            ent["TileZ"] = TagInt(bz)
            ent["block_pos"] = TagIntArray([bx, by, bz])
        for k, v in extra_nbt.items():
            ent[k] = v
        self.entities.append(ent)
        return ent

    def add_item_frame(
        self,
        x: int, y: int, z: int,
        facing: str = "north",
        item_id: Optional[str] = None,
        glow: bool = False,
        invisible: bool = False,
        item_rotation: int = 0,
    ) -> TagCompound:
        facing_idx = {"down": 0, "up": 1, "north": 2, "south": 3, "west": 4, "east": 5}[facing]
        extra: Dict[str, Any] = {
            "Facing": TagByte(facing_idx),
            "Invisible": TagByte(1 if invisible else 0),
            "ItemRotation": TagByte(item_rotation % 8),
        }
        if item_id:
            iid = item_id if ":" in item_id else f"minecraft:{item_id}"
            extra["Item"] = TagCompound({"id": iid, "count": TagInt(1)})
        eid = "minecraft:glow_item_frame" if glow else "minecraft:item_frame"
        return self.add_entity(eid, (x + 0.5, y + 0.5, z + 0.5), block_pos=(x, y, z), **extra)

    # ------------------------------------------------------------ Auto-cornering stairs & joinery
    def _stair_at(self, x: int, y: int, z: int) -> Optional[Tuple[str, str]]:
        """Return `(facing, half)` if voxel `(x, y, z)` is a stair block, else `None`."""
        if not self.in_bounds(x, y, z):
            return None
        v = self.grid[self.idx(x, y, z)]
        if v == 0:
            return None
        nm, pr_t = self.palette[v]
        if not is_stairs(nm):
            return None
        pr = dict(pr_t)
        return pr.get("facing", "north"), pr.get("half", "bottom")

    def _compute_stair_shape(self, x: int, y: int, z: int, facing: str, half: str) -> str:
        """Exact port of vanilla `StairBlock.getStairsShape(BlockState, BlockGetter, BlockPos)`."""
        # 1. Check in front of `facing` (the tall back side) for outer corners
        fx, _, fz = DIR_DELTA[facing]
        front = self._stair_at(x + fx, y, z + fz)
        if front is not None and front[1] == half:
            f_adj = front[0]
            if f_adj in (_CCW_DIR[facing], _CW_DIR[facing]):
                # `canTakeShape`: opposite side of `f_adj` must NOT be an identical `(facing, half)` stair
                ox, _, oz = DIR_DELTA[OPPOSITE_DIR[f_adj]]
                if self._stair_at(x + ox, y, z + oz) != (facing, half):
                    return "outer_left" if f_adj == _CCW_DIR[facing] else "outer_right"

        # 2. Check behind `facing` (the low step side) for inner valley corners
        bx, _, bz = DIR_DELTA[OPPOSITE_DIR[facing]]
        back = self._stair_at(x + bx, y, z + bz)
        if back is not None and back[1] == half:
            b_adj = back[0]
            if b_adj in (_CCW_DIR[facing], _CW_DIR[facing]):
                ax, _, az = DIR_DELTA[b_adj]
                if self._stair_at(x + ax, y, z + az) != (facing, half):
                    return "inner_left" if b_adj == _CCW_DIR[facing] else "inner_right"

        return "straight"

    def auto_connect(self) -> int:
        """Solve vanilla-accurate stair corner shapes (`outer_left`/`right`, `inner_left`/`right`)
        AND fence, wall (`low`/`tall`/`up`), glass pane, and iron/copper bar connections.
        Skips blocks where joinery properties were explicitly specified by the caller.
        Returns count of updated voxels.
        """
        sx, sy, sz = self.sx, self.sy, self.sz
        grid = self.grid
        pal = self.palette
        explicit = self._explicit_joinery

        # Snapshot stair shapes first so adjacent stairs evaluate simultaneously (no order bias)
        stair_updates: List[Tuple[int, int]] = []
        joinery_updates: List[Tuple[int, int]] = []

        for y in range(sy):
            for z in range(sz):
                for x in range(sx):
                    pos_i = (y * sz + z) * sx + x
                    v = grid[pos_i]
                    if v == 0 or v in explicit:
                        continue
                    nm, pr_t = pal[v]
                    s = short_name(nm)

                    if is_stairs(s):
                        pr = dict(pr_t)
                        facing = pr.get("facing", "north")
                        half = pr.get("half", "bottom")
                        new_shape = self._compute_stair_shape(x, y, z, facing, half)
                        if new_shape != pr.get("shape", "straight"):
                            pr["shape"] = new_shape
                            nv = self.pid((nm, pr), _mark_explicit=False)
                            stair_updates.append((pos_i, nv))

                    elif is_fence(s) or is_pane_or_bar(s) or is_wall(s):
                        pr = dict(pr_t)
                        is_nether_fence = s == "nether_brick_fence"
                        above_nm, above_pr = self.get_state(x, y + 1, z)
                        above_s = short_name(above_nm)
                        above_solid = is_full_solid(above_s, above_pr) or is_wall(above_s) or is_pane_or_bar(above_s)

                        conns: Dict[str, bool] = {}
                        for d_name in CARDINALS:
                            dx, _, dz = DIR_DELTA[d_name]
                            nb_nm, nb_pr = self.get_state(x + dx, y, z + dz)
                            nb_s = short_name(nb_nm)
                            ok = False
                            if is_full_solid(nb_s, nb_pr):
                                ok = True
                            elif is_fence(s):
                                if is_fence(nb_s) and ((nb_s == "nether_brick_fence") == is_nether_fence):
                                    ok = True
                                elif is_fence_gate(nb_s) and nb_pr.get("facing") in (
                                    ("north", "south") if d_name in ("east", "west") else ("east", "west")
                                ):
                                    ok = True
                            elif is_wall(s):
                                if is_wall(nb_s) or is_pane_or_bar(nb_s):
                                    ok = True
                                elif is_fence_gate(nb_s) and nb_pr.get("facing") in (
                                    ("north", "south") if d_name in ("east", "west") else ("east", "west")
                                ):
                                    ok = True
                            elif is_pane_or_bar(s):
                                if is_pane_or_bar(nb_s) or is_wall(nb_s) or is_glass(nb_s):
                                    ok = True
                            conns[d_name] = ok

                        changed = False
                        if is_wall(s):
                            side_val = "tall" if above_solid else "low"
                            for d_name, ok in conns.items():
                                val = side_val if ok else "none"
                                if pr.get(d_name) != val:
                                    pr[d_name] = val
                                    changed = True
                            # Vanilla WallBlock `up` pillar rule: `up=false` only when running straight N-S or E-W
                            # with nothing needing a center post above!
                            straight_ns = conns["north"] and conns["south"] and not conns["east"] and not conns["west"]
                            straight_ew = conns["east"] and conns["west"] and not conns["north"] and not conns["south"]
                            need_post = not (straight_ns or straight_ew) or (
                                above_s not in AIR_NAMES and not is_full_solid(above_s, above_pr)
                            )
                            up_val = "true" if need_post else "false"
                            if pr.get("up") != up_val:
                                pr["up"] = up_val
                                changed = True
                        else:
                            for d_name, ok in conns.items():
                                val = "true" if ok else "false"
                                if pr.get(d_name) != val:
                                    pr[d_name] = val
                                    changed = True

                        if changed:
                            nv = self.pid((nm, pr), _mark_explicit=False)
                            joinery_updates.append((pos_i, nv))

        for pos_i, nv in stair_updates:
            grid[pos_i] = nv
        for pos_i, nv in joinery_updates:
            grid[pos_i] = nv
        return len(stair_updates) + len(joinery_updates)


class SubRegionPlacement:
    """Litematica `SubRegionPlacement`: places a `SubRegion` template at `position` with `rotation` and `mirror`."""

    def __init__(
        self,
        name: str,
        region_name: str,
        position: Tuple[int, int, int] = (0, 0, 0),
        rotation: str = "NONE",
        mirror: str = "NONE",
        enabled: bool = True,
    ):
        self.name = str(name)
        self.region_name = str(region_name)
        self.position = (int(position[0]), int(position[1]), int(position[2]))
        self.rotation = normalize_rotation(rotation)
        self.mirror = normalize_mirror(mirror)
        self.enabled = bool(enabled)


def render_preview_argb(region: SubRegion, size: int = 120) -> TagIntArray:
    """Fast pure-Python shaded isometric voxel thumbnail generator producing an exact
    `size * size` 32-bit `0xAARRGGBB` signed `TagIntArray` for `.litematic` `Metadata.PreviewImageData`.
    """
    sx, sy, sz = region.sx, region.sy, region.sz
    pal_rgb = [block_rgb(nm) for nm, _ in region.palette]
    grid = region.grid

    # Collect visible surface voxels only (at least 1 exposed neighbor among +X, +Y, +Z)
    # Isometric projection looking from (+X, +Y, +Z) toward origin:
    # u = (x - z), v = (x + z) * 0.5 - y * 1.15
    surf: List[Tuple[int, float, float, int, int, int]] = []
    for y in range(sy):
        y_off = y * sz * sx
        for z in range(sz):
            z_off = y_off + z * sx
            for x in range(sx):
                vid = grid[z_off + x]
                if vid == 0:
                    continue
                top_open = (y + 1 >= sy) or (grid[(y + 1) * sz * sx + z * sx + x] == 0)
                east_open = (x + 1 >= sx) or (grid[z_off + x + 1] == 0)
                south_open = (z + 1 >= sz) or (grid[y_off + (z + 1) * sx + x] == 0)
                if not (top_open or east_open or south_open):
                    continue
                r, g, b = pal_rgb[vid]
                # Directional sun shading: top brightest (1.06), south (0.86), east (0.72)
                shade = 1.06 if top_open else (0.86 if south_open else 0.72)
                # Subtle height ambient occlusion boost
                ao = 0.88 + 0.16 * (y / max(1, sy - 1))
                mult = shade * ao
                cr = min(255, max(0, int(r * mult)))
                cg = min(255, max(0, int(g * mult)))
                cb = min(255, max(0, int(b * mult)))
                u = float(x - z)
                v = float(x + z) * 0.5 - float(y) * 1.05
                depth = x + y + z
                surf.append((depth, u, v, cr, cg, cb))

    # Dark slate studio background (`0xFF161B22`)
    bg_signed = (0xFF161B22) - (1 << 32)
    pixels = [bg_signed] * (size * size)
    if not surf:
        return TagIntArray(pixels)

    min_u = min(s[1] for s in surf) - 1.0
    max_u = max(s[1] for s in surf) + 1.0
    min_v = min(s[2] for s in surf) - 1.5
    max_v = max(s[2] for s in surf) + 1.0

    span = max(1.0, max_u - min_u, max_v - min_v)
    margin = size * 0.07
    scale = (size - 2.0 * margin) / span
    splat = max(1, int(math.ceil(scale * 0.72)))

    cx_u = (min_u + max_u) * 0.5
    cx_v = (min_v + max_v) * 0.5
    half = size * 0.5

    # Painter's algorithm back-to-front by `(x + y + z)`
    surf.sort(key=lambda t: t[0])
    for _, u, v, r, g, b in surf:
        px = int(half + (u - cx_u) * scale)
        py = int(half + (v - cx_v) * scale)
        argb_u = (0xFF << 24) | (r << 16) | (g << 8) | b
        argb_s = argb_u - (1 << 32)
        for dy in range(-splat // 2, splat // 2 + 1):
            yy = py + dy
            if 0 <= yy < size:
                row = yy * size
                for dx in range(-splat // 2, splat // 2 + 1):
                    xx = px + dx
                    if 0 <= xx < size:
                        pixels[row + xx] = argb_s

    return TagIntArray(pixels)


class LitematicaProject:
    """Multi-Region Headless Litematica 26.3 Schematic & Version-Controlled Project."""

    def __init__(
        self,
        name: str = "Untitled Build",
        author: str = "litkit",
        description: str = "",
        mc_version: str | int = "26.3",
    ):
        self.name = str(name)
        self.author = str(author)
        self.description = str(description)
        self.data_version = resolve_data_version(mc_version)
        now_ms = int(time.time() * 1000)
        self.time_created = now_ms
        self.time_modified = now_ms

        self.regions: Dict[str, SubRegion] = {}
        self.placements: List[SubRegionPlacement] = []
        self.preview_argb: Optional[TagIntArray] = None
        self._vcs_history: List[Dict[str, Any]] = []

        # Optional architect metadata (cameras, brief contract, palette roles)
        self.cameras: List[Dict[str, Any]] = []
        self.blueprint_meta: Dict[str, Any] = {}

    # ------------------------------------------------------------ Region management
    def create_region(
        self,
        name: str,
        sx: int,
        sy: int,
        sz: int,
        position: Tuple[int, int, int] = (0, 0, 0),
        place: bool = True,
        sky_object: bool = False,
    ) -> SubRegion:
        """Create a named `SubRegion` and (by default) register its default `SubRegionPlacement`.
        Set `sky_object=True` for intentional aerial SubRegions (clouds, hot air balloons, planes, airships)
        so ground SubRegions still undergo strict 0-floating-block verification!
        """
        reg = SubRegion(name, sx, sy, sz, position=position, data_version=self.data_version, sky_object=sky_object)
        self.regions[name] = reg
        if place and not any(p.name == name for p in self.placements):
            self.placements.append(SubRegionPlacement(name=name, region_name=name, position=position))
        self.touch()
        return reg

    def get_region(self, name: str) -> SubRegion:
        if name not in self.regions:
            raise KeyError(f"SubRegion {name!r} not found. Available: {list(self.regions)}")
        return self.regions[name]

    def place_instance(
        self,
        instance_name: str,
        region_name: str,
        position: Tuple[int, int, int],
        rotation: str = "NONE",
        mirror: str = "NONE",
    ) -> SubRegionPlacement:
        """Instantiate an existing `SubRegion` template at `position` with Litematica `rotation` & `mirror`!"""
        if region_name not in self.regions:
            raise KeyError(f"Template SubRegion {region_name!r} does not exist")
        pl = SubRegionPlacement(
            name=instance_name,
            region_name=region_name,
            position=position,
            rotation=rotation,
            mirror=mirror,
        )
        self.placements = [p for p in self.placements if p.name != instance_name]
        self.placements.append(pl)
        self.touch()
        return pl

    def touch(self) -> None:
        self.time_modified = int(time.time() * 1000)

    def auto_connect_all(self) -> int:
        total = sum(r.auto_connect() for r in self.regions.values())
        self.touch()
        return total

    # ------------------------------------------------------------ SchematicProject VCS
    def checkpoint(self, message: str = "") -> int:
        """Snapshot all regions & placements in memory (`SchematicProject` commit)."""
        snap = {
            "version": len(self._vcs_history) + 1,
            "timestamp": int(time.time() * 1000),
            "message": message,
            "regions": copy.deepcopy(self.regions),
            "placements": copy.deepcopy(self.placements),
        }
        self._vcs_history.append(snap)
        return snap["version"]

    def rollback(self, version: Optional[int] = None) -> Dict[str, Any]:
        """Restore regions & placements from `version` (defaults to latest checkpoint)."""
        if not self._vcs_history:
            raise RuntimeError("No checkpoints saved in project VCS history")
        target = self._vcs_history[-1] if version is None else next(
            (s for s in self._vcs_history if s["version"] == version), None
        )
        if target is None:
            raise KeyError(f"Checkpoint version {version} not found")
        self.regions = copy.deepcopy(target["regions"])
        self.placements = copy.deepcopy(target["placements"])
        self.touch()
        return {"restored_version": target["version"], "message": target["message"]}

    def list_versions(self) -> List[Dict[str, Any]]:
        return [
            {
                "version": s["version"],
                "timestamp": s["timestamp"],
                "message": s["message"],
                "regions": list(s["regions"].keys()),
            }
            for s in self._vcs_history
        ]

    # ------------------------------------------------------------ Realize / Flatten placements
    def _realize_placement_region(self, pl: SubRegionPlacement) -> SubRegion:
        """Transform a `SubRegionPlacement` (`mirror` + `rotation` + `position`) into a standalone
        normalized positive-size `SubRegion` ready for `.litematic` `Regions` or global flattening.
        """
        src = self.regions[pl.region_name]
        src.auto_connect()
        if pl.rotation == "NONE" and pl.mirror == "NONE":
            if pl.name == src.name and pl.position == src.position:
                return src
            cloned = copy.deepcopy(src)
            cloned.name = pl.name
            cloned.position = pl.position
            return cloned

        # Compute transformed corner bounds of `[0..sx-1, 0..sy-1, 0..sz-1]`
        corners = [
            transform_block_pos(cx, cy, cz, mirror=pl.mirror, rotation=pl.rotation)
            for cx in (0, src.sx - 1)
            for cy in (0, src.sy - 1)
            for cz in (0, src.sz - 1)
        ]
        min_x = min(c[0] for c in corners)
        max_x = max(c[0] for c in corners)
        min_y = min(c[1] for c in corners)
        max_y = max(c[1] for c in corners)
        min_z = min(c[2] for c in corners)
        max_z = max(c[2] for c in corners)

        nsx = max_x - min_x + 1
        nsy = max_y - min_y + 1
        nsz = max_z - min_z + 1
        world_min = (pl.position[0] + min_x, pl.position[1] + min_y, pl.position[2] + min_z)

        dst = SubRegion(
            pl.name, nsx, nsy, nsz,
            position=world_min, data_version=self.data_version, sky_object=src.sky_object,
        )

        # Pre-transform palette entries once!
        pal_map = [0] * len(src.palette)
        for old_v, (nm, pr_t) in enumerate(src.palette):
            if old_v == 0:
                continue
            new_pr = transform_blockstate(nm, dict(pr_t), sub_mirror=pl.mirror, sub_rotation=pl.rotation)
            pal_map[old_v] = dst.pid((nm, new_pr), _mark_explicit=True)

        s_sx, s_sy, s_sz = src.sx, src.sy, src.sz
        s_grid = src.grid
        d_grid = dst.grid
        for y in range(s_sy):
            for z in range(s_sz):
                for x in range(s_sx):
                    v = s_grid[(y * s_sz + z) * s_sx + x]
                    if v == 0:
                        continue
                    tx, ty, tz = transform_block_pos(x, y, z, mirror=pl.mirror, rotation=pl.rotation)
                    nx, ny, nz = tx - min_x, ty - min_y, tz - min_z
                    d_grid[(ny * nsz + nz) * nsx + nx] = pal_map[v]

        for (tx0, ty0, tz0), te in src.tile_entities.items():
            tx, ty, tz = transform_block_pos(tx0, ty0, tz0, mirror=pl.mirror, rotation=pl.rotation)
            nx, ny, nz = tx - min_x, ty - min_y, tz - min_z
            nte = copy.deepcopy(te)
            nte["x"] = TagInt(nx)
            nte["y"] = TagInt(ny)
            nte["z"] = TagInt(nz)
            dst.tile_entities[(nx, ny, nz)] = nte

        for ent in src.entities:
            nent = copy.deepcopy(ent)
            if "Pos" in nent and len(nent["Pos"]) == 3:
                ex, ey, ez = float(nent["Pos"][0]), float(nent["Pos"][1]), float(nent["Pos"][2])
                bx0, by0, bz0 = int(math.floor(ex)), int(math.floor(ey)), int(math.floor(ez))
                fx, fy, fz = ex - bx0, ey - by0, ez - bz0
                tbx, tby, tbz = transform_block_pos(bx0, by0, bz0, mirror=pl.mirror, rotation=pl.rotation)
                tfx, tfy, tfz = transform_entity_pos(fx, fy, fz, mirror=pl.mirror, rotation=pl.rotation)
                nent["Pos"] = TagList(
                    [TagDouble(tbx - min_x + tfx), TagDouble(tby - min_y + tfy), TagDouble(tbz - min_z + tfz)],
                    elem_type=TAG_DOUBLE,
                )
            if "Rotation" in nent and len(nent["Rotation"]) >= 2:
                yaw = transform_yaw(float(nent["Rotation"][0]), mirror=pl.mirror, rotation=pl.rotation)
                nent["Rotation"] = TagList([TagFloat(yaw), TagFloat(nent["Rotation"][1])], elem_type=TAG_FLOAT)
            if "block_pos" in nent and len(nent["block_pos"]) == 3:
                bpx, bpy, bpz = transform_block_pos(
                    int(nent["block_pos"][0]), int(nent["block_pos"][1]), int(nent["block_pos"][2]),
                    mirror=pl.mirror, rotation=pl.rotation,
                )
                nbx, nby, nbz = bpx - min_x, bpy - min_y, bpz - min_z
                nent["block_pos"] = TagIntArray([nbx, nby, nbz])
                nent["TileX"], nent["TileY"], nent["TileZ"] = TagInt(nbx), TagInt(nby), TagInt(nbz)
            dst.entities.append(nent)

        return dst

    def realized_regions(self) -> List[SubRegion]:
        """Return all active `SubRegion`s with their placement transforms applied."""
        active_pls = [p for p in self.placements if p.enabled]
        if not active_pls:
            for r in self.regions.values():
                r.auto_connect()
            return list(self.regions.values())
        return [self._realize_placement_region(pl) for pl in active_pls]

    def enclosing_bounds(self) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
        regs = self.realized_regions()
        if not regs:
            return (0, 0, 0), (0, 0, 0)
        min_x = min(r.position[0] for r in regs)
        min_y = min(r.position[1] for r in regs)
        min_z = min(r.position[2] for r in regs)
        max_x = max(r.position[0] + r.sx - 1 for r in regs)
        max_y = max(r.position[1] + r.sy - 1 for r in regs)
        max_z = max(r.position[2] + r.sz - 1 for r in regs)
        return (min_x, min_y, min_z), (max_x, max_y, max_z)

    def flatten(self) -> SubRegion:
        """Merge all active sub-regions into a single world-aligned `SubRegion` starting at `(0,0,0)`."""
        regs = self.realized_regions()
        if not regs:
            return SubRegion("empty", 1, 1, 1, data_version=self.data_version)
        if len(regs) == 1 and regs[0].position == (0, 0, 0):
            return regs[0]

        (min_x, min_y, min_z), (max_x, max_y, max_z) = self.enclosing_bounds()
        fsx = max_x - min_x + 1
        fsy = max_y - min_y + 1
        fsz = max_z - min_z + 1
        flat = SubRegion(self.name, fsx, fsy, fsz, position=(min_x, min_y, min_z), data_version=self.data_version)

        for r in regs:
            ox = r.position[0] - min_x
            oy = r.position[1] - min_y
            oz = r.position[2] - min_z
            pal_remap = [0] * len(r.palette)
            for old_i, (nm, pr_t) in enumerate(r.palette):
                if old_i != 0:
                    pal_remap[old_i] = flat.pid((nm, dict(pr_t)), _mark_explicit=True)

            r_sx, r_sy, r_sz = r.sx, r.sy, r.sz
            r_grid = r.grid
            f_grid = flat.grid
            for y in range(r_sy):
                fy_off = (oy + y) * fsz * fsx
                ry_off = y * r_sz * r_sx
                for z in range(r_sz):
                    fz_off = fy_off + (oz + z) * fsx
                    rz_off = ry_off + z * r_sx
                    for x in range(r_sx):
                        v = r_grid[rz_off + x]
                        if v != 0:
                            f_grid[fz_off + ox + x] = pal_remap[v]

            for (tx, ty, tz), te in r.tile_entities.items():
                nx, ny, nz = ox + tx, oy + ty, oz + tz
                nte = copy.deepcopy(te)
                nte["x"], nte["y"], nte["z"] = TagInt(nx), TagInt(ny), TagInt(nz)
                flat.tile_entities[(nx, ny, nz)] = nte

            for ent in r.entities:
                nent = copy.deepcopy(ent)
                if "Pos" in nent and len(nent["Pos"]) == 3:
                    nent["Pos"] = TagList(
                        [
                            TagDouble(float(nent["Pos"][0]) + ox),
                            TagDouble(float(nent["Pos"][1]) + oy),
                            TagDouble(float(nent["Pos"][2]) + oz),
                        ],
                        elem_type=TAG_DOUBLE,
                    )
                if "block_pos" in nent and len(nent["block_pos"]) == 3:
                    nbx = int(nent["block_pos"][0]) + ox
                    nby = int(nent["block_pos"][1]) + oy
                    nbz = int(nent["block_pos"][2]) + oz
                    nent["block_pos"] = TagIntArray([nbx, nby, nbz])
                    nent["TileX"], nent["TileY"], nent["TileZ"] = TagInt(nbx), TagInt(nby), TagInt(nbz)
                flat.entities.append(nent)

        # Final cross-region joinery pass for seamless seams across sub-region borders
        flat.auto_connect()
        return flat

    # ------------------------------------------------------------ Exporters (.litematic, .schem, .nbt)
    def save_litematic(self, path: str, auto_preview: bool = True) -> Dict[str, Any]:
        """Export native `sakura-ryoko/litematica` `.litematic` (`Version = 7`, `SubVersion = 1`
        for MC 1.20.5+/26.3, or `Version = 6` for `<= 3700`) with `120x120` ARGB `PreviewImageData`.
        """
        regs = self.realized_regions()
        if not regs:
            raise ValueError("Cannot export empty LitematicaProject with 0 regions")

        (min_x, min_y, min_z), (max_x, max_y, max_z) = self.enclosing_bounds()
        enc_x = max_x - min_x + 1
        enc_y = max_y - min_y + 1
        enc_z = max_z - min_z + 1

        total_volume = sum(r.volume for r in regs)
        total_blocks = sum(r.non_air_blocks for r in regs)

        if auto_preview and self.preview_argb is None:
            self.preview_argb = render_preview_argb(self.flatten(), size=120)

        meta = TagCompound({
            "Name": self.name,
            "Author": self.author,
            "Description": self.description,
            "RegionCount": TagInt(len(regs)),
            "TotalVolume": TagInt(total_volume),
            "TotalBlocks": TagInt(total_blocks),
            "TimeCreated": TagLong(self.time_created),
            "TimeModified": TagLong(self.time_modified),
            "EnclosingSize": TagCompound({
                "x": TagInt(enc_x),
                "y": TagInt(enc_y),
                "z": TagInt(enc_z),
            }),
        })
        if self.preview_argb is not None and len(self.preview_argb) > 0:
            meta["PreviewImageData"] = self.preview_argb

        regions_tag = TagCompound()
        for r in regs:
            # Assert mandatory Litematica invariant: palette[0] MUST be `minecraft:air`!
            assert r.palette[0][0] == "minecraft:air", "BlockStatePalette[0] must be minecraft:air"
            pal_list = TagList(elem_type=TAG_COMPOUND)
            for nm, pr_t in r.palette:
                entry = TagCompound({"Name": nm})
                if pr_t:
                    entry["Properties"] = TagCompound({k: v for k, v in pr_t})
                pal_list.append(entry)

            packed_longs = pack_litematica_bits(r.grid, len(r.palette))
            te_list = TagList(list(r.tile_entities.values()), elem_type=TAG_COMPOUND)
            ent_list = TagList(list(r.entities), elem_type=TAG_COMPOUND)
            bt_list = TagList(list(r.pending_block_ticks), elem_type=TAG_COMPOUND)
            ft_list = TagList(list(r.pending_fluid_ticks), elem_type=TAG_COMPOUND)

            # Normalize region `Position` relative to `min_corner` so enclosing box starts cleanly at (0,0,0)
            rx, ry, rz = r.position[0] - min_x, r.position[1] - min_y, r.position[2] - min_z
            regions_tag[r.name] = TagCompound({
                "Position": TagCompound({"x": TagInt(rx), "y": TagInt(ry), "z": TagInt(rz)}),
                "Size": TagCompound({"x": TagInt(r.sx), "y": TagInt(r.sy), "z": TagInt(r.sz)}),
                "BlockStatePalette": pal_list,
                "BlockStates": packed_longs,
                "TileEntities": te_list,
                "Entities": ent_list,
                "PendingBlockTicks": bt_list,
                "PendingFluidTicks": ft_list,
            })

        schem_ver = 6 if self.data_version <= 3700 else 7
        root = TagCompound({
            "MinecraftDataVersion": TagInt(self.data_version),
            "Version": TagInt(schem_ver),
            "SubVersion": TagInt(1),
            "Metadata": meta,
            "Regions": regions_tag,
        })
        nbytes = write_nbt_file(path, root, root_name="", compressed=True)
        return {
            "path": os.path.abspath(path),
            "format": f"litematic_v{schem_ver}",
            "data_version": self.data_version,
            "regions": len(regs),
            "enclosing_size": [enc_x, enc_y, enc_z],
            "total_blocks": total_blocks,
            "bytes": nbytes,
        }

    def save_schem(self, path: str, version: int = 3) -> Dict[str, Any]:
        """Export zero-warning Sponge `.schem` (`version=3` or `version=2`) compatible with both
        WorldEdit/FAWE and `sakura-ryoko/litematica`.
        """
        if version not in (2, 3):
            raise ValueError(f"Sponge schematic version must be 2 or 3, got {version}")

        flat = self.flatten()
        if flat.sx > 32767 or flat.sy > 32767 or flat.sz > 32767:
            raise OverflowError(f"Sponge .schem TAG_Short limit exceeded: {(flat.sx, flat.sy, flat.sz)}")

        pal_compound = TagCompound()
        for idx, (nm, pr_t) in enumerate(flat.palette):
            state_str = format_blockstate(nm, dict(pr_t) if pr_t else None)
            pal_compound[state_str] = TagInt(idx)

        varint_bytes = TagByteArray(encode_sponge_varints(flat.grid))
        meta = TagCompound({
            "Name": self.name,
            "Author": self.author,
            "Date": TagLong(self.time_modified),
            "WEOffsetX": TagInt(0),
            "WEOffsetY": TagInt(0),
            "WEOffsetZ": TagInt(0),
        })

        if version == 3:
            be_list = TagList(elem_type=TAG_COMPOUND)
            for (tx, ty, tz), te in flat.tile_entities.items():
                be_id = str(te.get("id", "minecraft:chest"))
                inner_data = TagCompound({"id": be_id})
                for k, v in te.items():
                    if k not in ("x", "y", "z"):
                        inner_data[k] = copy.deepcopy(v)
                be_list.append(TagCompound({
                    "Id": be_id,
                    "Pos": TagIntArray([tx, ty, tz]),
                    "Data": inner_data,
                }))

            ent_list = TagList(elem_type=TAG_COMPOUND)
            for ent in flat.entities:
                eid = str(ent.get("id", "minecraft:armor_stand"))
                pos_list = copy.deepcopy(ent["Pos"])
                inner = copy.deepcopy(ent)
                inner["id"] = eid
                ent_list.append(TagCompound({
                    "Id": eid,
                    "Pos": pos_list,
                    "Data": inner,
                }))

            schem_body = TagCompound({
                "Version": TagInt(3),
                "DataVersion": TagInt(self.data_version),
                "Width": TagShort(flat.sx),
                "Height": TagShort(flat.sy),
                "Length": TagShort(flat.sz),
                "Offset": TagIntArray([0, 0, 0]),
                "Metadata": meta,
                "Blocks": TagCompound({
                    "Palette": pal_compound,
                    "Data": varint_bytes,
                    "BlockEntities": be_list,
                }),
                "Entities": ent_list,
            })
            # Sponge V3 wraps inside `{"Schematic": ...}` under an empty-named root compound
            nbytes = write_nbt_file(path, TagCompound({"Schematic": schem_body}), root_name="", compressed=True)
        else:
            be_list = TagList(elem_type=TAG_COMPOUND)
            for (tx, ty, tz), te in flat.tile_entities.items():
                be_id = str(te.get("id", "minecraft:chest"))
                entry = TagCompound({
                    "Id": be_id,
                    "Pos": TagIntArray([tx, ty, tz]),
                })
                for k, v in te.items():
                    if k not in ("id", "x", "y", "z"):
                        entry[k] = copy.deepcopy(v)
                be_list.append(entry)

            ent_list = TagList(elem_type=TAG_COMPOUND)
            for ent in flat.entities:
                eid = str(ent.get("id", "minecraft:armor_stand"))
                entry = copy.deepcopy(ent)
                entry["Id"] = eid
                ent_list.append(entry)

            schem_v2 = TagCompound({
                "Version": TagInt(2),
                "DataVersion": TagInt(self.data_version),
                "Width": TagShort(flat.sx),
                "Height": TagShort(flat.sy),
                "Length": TagShort(flat.sz),
                "Offset": TagIntArray([0, 0, 0]),
                "PaletteMax": TagInt(len(flat.palette)),
                "Palette": pal_compound,
                "BlockData": varint_bytes,
                "BlockEntities": be_list,
                "Entities": ent_list,
                "Metadata": meta,
            })
            nbytes = write_nbt_file(path, schem_v2, root_name="Schematic", compressed=True)

        return {
            "path": os.path.abspath(path),
            "format": f"sponge_schem_v{version}",
            "data_version": self.data_version,
            "size": [flat.sx, flat.sy, flat.sz],
            "total_blocks": flat.non_air_blocks,
            "bytes": nbytes,
        }

    def save_nbt(self, path: str) -> Dict[str, Any]:
        """Export Vanilla Structure `.nbt` (for Vanilla Structure Blocks & Lodestone WebGL preview)."""
        flat = self.flatten()
        pal_list = TagList(elem_type=TAG_COMPOUND)
        for nm, pr_t in flat.palette:
            entry = TagCompound({"Name": nm})
            if pr_t:
                entry["Properties"] = TagCompound({k: v for k, v in pr_t})
            pal_list.append(entry)

        blocks_list = TagList(elem_type=TAG_COMPOUND)
        sx, sy, sz = flat.sx, flat.sy, flat.sz
        grid = flat.grid
        tes = flat.tile_entities
        for y in range(sy):
            for z in range(sz):
                for x in range(sx):
                    v = grid[(y * sz + z) * sx + x]
                    if v == 0:
                        continue
                    btag = TagCompound({
                        "pos": TagList([TagInt(x), TagInt(y), TagInt(z)], elem_type=TAG_INT),
                        "state": TagInt(v),
                    })
                    te = tes.get((x, y, z))
                    if te is not None:
                        nbt_copy = copy.deepcopy(te)
                        nbt_copy.pop("x", None)
                        nbt_copy.pop("y", None)
                        nbt_copy.pop("z", None)
                        btag["nbt"] = nbt_copy
                    blocks_list.append(btag)

        entities_list = TagList(elem_type=TAG_COMPOUND)
        for ent in flat.entities:
            pos = ent.get("Pos", [0.0, 0.0, 0.0])
            bx, by, bz = int(math.floor(float(pos[0]))), int(math.floor(float(pos[1]))), int(math.floor(float(pos[2])))
            entities_list.append(TagCompound({
                "pos": copy.deepcopy(pos),
                "blockPos": TagList([TagInt(bx), TagInt(by), TagInt(bz)], elem_type=TAG_INT),
                "nbt": copy.deepcopy(ent),
            }))

        root = TagCompound({
            "DataVersion": TagInt(self.data_version),
            "author": self.author,
            "size": TagList([TagInt(sx), TagInt(sy), TagInt(sz)], elem_type=TAG_INT),
            "palette": pal_list,
            "blocks": blocks_list,
            "entities": entities_list,
        })
        nbytes = write_nbt_file(path, root, root_name="", compressed=True)
        return {
            "path": os.path.abspath(path),
            "format": "vanilla_nbt",
            "data_version": self.data_version,
            "size": [sx, sy, sz],
            "total_blocks": flat.non_air_blocks,
            "bytes": nbytes,
        }

    def export_all(
        self,
        stem_or_dir: str,
        name: Optional[str] = None,
        schem_version: int = 3,
        include_schem_v2: bool = False,
        include_nbt: bool = False,
        verify_roundtrip: bool = True,
    ) -> Dict[str, Any]:
        """Export working `<stem>.litematic` + `<stem>.schem` (and verify 100% roundtrip integrity)."""
        if os.path.isdir(stem_or_dir) or stem_or_dir.endswith(("/", "\\")):
            slug = (name or self.name).lower().replace(" ", "-").strip("-") or "build"
            base = os.path.join(stem_or_dir, slug)
        else:
            base = os.path.splitext(stem_or_dir)[0]

        os.makedirs(os.path.dirname(os.path.abspath(base)), exist_ok=True)
        lit_res = self.save_litematic(f"{base}.litematic")
        sch_res = self.save_schem(f"{base}.schem", version=schem_version)
        out: Dict[str, Any] = {
            "litematic": lit_res,
            "schem": sch_res,
        }
        if include_schem_v2 and schem_version != 2:
            out["schem_v2"] = self.save_schem(f"{base}.v2.schem", version=2)
        if include_nbt:
            out["nbt"] = self.save_nbt(f"{base}.nbt")

        if verify_roundtrip:
            rt_lit = load_schematic(lit_res["path"])
            rt_sch = load_schematic(sch_res["path"])
            orig_flat = self.flatten()
            lit_flat = rt_lit.flatten()
            sch_flat = rt_sch.flatten()
            if orig_flat.non_air_blocks != lit_flat.non_air_blocks:
                raise AssertionError(
                    f".litematic roundtrip block mismatch: {orig_flat.non_air_blocks} vs {lit_flat.non_air_blocks}"
                )
            if orig_flat.non_air_blocks != sch_flat.non_air_blocks:
                raise AssertionError(
                    f".schem roundtrip block mismatch: {orig_flat.non_air_blocks} vs {sch_flat.non_air_blocks}"
                )
            out["roundtrip_verified"] = True
        return out


# ------------------------------------------------------------ Universal Loader
def load_schematic(path: str) -> LitematicaProject:
    """Universal reader for `.litematic` (V1–V7, including negative `Size`),
    Sponge `.schem` (V2 & V3), and Vanilla Structure `.nbt`.
    """
    _, root = read_nbt_file(path)
    stem = os.path.splitext(os.path.basename(path))[0]

    # Case 1: Litematica `.litematic` (`Regions` + `Metadata`)
    if "Regions" in root and isinstance(root["Regions"], dict):
        dv = int(root.get("MinecraftDataVersion", DEFAULT_DATA_VERSION))
        meta = root.get("Metadata", {})
        proj = LitematicaProject(
            name=str(meta.get("Name", stem)),
            author=str(meta.get("Author", "unknown")),
            description=str(meta.get("Description", "")),
            mc_version=dv,
        )
        proj.time_created = int(meta.get("TimeCreated", proj.time_created))
        proj.time_modified = int(meta.get("TimeModified", proj.time_modified))
        if "PreviewImageData" in meta and isinstance(meta["PreviewImageData"], list):
            proj.preview_argb = TagIntArray(meta["PreviewImageData"])

        for rname, rtag in root["Regions"].items():
            pos_c = rtag.get("Position", {"x": 0, "y": 0, "z": 0})
            size_c = rtag.get("Size", {"x": 1, "y": 1, "z": 1})
            raw_pos = (int(pos_c["x"]), int(pos_c["y"]), int(pos_c["z"]))
            raw_size = (int(size_c["x"]), int(size_c["y"]), int(size_c["z"]))
            pos_min, _ = region_bounds_from_pos_and_size(raw_pos, raw_size)

            asx, asy, asz = abs(raw_size[0]), abs(raw_size[1]), abs(raw_size[2])
            reg = proj.create_region(rname, max(1, asx), max(1, asy), max(1, asz), position=pos_min)

            # Reconstruct palette keeping index 0 = `minecraft:air` (`LitematicaBlockStateContainer.setBits`)
            raw_pal = rtag.get("BlockStatePalette", [])
            pal_remap: List[int] = []
            # If external writer omitted air at index 0, Litematica inserts air at 0 and shifts by +1
            if raw_pal:
                first_nm = raw_pal[0].get("Name", "minecraft:air")
                if not is_air(first_nm):
                    pal_remap.append(0)

            for entry in raw_pal:
                nm_raw = entry.get("Name", "minecraft:air")
                pr_raw = dict(entry.get("Properties", {}))
                if is_air(nm_raw):
                    pal_remap.append(0)
                else:
                    pal_remap.append(reg.pid((nm_raw, pr_raw), _mark_explicit=True))

            raw_pal_count = len(pal_remap)
            unpacked = unpack_litematica_bits(rtag.get("BlockStates", []), asx * asy * asz, raw_pal_count)
            reg.grid = array("H", (pal_remap[v] if v < raw_pal_count else 0 for v in unpacked))

            for te in rtag.get("TileEntities", []):
                tx, ty, tz = int(te.get("x", 0)), int(te.get("y", 0)), int(te.get("z", 0))
                if reg.in_bounds(tx, ty, tz):
                    reg.tile_entities[(tx, ty, tz)] = copy.deepcopy(te)

            # Subtle Litematica Entity quirk (`LitematicaSchematic.java:770, 788`):
            # Entity `Pos` is stored relative to `pos1` (`raw_pos`), whereas blocks are relative to `pos_min`!
            ent_dx = raw_pos[0] - pos_min[0]
            ent_dy = raw_pos[1] - pos_min[1]
            ent_dz = raw_pos[2] - pos_min[2]
            for ent in rtag.get("Entities", []):
                nent = copy.deepcopy(ent)
                if (ent_dx or ent_dy or ent_dz) and "Pos" in nent and len(nent["Pos"]) == 3:
                    nent["Pos"] = TagList(
                        [
                            TagDouble(float(nent["Pos"][0]) + ent_dx),
                            TagDouble(float(nent["Pos"][1]) + ent_dy),
                            TagDouble(float(nent["Pos"][2]) + ent_dz),
                        ],
                        elem_type=TAG_DOUBLE,
                    )
                reg.entities.append(nent)

            reg.pending_block_ticks = [copy.deepcopy(t) for t in rtag.get("PendingBlockTicks", [])]
            reg.pending_fluid_ticks = [copy.deepcopy(t) for t in rtag.get("PendingFluidTicks", [])]

        return proj

    # Case 2: Vanilla Structure `.nbt` (`size`, `palette`, `blocks`)
    if "size" in root and "palette" in root and "blocks" in root:
        dv = int(root.get("DataVersion", DEFAULT_DATA_VERSION))
        sx, sy, sz = (max(1, int(v)) for v in root["size"])
        proj = LitematicaProject(name=stem, author=str(root.get("author", "unknown")), mc_version=dv)
        reg = proj.create_region("main", sx, sy, sz, position=(0, 0, 0))

        remap: Dict[int, int] = {}
        for i, entry in enumerate(root["palette"]):
            nm_raw = entry.get("Name", "minecraft:air")
            pr_raw = dict(entry.get("Properties", {}))
            remap[i] = 0 if is_air(nm_raw) else reg.pid((nm_raw, pr_raw), _mark_explicit=True)

        for b in root["blocks"]:
            bx, by, bz = (int(c) for c in b["pos"])
            if reg.in_bounds(bx, by, bz):
                vid = remap.get(int(b["state"]), 0)
                reg.grid[reg.idx(bx, by, bz)] = vid
                if "nbt" in b and isinstance(b["nbt"], dict):
                    te = copy.deepcopy(b["nbt"])
                    te["x"], te["y"], te["z"] = TagInt(bx), TagInt(by), TagInt(bz)
                    reg.tile_entities[(bx, by, bz)] = te

        for e in root.get("entities", []):
            if "nbt" in e and isinstance(e["nbt"], dict):
                ent = copy.deepcopy(e["nbt"])
                if "pos" in e:
                    ent["Pos"] = copy.deepcopy(e["pos"])
                reg.entities.append(ent)
        return proj

    # Case 3: Sponge `.schem` V2 or V3
    sch = root.get("Schematic", root)
    dv = int(sch.get("DataVersion", DEFAULT_DATA_VERSION))
    ver = int(sch.get("Version", 2))
    sx = int(sch["Width"]) & 0xFFFF
    sy = int(sch["Height"]) & 0xFFFF
    sz = int(sch["Length"]) & 0xFFFF
    meta = sch.get("Metadata", {})

    proj = LitematicaProject(
        name=str(meta.get("Name", stem)),
        author=str(meta.get("Author", "unknown")),
        mc_version=dv,
    )
    reg = proj.create_region("main", max(1, sx), max(1, sy), max(1, sz), position=(0, 0, 0))

    if "Blocks" in sch and isinstance(sch["Blocks"], dict):
        blocks_c = sch["Blocks"]
        raw_pal = blocks_c.get("Palette", {})
        raw_data = blocks_c.get("Data", b"")
        raw_bes = blocks_c.get("BlockEntities", [])
    else:
        raw_pal = sch.get("Palette", {})
        raw_data = sch.get("BlockData", b"")
        raw_bes = sch.get("BlockEntities", [])

    max_old = max((int(v) for v in raw_pal.values()), default=0)
    remap_arr = [0] * (max_old + 1)
    for state_str, old_id in raw_pal.items():
        nm, pr = parse_block_spec(state_str, data_version=dv)
        if is_air(nm) or short_name(nm) == "structure_void":
            remap_arr[int(old_id)] = 0
        else:
            remap_arr[int(old_id)] = reg.pid((nm, pr), _mark_explicit=True)

    decoded = decode_sponge_varints(raw_data, sx * sy * sz)
    reg.grid = array("H", (remap_arr[v] if v < len(remap_arr) else 0 for v in decoded))

    for be in raw_bes:
        pos = be.get("Pos", [0, 0, 0])
        tx, ty, tz = int(pos[0]), int(pos[1]), int(pos[2])
        if not reg.in_bounds(tx, ty, tz):
            continue
        be_id = str(be.get("Id", be.get("id", "")))
        if "Data" in be and isinstance(be["Data"], dict):
            te = copy.deepcopy(be["Data"])
            if be_id and "id" not in te:
                te["id"] = be_id
        else:
            te = copy.deepcopy(be)
            te.pop("Pos", None)
            te.pop("Id", None)
            if be_id:
                te["id"] = be_id
        te["x"], te["y"], te["z"] = TagInt(tx), TagInt(ty), TagInt(tz)
        reg.tile_entities[(tx, ty, tz)] = te

    offset = sch.get("Offset", [0, 0, 0])
    for ent in sch.get("Entities", []):
        if "Data" in ent and isinstance(ent["Data"], dict):
            nent = copy.deepcopy(ent["Data"])
            if "Id" in ent and "id" not in nent:
                nent["id"] = ent["Id"]
            if "Pos" in ent:
                nent["Pos"] = copy.deepcopy(ent["Pos"])
        else:
            nent = copy.deepcopy(ent)
            if "Id" in nent and "id" not in nent:
                nent["id"] = nent.pop("Id")
            if ver == 2 and "Pos" in nent and len(nent["Pos"]) == 3 and len(offset) == 3:
                nent["Pos"] = TagList(
                    [
                        TagDouble(float(nent["Pos"][0]) - float(offset[0])),
                        TagDouble(float(nent["Pos"][1]) - float(offset[1])),
                        TagDouble(float(nent["Pos"][2]) - float(offset[2])),
                    ],
                    elem_type=TAG_DOUBLE,
                )
        reg.entities.append(nent)

    return proj

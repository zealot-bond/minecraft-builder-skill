"""Typed Binary NBT Reader & Writer for Litematica (.litematic), Sponge (.schem), and Vanilla (.nbt).

Preserves exact NBT tag types (`TAG_Byte`, `TAG_Short`, `TAG_Int`, `TAG_Long`,
`TAG_Float`, `TAG_Double`, `TAG_Byte_Array`, `TAG_String`, `TAG_List`,
`TAG_Compound`, `TAG_Int_Array`, `TAG_Long_Array`) while behaving like native
Python `int`, `float`, `bytes`, `list`, and `dict` objects in user code.
"""

from __future__ import annotations

import gzip
import os
import struct
import zlib
from typing import Any, Tuple

TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11
TAG_LONG_ARRAY = 12


class TagByte(int):
    tag_type = TAG_BYTE


class TagShort(int):
    tag_type = TAG_SHORT


class TagInt(int):
    tag_type = TAG_INT


class TagLong(int):
    tag_type = TAG_LONG


class TagFloat(float):
    tag_type = TAG_FLOAT


class TagDouble(float):
    tag_type = TAG_DOUBLE


class TagByteArray(bytes):
    tag_type = TAG_BYTE_ARRAY


class TagIntArray(list):
    tag_type = TAG_INT_ARRAY

    def __init__(self, iterable=()):
        super().__init__(int(v) for v in iterable)


class TagLongArray(list):
    tag_type = TAG_LONG_ARRAY

    def __init__(self, iterable=()):
        super().__init__(int(v) for v in iterable)


class TagList(list):
    tag_type = TAG_LIST

    def __init__(self, iterable=(), elem_type: int | None = None):
        super().__init__(iterable)
        self.elem_type = elem_type


class TagCompound(dict):
    tag_type = TAG_COMPOUND


def _infer_tag_type(val: Any) -> int:
    t = getattr(val, "tag_type", None)
    if t is not None:
        return t
    if isinstance(val, bool):
        return TAG_BYTE
    if isinstance(val, int):
        if -2147483648 <= val <= 2147483647:
            return TAG_INT
        return TAG_LONG
    if isinstance(val, float):
        return TAG_DOUBLE
    if isinstance(val, (bytes, bytearray)):
        return TAG_BYTE_ARRAY
    if isinstance(val, str):
        return TAG_STRING
    if isinstance(val, list):
        return TAG_LIST
    if isinstance(val, dict):
        return TAG_COMPOUND
    raise TypeError(f"Unsupported NBT value type: {type(val)!r}")


def _write_string(buf: bytearray, s: str) -> None:
    raw = s.encode("utf-8")
    buf.extend(struct.pack(">H", len(raw)))
    buf.extend(raw)


def _to_signed(val: int, bits: int) -> int:
    mod = 1 << bits
    val &= mod - 1
    if val >= (1 << (bits - 1)):
        val -= mod
    return val


def _write_payload(buf: bytearray, tag_type: int, val: Any) -> None:
    if tag_type == TAG_BYTE:
        buf.extend(struct.pack(">b", _to_signed(int(val), 8)))
    elif tag_type == TAG_SHORT:
        buf.extend(struct.pack(">h", _to_signed(int(val), 16)))
    elif tag_type == TAG_INT:
        buf.extend(struct.pack(">i", _to_signed(int(val), 32)))
    elif tag_type == TAG_LONG:
        buf.extend(struct.pack(">q", _to_signed(int(val), 64)))
    elif tag_type == TAG_FLOAT:
        buf.extend(struct.pack(">f", float(val)))
    elif tag_type == TAG_DOUBLE:
        buf.extend(struct.pack(">d", float(val)))
    elif tag_type == TAG_BYTE_ARRAY:
        b = bytes(val)
        buf.extend(struct.pack(">i", len(b)))
        buf.extend(b)
    elif tag_type == TAG_STRING:
        _write_string(buf, str(val))
    elif tag_type == TAG_LIST:
        items = list(val)
        elem_t = getattr(val, "elem_type", None)
        if items:
            if elem_t is None:
                elem_t = _infer_tag_type(items[0])
        else:
            if elem_t is None:
                elem_t = TAG_END
        buf.append(elem_t)
        buf.extend(struct.pack(">i", len(items)))
        for item in items:
            _write_payload(buf, elem_t, item)
    elif tag_type == TAG_COMPOUND:
        for k, v in val.items():
            if v is None:
                continue
            vt = _infer_tag_type(v)
            buf.append(vt)
            _write_string(buf, str(k))
            _write_payload(buf, vt, v)
        buf.append(TAG_END)
    elif tag_type == TAG_INT_ARRAY:
        n = len(val)
        buf.extend(struct.pack(">i", n))
        if n:
            buf.extend(struct.pack(f">{n}i", *(_to_signed(int(x), 32) for x in val)))
    elif tag_type == TAG_LONG_ARRAY:
        n = len(val)
        buf.extend(struct.pack(">i", n))
        if n:
            buf.extend(struct.pack(f">{n}q", *(_to_signed(int(x), 64) for x in val)))
    else:
        raise ValueError(f"Unknown NBT tag type: {tag_type}")


def dumps_nbt(root: dict, root_name: str = "", compressed: bool = True, compresslevel: int = 6) -> bytes:
    """Serialize a root `TAG_Compound` to raw or GZip-compressed NBT bytes."""
    buf = bytearray()
    buf.append(TAG_COMPOUND)
    _write_string(buf, root_name)
    _write_payload(buf, TAG_COMPOUND, root)
    raw = bytes(buf)
    if not compressed:
        return raw
    return gzip.compress(raw, compresslevel=compresslevel)


def write_nbt_file(path: str, root: dict, root_name: str = "", compressed: bool = True) -> int:
    """Write a root `TAG_Compound` to disk and return byte count written."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    data = dumps_nbt(root, root_name=root_name, compressed=compressed)
    with open(path, "wb") as f:
        f.write(data)
    return len(data)


def _read_payload(raw: memoryview | bytes, i: int, tag_type: int) -> Tuple[Any, int]:
    if tag_type == TAG_BYTE:
        return TagByte(struct.unpack_from(">b", raw, i)[0]), i + 1
    if tag_type == TAG_SHORT:
        return TagShort(struct.unpack_from(">h", raw, i)[0]), i + 2
    if tag_type == TAG_INT:
        return TagInt(struct.unpack_from(">i", raw, i)[0]), i + 4
    if tag_type == TAG_LONG:
        return TagLong(struct.unpack_from(">q", raw, i)[0]), i + 8
    if tag_type == TAG_FLOAT:
        return TagFloat(struct.unpack_from(">f", raw, i)[0]), i + 4
    if tag_type == TAG_DOUBLE:
        return TagDouble(struct.unpack_from(">d", raw, i)[0]), i + 8
    if tag_type == TAG_BYTE_ARRAY:
        n = struct.unpack_from(">i", raw, i)[0]
        i += 4
        return TagByteArray(bytes(raw[i : i + n])), i + n
    if tag_type == TAG_STRING:
        n = struct.unpack_from(">H", raw, i)[0]
        i += 2
        return bytes(raw[i : i + n]).decode("utf-8", "replace"), i + n
    if tag_type == TAG_LIST:
        elem_t = raw[i]
        n = struct.unpack_from(">i", raw, i + 1)[0]
        i += 5
        out = TagList(elem_type=elem_t)
        append = out.append
        for _ in range(n):
            v, i = _read_payload(raw, i, elem_t)
            append(v)
        return out, i
    if tag_type == TAG_COMPOUND:
        out = TagCompound()
        while True:
            tt = raw[i]
            i += 1
            if tt == TAG_END:
                break
            nl = struct.unpack_from(">H", raw, i)[0]
            i += 2
            nm = bytes(raw[i : i + nl]).decode("utf-8", "replace")
            i += nl
            v, i = _read_payload(raw, i, tt)
            out[nm] = v
        return out, i
    if tag_type == TAG_INT_ARRAY:
        n = struct.unpack_from(">i", raw, i)[0]
        i += 4
        vals = struct.unpack_from(f">{n}i", raw, i) if n else ()
        return TagIntArray(vals), i + 4 * n
    if tag_type == TAG_LONG_ARRAY:
        n = struct.unpack_from(">i", raw, i)[0]
        i += 4
        vals = struct.unpack_from(f">{n}q", raw, i) if n else ()
        return TagLongArray(vals), i + 8 * n
    raise ValueError(f"Unsupported NBT tag id {tag_type} at byte offset {i}")


def loads_nbt(data: bytes) -> Tuple[str, TagCompound]:
    """Parse raw, GZip, or zlib-compressed NBT bytes -> `(root_name, root_compound)`."""
    if len(data) >= 2 and data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    elif len(data) >= 2 and data[0] == 0x78 and data[1] in (0x01, 0x5E, 0x9C, 0xDA):
        data = zlib.decompress(data)

    mv = memoryview(data)
    t = mv[0]
    if t != TAG_COMPOUND:
        raise ValueError(f"Expected root TAG_Compound (10), got tag {t}")
    nl = struct.unpack_from(">H", mv, 1)[0]
    root_name = bytes(mv[3 : 3 + nl]).decode("utf-8", "replace")
    root, end_idx = _read_payload(mv, 3 + nl, TAG_COMPOUND)
    if end_idx != len(mv):
        # Expose trailing byte count only if non-zero (caught by strict validator)
        root["__trailing_bytes__"] = len(mv) - end_idx
    return root_name, root


def read_nbt_file(path: str) -> Tuple[str, TagCompound]:
    """Read an NBT file (`.litematic`, `.schem`, `.nbt`, `.dat`) from disk."""
    with open(path, "rb") as f:
        return loads_nbt(f.read())

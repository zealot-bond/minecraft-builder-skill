"""Exact port of `sakura-ryoko/litematica` `LitematicaBitArray` & Sponge VarInt codecs.

CRITICAL DIFFERENCE FROM VANILLA CHUNK BIT-PACKING:
In `LitematicaBitArray.java` (lines 76–120), entries are packed tightly with
ZERO padding at 64-bit `long` boundaries — an entry whose bit span crosses bit
63 spills its upper bits into `longArray[startArrIndex + 1]`. Minimum bit width
is ALWAYS `2` (`LitematicaBlockStateContainer.java:264`).
"""

from __future__ import annotations

from array import array
from typing import Iterable, List, Sequence

from .nbt_io import TagLongArray

MASK_64 = (1 << 64) - 1
SIGN_64 = 1 << 63


def litematica_bits_for_palette(palette_size: int) -> int:
    """Exact bit width used by `LitematicaBlockStateContainer.setBits` (`min = 2`)."""
    if palette_size <= 2:
        return 2
    return max(2, (palette_size - 1).bit_length())


def pack_litematica_bits(indices: Sequence[int], palette_size: int) -> TagLongArray:
    """Pack a sequence of `0..palette_size-1` voxel indices into a `TagLongArray`
    matching `LitematicaBitArray.setAt` bit-for-bit.
    """
    bits = litematica_bits_for_palette(palette_size)
    volume = len(indices)
    total_bits = volume * bits
    num_longs = max(1, (total_bits + 63) // 64) if volume > 0 else 0
    if num_longs == 0:
        return TagLongArray()

    ulong = [0] * num_longs
    max_val = (1 << bits) - 1

    bit_pos = 0
    for raw_v in indices:
        v = raw_v & max_val
        if v:
            arr_idx = bit_pos >> 6
            bit_off = bit_pos & 63
            ulong[arr_idx] |= (v << bit_off) & MASK_64
            end_bits = bit_off + bits
            if end_bits > 64:
                ulong[arr_idx + 1] |= v >> (64 - bit_off)
        bit_pos += bits

    # Convert unsigned 64-bit integers to signed two's-complement longs
    return TagLongArray((u - (1 << 64) if u >= SIGN_64 else u) for u in ulong)


def unpack_litematica_bits(longs: Sequence[int], volume: int, palette_size: int) -> array:
    """Unpack `BlockStates` `long[]` into an `array('H')` of length `volume`
    matching `LitematicaBitArray.getAt` bit-for-bit.
    """
    out = array("H", [0]) * volume
    if volume <= 0 or not longs:
        return out

    bits = litematica_bits_for_palette(palette_size)
    max_val = (1 << bits) - 1
    ulong = [u & MASK_64 for u in longs]
    n_longs = len(ulong)

    bit_pos = 0
    for idx in range(volume):
        arr_idx = bit_pos >> 6
        bit_off = bit_pos & 63
        if arr_idx < n_longs:
            if bit_off + bits <= 64:
                val = (ulong[arr_idx] >> bit_off) & max_val
            else:
                low = ulong[arr_idx] >> bit_off
                high = ulong[arr_idx + 1] << (64 - bit_off) if (arr_idx + 1) < n_longs else 0
                val = (low | high) & max_val
            out[idx] = val
        bit_pos += bits

    return out


def encode_sponge_varints(indices: Iterable[int]) -> bytes:
    """Encode palette indices as unsigned 7-bit LEB128 VarInts for Sponge `.schem`."""
    buf = bytearray()
    append = buf.append
    for v in indices:
        if v < 0x80:
            append(v)
        else:
            while v >= 0x80:
                append((v & 0x7F) | 0x80)
                v >>= 7
            append(v & 0x7F)
    return bytes(buf)


def decode_sponge_varints(data: bytes | Sequence[int], expected_count: int) -> array:
    """Decode unsigned LEB128 VarInts from Sponge `.schem` `BlockData` / `Blocks.Data`."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        data = bytes(b & 0xFF for b in data)
    out = array("H")
    append = out.append
    i = 0
    n = len(data)
    while i < n and len(out) < expected_count:
        b = data[i]
        i += 1
        if b < 0x80:
            append(b)
        else:
            val = b & 0x7F
            shift = 7
            while i < n:
                b = data[i]
                i += 1
                val |= (b & 0x7F) << shift
                if b < 0x80:
                    break
                shift += 7
            append(val)
    if len(out) < expected_count:
        out.extend([0] * (expected_count - len(out)))
    return out

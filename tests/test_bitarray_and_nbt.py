import os
import sys
import unittest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts"))
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from litkit.bitarray import (  # noqa: E402
    decode_sponge_varints,
    encode_sponge_varints,
    litematica_bits_for_palette,
    pack_litematica_bits,
    unpack_litematica_bits,
)
from litkit.nbt_io import (  # noqa: E402
    TAG_COMPOUND,
    TagByte,
    TagByteArray,
    TagCompound,
    TagDouble,
    TagFloat,
    TagInt,
    TagIntArray,
    TagList,
    TagLong,
    TagLongArray,
    TagShort,
    dumps_nbt,
    loads_nbt,
)


class TestBitArrayAndNbt(unittest.TestCase):
    def test_litematica_bit_widths_and_64bit_spanning(self):
        self.assertEqual(litematica_bits_for_palette(1), 2)
        self.assertEqual(litematica_bits_for_palette(2), 2)
        self.assertEqual(litematica_bits_for_palette(4), 2)
        self.assertEqual(litematica_bits_for_palette(5), 3)
        self.assertEqual(litematica_bits_for_palette(17), 5)

        # Odd bit widths (3, 5, 7, 9, 11) MUST cross 64-bit long boundaries cleanly!
        for pal_size in (2, 5, 19, 70, 300, 1200):
            vol = 317
            seq = [(i * 37 + 13) % pal_size for i in range(vol)]
            packed = pack_litematica_bits(seq, pal_size)
            bits = litematica_bits_for_palette(pal_size)
            expected_longs = (vol * bits + 63) // 64
            self.assertEqual(len(packed), expected_longs)
            unpacked = list(unpack_litematica_bits(packed, vol, pal_size))
            self.assertEqual(unpacked, seq)

    def test_sponge_varints_roundtrip(self):
        seq = [0, 1, 127, 128, 255, 256, 16383, 16384, 42]
        raw = encode_sponge_varints(seq)
        dec = list(decode_sponge_varints(raw, len(seq)))
        self.assertEqual(dec, seq)

    def test_typed_nbt_roundtrip(self):
        root = TagCompound({
            "b": TagByte(-5),
            "s": TagShort(32000),
            "i": TagInt(5023),
            "l": TagLong(1735689600000),
            "f": TagFloat(1.5),
            "d": TagDouble(3.1415926535),
            "ba": TagByteArray(b"\x00\x7f\x80\xff"),
            "ia": TagIntArray([-1, 0, 42]),
            "la": TagLongArray([-9000000000000000000, 1234567890123456789]),
            "empty_compounds": TagList([], elem_type=TAG_COMPOUND),
            "str": "minecraft:pale_oak_stairs",
        })
        blob = dumps_nbt(root, root_name="TestRoot", compressed=True)
        rname, parsed = loads_nbt(blob)
        self.assertEqual(rname, "TestRoot")
        self.assertIsInstance(parsed["s"], TagShort)
        self.assertEqual(int(parsed["s"]), 32000)
        self.assertIsInstance(parsed["l"], TagLong)
        self.assertEqual(list(parsed["la"]), [-9000000000000000000, 1234567890123456789])
        self.assertEqual(parsed["empty_compounds"].elem_type, TAG_COMPOUND)


if __name__ == "__main__":
    unittest.main()

"""`litkit` v3.2: Headless `sakura-ryoko/litematica` 26.3 Engine, Curated Studio Asset Library
& Customizer, Constructive Architecture, Landscaping & Organic Swing Trees, Furnished Interiors,
Skycraft, Cross-Section Slicer, Anti-Slop Verifier, Surgical Editor & CCVaults Integration.
"""

from . import (
    arch,
    assets,
    ccvaults,
    editor,
    interiors,
    landscaping,
    materials,
    nbt_io,
    organics,
    registry,
    skycraft,
    slicer,
    transforms,
    verifier,
)
from .arch import gradient, hash01, mix
from .materials import compute_material_list
from .registry import DEFAULT_DATA_VERSION, DEFAULT_MC_VERSION, MC_VERSIONS, resolve_data_version
from .schematic import LitematicaProject, SubRegion, SubRegionPlacement, load_schematic, render_preview_argb
from .slicer import LayerRange, slice_ascii, slice_blueprint_png, spatial_map
from .verifier import diff_schematics, verify_schematic

__all__ = [
    "LitematicaProject",
    "SubRegion",
    "SubRegionPlacement",
    "LayerRange",
    "load_schematic",
    "render_preview_argb",
    "compute_material_list",
    "verify_schematic",
    "diff_schematics",
    "spatial_map",
    "slice_ascii",
    "slice_blueprint_png",
    "mix",
    "gradient",
    "hash01",
    "DEFAULT_MC_VERSION",
    "DEFAULT_DATA_VERSION",
    "MC_VERSIONS",
    "resolve_data_version",
    "arch",
    "assets",
    "landscaping",
    "interiors",
    "skycraft",
    "organics",
    "editor",
    "materials",
    "slicer",
    "verifier",
    "ccvaults",
    "registry",
    "transforms",
    "nbt_io",
]

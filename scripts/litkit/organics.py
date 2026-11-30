"""General 3D Parametric Curves, Revolve/Lathe Surfaces, Lofting & Optional Terrain Primitives (`litkit.organics`).

Zero canned ponds, swings, or prefab stamps — only pure mathematical 3D geometry helpers
so the AI can sculpt custom domes, telescopes, bells, dragon ribs, arches, gears, cables,
crystal spires, or cliff strata tailored strictly to the user's request.
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence, Tuple, Union

from .arch import BlockSelector, _eval_block, hash01
from .schematic import SubRegion

Vec3 = Tuple[float, float, float]


def bezier_point(pts: Sequence[Vec3], t: float) -> Vec3:
    """Evaluate an N-control-point 3D Bézier curve at `t in [0.0, 1.0]`."""
    work = [(float(p[0]), float(p[1]), float(p[2])) for p in pts]
    while len(work) > 1:
        work = [
            (
                work[i][0] + (work[i + 1][0] - work[i][0]) * t,
                work[i][1] + (work[i + 1][1] - work[i][1]) * t,
                work[i][2] + (work[i + 1][2] - work[i][2]) * t,
            )
            for i in range(len(work) - 1)
        ]
    return work[0]


def spline_tube(
    reg: SubRegion,
    control_pts: Sequence[Vec3],
    r_start: float,
    r_end: float,
    block: BlockSelector,
    samples: Optional[int] = None,
) -> List[Tuple[int, int, int]]:
    """Sweep a tapered 3D tube along `control_pts` (for limbs, pipes, horns, arches, chains, roots).
    Guarantees 6-connected voxel continuity when `r >= 0.45`.
    """
    if len(control_pts) < 2:
        return []
    approx_len = sum(
        math.dist(control_pts[i], control_pts[i + 1]) for i in range(len(control_pts) - 1)
    )
    n_steps = samples or max(12, int(math.ceil(approx_len * 3.0)))
    placed: set[Tuple[int, int, int]] = set()
    prev_xyz: Tuple[int, int, int] | None = None

    for s in range(n_steps + 1):
        t = s / float(n_steps)
        px, py, pz = bezier_point(control_pts, t)
        rad = r_start + (r_end - r_start) * t
        ix, iy, iz = int(round(px)), int(round(py)), int(round(pz))

        # Bridge any diagonal step between consecutive centerline voxels for strict 6-connectivity
        if prev_xyz is not None and prev_xyz != (ix, iy, iz):
            gx, gy, gz = prev_xyz
            while (gx, gy, gz) != (ix, iy, iz):
                if gx != ix:
                    gx += 1 if ix > gx else -1
                elif gy != iy:
                    gy += 1 if iy > gy else -1
                elif gz != iz:
                    gz += 1 if iz > gz else -1
                if reg.set(gx, gy, gz, _eval_block(block, gx, gy, gz)):
                    placed.add((gx, gy, gz))
        prev_xyz = (ix, iy, iz)

        ir = int(math.ceil(rad))
        if ir <= 0:
            if reg.set(ix, iy, iz, _eval_block(block, ix, iy, iz)):
                placed.add((ix, iy, iz))
        else:
            r_sq = rad * rad
            for dy in range(-ir, ir + 1):
                for dz in range(-ir, ir + 1):
                    for dx in range(-ir, ir + 1):
                        if dx * dx + dy * dy + dz * dz <= r_sq:
                            vx, vy, vz = ix + dx, iy + dy, iz + dz
                            if reg.set(vx, vy, vz, _eval_block(block, vx, vy, vz)):
                                placed.add((vx, vy, vz))

    return list(placed)


def revolve_profile(
    reg: SubRegion,
    cx: float, y_base: int, cz: float,
    profile_yr: Sequence[Tuple[float, float]],
    block: BlockSelector,
    hollow: bool = True,
    wall_thickness: float = 1.35,
) -> None:
    """Lathe a 2D `(dy, radius)` profile around the vertical Y axis at `(cx, cz)`.
    Ideal for observatory domes, bells, goblets, towers, blast furnaces, chandeliers, and urns.
    """
    if len(profile_yr) < 2:
        return
    pts = sorted([(float(dy), float(r)) for dy, r in profile_yr], key=lambda t: t[0])
    min_dy = int(math.floor(pts[0][0]))
    max_dy = int(math.ceil(pts[-1][0]))
    max_r = int(math.ceil(max(r for _, r in pts))) + 1
    ix0, iz0 = int(round(cx)), int(round(cz))

    def interp_r(y_val: float) -> float:
        if y_val <= pts[0][0]:
            return pts[0][1]
        if y_val >= pts[-1][0]:
            return pts[-1][1]
        for i in range(len(pts) - 1):
            y0, r0 = pts[i]
            y1, r1 = pts[i + 1]
            if y0 <= y_val <= y1:
                span = max(1e-6, y1 - y0)
                return r0 + (r1 - r0) * ((y_val - y0) / span)
        return pts[-1][1]

    for dy in range(min_dy, max_dy + 1):
        r_out = interp_r(float(dy))
        # Account for steep slope so horizontal rings never separate vertically
        r_prev = interp_r(float(dy - 1))
        r_next = interp_r(float(dy + 1))
        slope_pad = max(abs(r_out - r_prev), abs(r_out - r_next)) * 0.55
        r_in = max(0.0, r_out - wall_thickness - slope_pad) if hollow else 0.0

        for dz in range(-max_r, max_r + 1):
            for dx in range(-max_r, max_r + 1):
                d = math.hypot(dx, dz)
                if (not hollow and d <= r_out) or (hollow and r_in <= d <= max(0.55, r_out)):
                    vx, vy, vz = ix0 + dx, y_base + dy, iz0 + dz
                    reg.set(vx, vy, vz, _eval_block(block, vx, vy, vz))


def gear_wheel(
    reg: SubRegion,
    cx: int, cy: int, cz: int,
    plane: str,
    radius: int,
    rim_block: str = "waxed_copper_block",
    spoke_block: str = "stripped_spruce_log",
    hub_block: str = "polished_deepslate",
    tooth_block: str = "waxed_exposed_cut_copper_slab",
    teeth: int = 8,
) -> None:
    """Construct a vertical (`plane='xy' | 'zy'`) or horizontal (`plane='xz'`) mechanical gear wheel."""
    ir = radius + 2
    for b in range(-ir, ir + 1):
        for a in range(-ir, ir + 1):
            d = math.hypot(a, b)
            ang = math.atan2(b, a)
            px = cx + (a if plane in ("xy", "xz") else 0)
            py = cy + (b if plane == "xy" else (a if plane == "zy" else 0))
            pz = cz + (b if plane in ("xz", "zy") else 0)

            if d <= 1.2:
                reg.set(px, py, pz, hub_block)
            elif radius - 1.1 <= d <= radius + 0.35:
                reg.set(px, py, pz, rim_block)
            elif radius + 0.35 < d <= radius + 1.45:
                # Angular gear teeth
                sector = ((ang + math.pi) / (2.0 * math.pi)) * teeth
                if abs(sector - round(sector)) < 0.22:
                    if tooth_block.endswith("_slab"):
                        reg.set(px, py, pz, tooth_block, type="bottom")
                    else:
                        reg.set(px, py, pz, tooth_block)
            elif d < radius - 1.1 and (abs(a) == 0 or abs(b) == 0):
                reg.set(px, py, pz, spoke_block)


def fbm2d(x: float, z: float, scale: float = 24.0, octaves: int = 3, seed: int = 42) -> float:
    """Smooth 2D value-noise FBM returning values in roughly `[-1.0, 1.0]`."""
    val = 0.0
    amp = 0.5
    freq = 1.0 / max(1.0, scale)
    norm = 0.0
    for o in range(octaves):
        sx = x * freq
        sz = z * freq
        ix, iz = int(math.floor(sx)), int(math.floor(sz))
        fx, fz = sx - ix, sz - iz
        ux = fx * fx * (3.0 - 2.0 * fx)
        uz = fz * fz * (3.0 - 2.0 * fz)
        s_o = seed + o * 7919
        n00 = hash01(ix, 0, iz, s_o) * 2.0 - 1.0
        n10 = hash01(ix + 1, 0, iz, s_o) * 2.0 - 1.0
        n01 = hash01(ix, 0, iz + 1, s_o) * 2.0 - 1.0
        n11 = hash01(ix + 1, 0, iz + 1, s_o) * 2.0 - 1.0
        nx0 = n00 + (n10 - n00) * ux
        nx1 = n01 + (n11 - n01) * ux
        val += (nx0 + (nx1 - nx0) * uz) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return val / max(1e-6, norm)

# SPDX-License-Identifier: GPL-3.0-only
"""Dimensioned snap-on roller for the SelfRising 90S STEP assembly, in mm."""

import argparse
import json
import math
from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent
ORIGINAL = Path("hardware/step/SelfRising-90S-assembled.stp")

COVER_BOTTOM = -6.10
AXLE_Z = -23.35
WHEEL_RADIUS = 16.0
WHEEL_WIDTH = 48.0
FORK_INNER = 24.45
FORK_OUTER = 31.60
AXLE_STOP = 30.30
JOURNAL_DIAMETER = 6.0
ROLLER_TOTAL_WIDTH = 60.0
CLIP_THROAT = 5.60
LATCH_NOSE_X = 29.15


def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def xz_prism(points, y0, y1):
    # Local XZ workplane normal is -Y, so extrude from the high-Y face.
    return (
        cq.Workplane("XZ", origin=(0, y1, 0))
        .polyline(points).close().extrude(y1 - y0).val()
    )


def cylinder_y(radius, y0, y1, z=AXLE_Z):
    return cq.Solid.makeCylinder(radius, y1 - y0, cq.Vector(0, y0, z), cq.Vector(0, 1, 0))


def fork():
    shell = xz_prism([
        (-14, -6.12), (14, -6.12), (14, -9.15), (8.2, -15),
        (8.1, -22), (8.1, -28.6), (6.7, -30.35), (-6.7, -30.35),
        (-8.1, -28.6), (-8.1, -22), (-8.2, -15), (-14, -9.15),
    ], FORK_INNER, FORK_OUTER)
    seat = cylinder_y(3.20, FORK_INNER - .03, AXLE_STOP)
    shoulder_clearance = cylinder_y(3.75, FORK_INNER - .03, FORK_INNER + .9)
    # The outer wall limits end play. Below the seat the jaws spring open.
    mouth = xz_prism([
        (-4.1, -30.7), (4.1, -30.7),
        (CLIP_THROAT / 2, -26.40), (CLIP_THROAT / 2, AXLE_Z - .01),
        (-CLIP_THROAT / 2, AXLE_Z - .01), (-CLIP_THROAT / 2, -26.40),
    ], FORK_INNER - .03, FORK_OUTER + .03)
    slot = (box(4.75, 5.95, FORK_INNER - .03, FORK_OUTER + .03, -30.7, -20.2)
            .fuse(cylinder_y_relief(5.35, -20.2)))
    return shell.cut(seat, shoulder_clearance, mouth, slot, slot.mirror("YZ"))


def cylinder_y_relief(x, z):
    return cq.Solid.makeCylinder(
        .60, FORK_OUTER - FORK_INNER + .06, cq.Vector(x, FORK_INNER - .03, z), cq.Vector(0, 1, 0)
    )


def cover_latch(y):
    # The hook enters the original front/rear opening between the two decks.
    # The beam and its relief are below the cover and outside its 60 mm edge.
    raw = xz_prism([
        (26.4, -7.0), (29.2, -7.0), (29.2, -14.3), (30.35, -16.1),
        (30.35, -3.31), (LATCH_NOSE_X, -3.31), (LATCH_NOSE_X, -2.96),
        (30.44, -1.67), (31.95, -1.67), (31.95, -16.6), (31.2, -18.7),
        (29.9, -18.7), (26.4, -9.15),
    ], y - 4.5, y + 4.5)
    [root_edge] = [
        edge for edge in raw.Edges()
        if abs(edge.Center().x - 30.35) < 1e-4 and abs(edge.Center().z + 16.1) < 1e-4
        and abs(edge.Length() - 9) < 1e-4
    ]
    return raw.fillet(.60, [root_edge])


def bracket():
    rail = box(18.20, 29.20, -31.5, 31.5, -9.15, COVER_BOTTOM)
    bridge = box(-29.2, 29.2, FORK_INNER, FORK_OUTER, -9.15, COVER_BOTTOM)
    stop = box(-14, 14, 30.27, FORK_OUTER, -9.15, -4.32)
    mounts = [cover_latch(y) for y in (-9.5, 9.5)]
    side_fork = fork()
    body = rail.fuse(rail.mirror("YZ"), bridge, bridge.mirror("XZ"), stop,
                     stop.mirror("XZ"), side_fork, side_fork.mirror("XZ"), *mounts,
                     *(part.mirror("YZ") for part in mounts))
    screw_access = [
        cq.Solid.makeCylinder(3.7, 6, cq.Vector(x, y, -10), cq.Vector(0, 0, 1))
        for x in (-24.74873734153, 24.74873734153)
        for y in (-24.74873734153, 24.74873734153)
    ]
    return body.cut(*screw_access).clean()


def roller():
    half = WHEEL_WIDTH / 2
    journal_radius = JOURNAL_DIAMETER / 2
    span = ROLLER_TOTAL_WIDTH / 2
    drum = cylinder_y(WHEEL_RADIUS, -half, half)
    axle = cylinder_y(journal_radius, -span, span)
    with_axle = drum.fuse(axle)
    circles = [edge for edge in with_axle.Edges() if edge.geomType() == "CIRCLE"]
    roots = [edge for edge in circles if abs(edge.radius() - journal_radius) < 1e-5
             and abs(abs(edge.Center().y) - half) < 1e-5]
    eased = with_axle.fillet(.9, roots)
    ends = [edge for edge in eased.Edges() if edge.geomType() == "CIRCLE" and (
        abs(edge.radius() - WHEEL_RADIUS) < 1e-5 or
        (abs(edge.radius() - journal_radius) < 1e-5 and abs(abs(edge.Center().y) - span) < 1e-5)
    )]
    return eased.chamfer(.4, .4, ends).clean()


def originals(src):
    stock = cq.importers.importStep(str(src)).solids().vals()
    cover = next(s for s in stock if s.BoundingBox().zmax < -3.59)
    return [s for s in stock if s is not cover], cover


def overlap(a, b):
    return sum(piece.Volume() for piece in a.intersect(b).Solids())


def check_press_paths(mount, wheel, stock):
    # Allow the latch noses to flex outward while the carrier rises.
    latch_region = box(28.9, 33, -16, 16, -7, 0)
    rigid_carrier = mount.cut(latch_region, latch_region.mirror("YZ"))
    # The two axle jaws spread in X; the upper saddle and end stops stay fixed.
    jaw_region = box(-4.15, 4.15, -32, 32, -32, AXLE_Z - .06)
    rigid_saddle = mount.cut(jaw_region)
    checks = ((rigid_carrier, stock), (wheel, rigid_saddle))
    return [
        round(max(overlap(moving.translate((0, 0, -float(offset))), fixed)
                  for offset in np.arange(0, 5.01, .25)), 6)
        for moving, fixed in checks
    ]


def tip_limit(fixed, sign):
    samples = np.asarray([v.toTuple() for part in fixed for v in part.tessellate(.17, .14)[0]])
    x, z = samples[:, 0], samples[:, 2] - AXLE_Z

    def clearance(degrees):
        angle = math.radians(degrees)
        return WHEEL_RADIUS + np.min(z * math.cos(angle) - sign * x * math.sin(angle))

    lower, upper = 0.0, 90.0
    for _ in range(24):
        middle = (lower + upper) / 2
        if clearance(middle) > 0:
            lower = middle
        else:
            upper = middle
    return lower, [float(clearance(n)) for n in (0, 10, 20, 30)]


def generate(src, output):
    output.mkdir(parents=True, exist_ok=True)
    rest, cover = originals(src)
    mount, wheel = bracket(), roller()
    parts = {"bracket": mount, "roller_with_journals": wheel}
    interfering = {}
    stock = cq.Compound.makeCompound([*rest, cover])
    for name, part in parts.items():
        assert part.isValid() and len(part.Solids()) == 1, (name, "invalid geometry")
        other = {"stock_robot": stock}
        other.update({key: value for key, value in parts.items() if key != name})
        interfering[name] = {key: round(overlap(part, value), 6) for key, value in other.items()}
    assert not any(volume for entry in interfering.values() for volume in entry.values()), interfering
    newparts = cq.Assembly(name="SelfRising_snap_roller_parts")
    colors = {"bracket": (.12, .46, .63), "roller_with_journals": (.15, .19, .24)}
    for name, part in parts.items():
        newparts.add(part, name=name, color=cq.Color(*colors[name]))
    newparts.export(str(output / "32mm-snap-roller-parts.step"))
    full = cq.Assembly(name="SelfRising_with_32mm_snap_roller")
    for index, part in enumerate(rest):
        full.add(part, name=f"stock_{index + 1}", color=cq.Color(.75, .30, .24))
    full.add(cover, name="stock_bottom_cover", color=cq.Color(.52, .24, .22))
    full.add(newparts, name="snap_roller")
    full.export(str(output / "SelfRising-with-32mm-roller.step"))
    # Lay the compliant fingers parallel to the print bed.
    print_mount = mount.rotate((0, 0, 0), (1, 0, 0), 90)
    print_mount.translate((0, 0, -print_mount.BoundingBox().zmin)).exportStl(
        str(output / "01-snap-roller-bracket.stl"), .035, .12)
    # Keep the axle in the print plane so the axle necks span the layer lines.
    wheel.translate((0, 0, -AXLE_Z + WHEEL_RADIUS)).exportStl(
        str(output / "02-32mm-roller-with-axle.stl"), .025, .09)

    front, front_gaps = tip_limit([*rest, cover, mount], 1)
    back, back_gaps = tip_limit([*rest, cover, mount], -1)
    fit_path = check_press_paths(mount, wheel, stock)
    assert fit_path == [0, 0], fit_path
    end_play = 2 * AXLE_STOP - ROLLER_TOTAL_WIDTH
    end_play_overlap = max(overlap(wheel.translate((0, sign * end_play / 2, 0)), mount)
                           for sign in (-1, 1))
    assert end_play_overlap < 1e-6, end_play_overlap
    report = {
        "input_STEP": str(ORIGINAL),
        "solid_intersections_mm3": interfering,
        "roller_diameter_mm": WHEEL_RADIUS * 2,
        "roller_width_mm": WHEEL_WIDTH,
        "integral_journal_diameter_mm": JOURNAL_DIAMETER,
        "roller_tip_to_tip_mm": ROLLER_TOTAL_WIDTH,
        "total_axial_end_play_mm": end_play,
        "wheel_clearance_between_fork_faces_mm": FORK_INNER * 2 - WHEEL_WIDTH,
        "journal_bearing_diametral_clearance_mm": 2 * 3.20 - JOURNAL_DIAMETER,
        "intersection_at_limits_of_axial_play_mm3": round(end_play_overlap, 6),
        "wheel_top_to_original_cover_mm": COVER_BOTTOM - AXLE_Z - WHEEL_RADIUS,
        "base_bottom_upright_clearance_mm": COVER_BOTTOM - AXLE_Z + WHEEL_RADIUS,
        "bracket_lowest_upright_clearance_mm": mount.BoundingBox().zmin - AXLE_Z + WHEEL_RADIUS,
        "fit_latch_interference_per_side_mm": 30.0 - LATCH_NOSE_X,
        "axle_snap_deflection_per_jaw_mm": (JOURNAL_DIAMETER - CLIP_THROAT) / 2,
        "press_path_rigid_geometry_overlap_mm3": dict(zip(("bracket", "axle"), fit_path)),
        "idealized_first_non_roller_contact_at_pitch_deg": [round(front, 2), round(back, 2)],
        "non_roller_clearance_at_0_10_20_30_deg_mm": [
            [round(n, 2) for n in gaps] for gaps in (front_gaps, back_gaps)
        ],
        "cad_solid_volume_cm3": {k: round(s.Volume() / 1000, 2) for k, s in parts.items()},
    }
    (output / "cad-fit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock-assembly", type=Path, default=HERE.parents[1] / ORIGINAL)
    parser.add_argument("--out", type=Path, default=HERE / "generated")
    args = parser.parse_args()
    generate(args.stock_assembly, args.out)

"""Extend the Lab Rax rails at two plain sections, preserving the ends and logo."""

from collections import Counter, defaultdict
from hashlib import sha256
from math import cos, hypot, radians, sin, sqrt
from pathlib import Path
from struct import Struct, unpack_from


PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "Sources" / "LabRax"
EXPORT = PROJECT / "Exports" / "rail-fit-v1"
TARGET_LENGTH = 364.0
PLATE_ANGLE = 42.0
CUTS = (24.123, 258.127)
FACET = Struct("<12fH")
PARTS = {
    "Horizontal Edge With Logo.stl": "Rax-Front-Logo-364mm.stl",
    "Solid Horizontal Edge.stl": "Rax-Bottom-Solid-364mm.stl",
}


def read_stl(path):
    raw = path.read_bytes()
    count, = unpack_from("<I", raw, 80)
    assert len(raw) == 84 + count * FACET.size, path
    return [
        (record[3:6], record[6:9], record[9:12])
        for record in FACET.iter_unpack(raw[84:])
    ]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def normal(face):
    a, b, c = face
    return cross(tuple(v - u for u, v in zip(a, b)),
                 tuple(v - u for u, v in zip(a, c)))


def clip(polygon, plane, keep_below):
    result = []
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        inside_a = (a[1] <= plane) if keep_below else (a[1] >= plane)
        inside_b = (b[1] <= plane) if keep_below else (b[1] >= plane)
        if inside_a:
            result.append(a)
        if inside_a != inside_b and a[1] != plane and b[1] != plane:
            lo, hi = sorted((a, b), key=lambda p: p[1])
            t = (plane - lo[1]) / (hi[1] - lo[1])
            result.append((lo[0] + t * (hi[0] - lo[0]), plane,
                           lo[2] + t * (hi[2] - lo[2])))
    return tuple(result)


def shifted(point, distance):
    x, y, z = point
    return (x, y + distance, z)


def stretch_at(faces, plane, distance):
    extended = []
    seam = []
    for face in faces:
        if min(p[1] for p in face) > plane:
            extended.append(tuple(shifted(p, distance) for p in face))
            continue
        if max(p[1] for p in face) < plane:
            extended.append(face)
            continue

        below = clip(face, plane, True)
        above = tuple(shifted(p, distance) for p in clip(face, plane, False))
        for polygon in (below, above):
            extended.extend((polygon[0], polygon[i], polygon[i + 1])
                            for i in range(1, len(polygon) - 1))
        for a, b in zip(below, below[1:] + below[:1]):
            if a[1] == b[1] == plane:
                a_far, b_far = shifted(a, distance), shifted(b, distance)
                extended.extend(((b, a, a_far), (b, a_far, b_far)))
                seam.append((a, b))
    assert seam
    assert Counter(a for a, _ in seam) == Counter(b for _, b in seam)
    section_area = abs(sum(a[0] * b[2] - b[0] * a[2] for a, b in seam)) / 2
    return extended, section_area


def bounds(faces):
    return [(min(axis), max(axis)) for axis in zip(*(p for f in faces for p in f))]


def volume(faces):
    return sum(sum(u * v for u, v in zip(a, cross(b, c))) for a, b, c in faces) / 6


def place_for_plate(faces, plate_angle):
    (xmin, xmax), (ymin, ymax), (zmin, _) = bounds(faces)
    center_x, center_y = (xmin + xmax) / 2, (ymin + ymax) / 2
    angle = radians(plate_angle - 90)

    def transform(point):
        x, y, z = point
        x -= center_x
        y -= center_y
        return (x * cos(angle) - y * sin(angle),
                x * sin(angle) + y * cos(angle), z - zmin)

    return [tuple(transform(p) for p in face) for face in faces]


def write_stl(path, faces, printer, placement="diagonal placement"):
    with path.open("wb") as output:
        output.write(f"Rax 5U | millimetres | {printer} {placement}".encode().ljust(80))
        output.write(len(faces).to_bytes(4, "little"))
        for face in faces:
            n = normal(face)
            length = sqrt(sum(v * v for v in n))
            assert length > 0
            output.write(FACET.pack(*(v / length for v in n), *face[0], *face[1], *face[2], 0))


def check_mesh(faces):
    directed = Counter((a, b) for face in faces for a, b in zip(face, face[1:] + face[:1]))
    assert all(a != b and n == directed.get((b, a)) == 1 for (a, b), n in directed.items())
    assert all(any(normal(face)) for face in faces)
    neighbours = defaultdict(list)
    for a, b in directed:
        neighbours[a].append(b)
    pending = [next(iter(neighbours))]
    while pending:
        pending.extend(neighbours.pop(pending.pop(), ()))
    assert not neighbours, "Multiple mesh components"
    return len(directed) // 2


def export_rail(rail, output, expected_volume, size, printer, angle, center, area, brim):
    path = EXPORT / output
    write_stl(path, place_for_plate(rail, angle), printer)
    result = read_stl(path)
    edge_count = check_mesh(result)
    measured_volume = volume(result)
    assert abs(measured_volume - expected_volume) < 0.05
    result_bounds = bounds(result)
    for (lo, hi), offset, (minimum, maximum) in zip(result_bounds[:2], center, area):
        assert lo + offset - brim >= minimum and hi + offset + brim <= maximum
    bed_x, bed_y, height = (hi - lo for lo, hi in result_bounds)
    print(f"{output}: native {size[0]:.3f} x {size[1]:.3f} x {size[2]:.3f} mm; "
          f"flat {bed_x:.3f} x {bed_y:.3f} x {height:.3f} mm; "
          f"{len(result)} triangles, {edge_count} edges, {measured_volume:.1f} mm^3")
    print(f"  SHA-256 {sha256(path.read_bytes()).hexdigest()}")


def main():
    EXPORT.mkdir(parents=True, exist_ok=True)
    for original, output in PARTS.items():
        stock = read_stl(SOURCE / original)
        start, end = bounds(stock)[1]
        added = (TARGET_LENGTH - (end - start)) / 2
        assert added > 0
        rail, section_a = stretch_at(stock, CUTS[0], added)
        rail, section_b = stretch_at(rail, CUTS[1] + added, added)
        stock_faces = set(stock)
        rail_faces = set(rail)
        assert all(f in rail_faces for f in stock_faces if max(p[1] for p in f) < CUTS[0])
        assert all(tuple(shifted(p, added * 2) for p in f) in rail_faces
                   for f in stock_faces if min(p[1] for p in f) > CUTS[1])
        assert all(tuple(shifted(p, added) for p in f) in rail_faces for f in stock_faces
                   if min(p[1] for p in f) > CUTS[0] and max(p[1] for p in f) < CUTS[1])
        size = [hi - lo for lo, hi in bounds(rail)]
        assert abs(size[1] - TARGET_LENGTH) < 1e-6
        expected_volume = volume(stock) + added * (section_a + section_b)
        export_rail(rail, output, expected_volume, size, "H2S", PLATE_ANGLE,
                    center=(170, 160), area=((0, 340), (0, 320)), brim=10)
        if original == "Horizontal Edge With Logo.stl":
            export_rail(rail, "Rax-Front-Logo-364mm-H2D-Right.stl", expected_volume, size,
                        "H2D right nozzle", angle=48,
                        center=(175, 160), area=((25, 350), (0, 320)), brim=5)


if __name__ == "__main__":
    main()

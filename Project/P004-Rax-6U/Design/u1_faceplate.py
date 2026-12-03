"""U1 faceplate fit-check from v2 tray coordinates. All dimensions in millimetres."""

from collections import Counter
from math import cos, radians, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from bottom_plate import DEVICES, WIDTH as TRAY_WIDTH
from widen_rails import bounds, check_mesh, read_stl, volume, write_stl


PROJECT = Path(__file__).resolve().parents[1]
OUTPUT = PROJECT / "Exports" / "u1-front-plate-v1"
SCREW_SPAN = 318.275
EAR_MARGIN = 8.0
WIDTH, HEIGHT, THICKNESS = SCREW_SPAN + 2 * EAR_MARGIN, 43.5, 4.0
PLATE_ANGLE = 42.0
SLOT_WIDTH, SLOT_HEIGHT = 8.5, 13.0
TRAY_OFFSET = (WIDTH - TRAY_WIDTH) / 2


def rounded_rect(left, bottom, right, top, radius):
    polygon = []
    for x, y, angle in (
        (right - radius, bottom + radius, -90),
        (right - radius, top - radius, 0),
        (left + radius, top - radius, 90),
        (left + radius, bottom + radius, 180),
    ):
        for degrees in range(angle, angle + 91, 15):
            a = radians(degrees)
            point = round(x + radius * cos(a), 6), round(y + radius * sin(a), 6)
            if not polygon or polygon[-1] != point:
                polygon.append(point)
    if polygon[0] == polygon[-1]:
        polygon.pop()
    return tuple(polygon)


WINDOWS = tuple(
    rounded_rect(TRAY_OFFSET + left - 0.7, 4.0,
                 TRAY_OFFSET + right + 0.7, HEIGHT - 4.0, 2.5)
    for left, _, right, _ in DEVICES.values()
)
SLOTS = tuple(
    rounded_rect(x - SLOT_WIDTH / 2, (HEIGHT - SLOT_HEIGHT) / 2,
                 x + SLOT_WIDTH / 2, (HEIGHT + SLOT_HEIGHT) / 2, SLOT_WIDTH / 2)
    for x in (EAR_MARGIN, WIDTH - EAR_MARGIN)
)


def edge_pairs(points):
    return zip(points, points[1:] + points[:1])


def intersections(edges, y):
    return sorted({
        round(ax + (y - ay) * (bx - ax) / (by - ay), 6)
        for (ax, ay), (bx, by) in edges
        if min(ay, by) <= y <= max(ay, by) and ay != by
    })


def plate_mesh(holes):
    """Triangulate horizontal strips, then close boundary edges with side faces."""
    edges = [tuple(edge_pairs(hole)) for hole in holes]
    rows = sorted({0, HEIGHT, *(y for hole in holes for _, y in hole)})
    breaks = {y: sorted({0, WIDTH, *(x for es in edges for x in intersections(es, y))})
              for y in rows}
    top = []
    for low, high in zip(rows, rows[1:]):
        active = [es for es in edges if intersections(es, (low + high) / 2)]
        # Holes are disjoint along X, independent of Y.
        sides = []
        for y in (low, high):
            row = [0]
            for hole_edges in active:
                hit = intersections(hole_edges, y)
                row.extend((hit[0], hit[-1]))
            sides.append([*row, WIDTH])
        for i in range(0, len(sides[0]), 2):
            a, b = sides[0][i:i + 2]
            c, d = sides[1][i:i + 2]
            bottom = [(x, low) for x in breaks[low] if a <= x <= b]
            upper = [(x, high) for x in reversed(breaks[high]) if c <= x <= d]
            polygon = bottom + upper
            center = ((a + b + c + d) / 4, (low + high) / 2)
            top.extend((center, start, end) for start, end in edge_pairs(polygon))

    directed = Counter((a, b) for face in top for a, b in edge_pairs(face))
    mesh = []
    for face in top:
        mesh.append(tuple((*p, THICKNESS) for p in face))
        mesh.append(tuple((*p, 0.0) for p in reversed(face)))
    for (a, b), count in directed.items():
        assert count == 1
        if (b, a) not in directed:
            a0, b0 = (*a, 0.0), (*b, 0.0)
            a1, b1 = (*a, THICKNESS), (*b, THICKNESS)
            mesh.extend(((a0, b0, b1), (a0, b1, a1)))
    return mesh


def orient_on_bed(faces):
    a = radians(PLATE_ANGLE)

    def rotate(point):
        x, y, z = point
        x, y = x - WIDTH / 2, y - HEIGHT / 2
        return x * cos(a) - y * sin(a), x * sin(a) + y * cos(a), z

    return [tuple(rotate(p) for p in face) for face in faces]


def preview_png(path, faces):
    image = Image.new("RGB", (1450, 540), "#f5f7fa")
    draw = ImageDraw.Draw(image)
    font_dir = Path("C:/Windows/Fonts")
    normal = ImageFont.truetype(str(font_dir / "segoeui.ttf"), 23)
    label = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 25)
    title = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 46)
    ink, muted = "#172e45", "#526a7d"
    scale, x0, y0 = 3.75, 98, 350

    def xy(x, y):
        return round(x0 + x * scale), round(y0 - y * scale)

    draw.text((95, 51), "Rax U1 front plate", font=title, fill=ink)
    draw.text((97, 113), "Front view  /  334.28 × 43.50 × 4.00 mm", font=normal, fill=muted)
    for face in faces:
        if all(z == THICKNESS for _, _, z in face):
            draw.polygon([xy(x, y) for x, y, _ in face], fill="#b7c8d9", outline="#b7c8d9")
    draw.rectangle((xy(0, HEIGHT), xy(WIDTH, 0)), outline=ink, width=2)
    for hole in WINDOWS + SLOTS:
        draw.line([xy(*p) for p in (*hole, hole[0])], fill=ink, width=2)
    for (name, (left, _, right, _)), detail in zip(
        DEVICES.items(), ("LED viewing and airflow", "RJ45, LEDs and reset access")
    ):
        label_x, label_y = xy(TRAY_OFFSET + (left + right) / 2, HEIGHT / 2)
        draw.text((label_x, label_y - 18), name, fill=ink, font=label, anchor="mm")
        draw.text((label_x, label_y + 19), detail, fill=muted, font=normal, anchor="mm")
    draw.text((725, 387), "318.275 mm nominal mounting centres  •  M6 adjustment slots",
              font=normal, fill=ink, anchor="mt")
    draw.text((725, 456), "Fit check: verify LED sightline and RJ45 release-tab access in the rack.",
              font=normal, fill=muted, anchor="mt")
    image.save(path)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    stem = "Rax-U1-Front-Plate-v1"
    mesh = plate_mesh(tuple(sorted(WINDOWS + SLOTS, key=lambda hole: min(x for x, _ in hole))))
    check_mesh(mesh)
    area = sum(abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in edge_pairs(hole))) / 2
               for hole in WINDOWS + SLOTS)
    expected_volume = (WIDTH * HEIGHT - area) * THICKNESS
    assert abs(volume(mesh) - expected_volume) < 0.05
    stl = OUTPUT / f"{stem}.stl"
    write_stl(stl, orient_on_bed(mesh), "H2S-H2D U1")
    exported = read_stl(stl)
    check_mesh(exported)
    assert abs(volume(exported) - expected_volume) < 0.05
    footprint = tuple(hi - lo for lo, hi in bounds(exported)[:2])
    assert footprint[0] + 20 <= 300 and footprint[1] + 20 <= 320
    preview_png(OUTPUT / f"{stem}.png", mesh)
    print(f"Faceplate: {WIDTH:.3f} × {HEIGHT:.3f} × {THICKNESS:.3f} mm")
    print(f"Plate footprint: {footprint[0]:.2f} × {footprint[1]:.2f} mm")
    print(f"Closed STL: {len(exported)} triangles, {volume(exported):.2f} mm³")


if __name__ == "__main__":
    main()

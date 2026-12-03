"""Build the U1 floor with open ventilation and low chassis stops, in millimetres."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from widen_rails import bounds, check_mesh, read_stl, volume, write_stl


PROJECT = Path(__file__).resolve().parents[1]
OUTPUT = PROJECT / "Exports" / "u1-bottom-plate-v2"
WIDTH, DEPTH = 309.8, 171.5
FLOOR, STOP_HEIGHT = 3.0, 2.5
RIM_WIDTH, RIM_THICKNESS = 4.0, 2.75
DEVICES = {
    "ARRIS CM8200": (7.8, 12.0, 139.8, 144.0),
    "TP-Link TL-SG108PE": (144.0, 12.0, 302.0, 113.0),
}
VENTS = [
    (x, y, x + 8, y + 22)
    for label, (left, front, right, rear) in DEVICES.items()
    for x in range(round(left + 24), round(right - 26), 16)
    for y in ((40, 87) if label == "ARRIS CM8200" else (37, 74))
]


def make_stops():
    stops = []
    for left, front, right, rear in DEVICES.values():
        for x0, x1 in ((left + 4, left + 14), (right - 14, right - 4)):
            stops.append((x0, front - 3.2, x1, front - 0.8))
    left, _, right, rear = DEVICES["ARRIS CM8200"]
    stops.extend([
        (4.0, 20.0, left - 0.8, 45.0),
        (4.0, rear - 27.0, left - 0.8, rear + 0.8),
        (4.0, rear + 0.8, left + 22.0, rear + 6.8),
        (right - 22.0, rear + 0.8, right - 4.0, rear + 6.8),
    ])
    left, _, right, rear = DEVICES["TP-Link TL-SG108PE"]
    stops.extend([
        (right + 0.8, 20.0, WIDTH - RIM_WIDTH, 45.0),
        (right + 0.8, rear - 27.0, WIDTH - RIM_WIDTH, rear + 0.8),
        (right - 22.0, rear + 0.8, WIDTH - RIM_WIDTH, rear + 6.8),
        (left + 4.0, rear + 0.8, left + 22.0, rear + 6.8),
        (140.6, 20.0, 143.2, 137.0),
    ])
    return stops


STOPS = make_stops()


def mesh_plate():
    """Mesh only the exposed sides of occupied rectangular cells."""
    features = VENTS + STOPS
    xs = sorted({0, RIM_WIDTH, WIDTH - RIM_WIDTH, WIDTH, *(r[k] for r in features for k in (0, 2))})
    ys = sorted({0, RIM_WIDTH, DEPTH - RIM_WIDTH, DEPTH, *(r[k] for r in features for k in (1, 3))})
    zs = (0, RIM_THICKNESS, FLOOR, FLOOR + STOP_HEIGHT)
    solid = set()
    for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
        for j, (y0, y1) in enumerate(zip(ys, ys[1:])):
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            if any(l < x < r and f < y < b for l, f, r, b in VENTS):
                continue
            solid.add((i, j, 0))
            if RIM_WIDTH < x < WIDTH - RIM_WIDTH and RIM_WIDTH < y < DEPTH - RIM_WIDTH:
                solid.add((i, j, 1))
            if any(l < x < r and f < y < b for l, f, r, b in STOPS):
                solid.add((i, j, 2))

    faces = []
    for i, j, k in sorted(solid):
        a, b, c, d, e, f, g, h = (
            (xs[i + dx], ys[j + dy], zs[k + dz])
            for dx, dy, dz in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
                               (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))
        )
        for neighbour, quad in (
            ((i-1, j, k), (a, e, h, d)), ((i+1, j, k), (b, c, g, f)),
            ((i, j-1, k), (a, b, f, e)), ((i, j+1, k), (d, h, g, c)),
            ((i, j, k-1), (a, d, c, b)), ((i, j, k+1), (e, f, g, h)),
        ):
            if neighbour not in solid:
                p, q, r, s = quad
                faces.extend(((p, q, r), (p, r, s)))
    return faces


def write_preview(path, faces):
    scale = 3.5
    xoffset, yoffset = 105, 160
    bg = "#f5f7fa"
    image = Image.new("RGB", (1300, 935), bg)
    draw = ImageDraw.Draw(image)
    font_dir = Path("C:/Windows/Fonts")
    font = ImageFont.truetype(str(font_dir / "segoeui.ttf"), 22)
    title = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 42)
    label = ImageFont.truetype(str(font_dir / "segoeuib.ttf"), 23)
    ink, muted, teal = "#162c43", "#4f6375", "#007d7c"

    def xy(x, y):
        return (round(xoffset + x * scale), round(yoffset + (DEPTH - y) * scale))

    draw.text((85, 51), "Rax U1 bottom plate", font=title, fill=ink)
    draw.text((87, 105), "Top view  /  309.8 × 171.5 mm  /  H2S", font=font, fill=muted)
    for face in faces:
        z = face[0][2]
        if z > 0 and all(p[2] == z for p in face):
            polygon = [xy(x, y) for x, y, _ in face]
            color = {RIM_THICKNESS: "#d6e1ec", FLOOR: "#b7c8d9"}.get(z, teal)
            draw.polygon(polygon, fill=color, outline=color)
    draw.rectangle((xy(0, DEPTH), xy(WIDTH, 0)), outline=ink, width=2)
    for name, (x0, y0, x1, y1) in DEVICES.items():
        top_left, bottom_right = xy(x0, y1), xy(x1, y0)
        draw.rectangle((top_left, bottom_right), width=3, outline="#455b75")
        draw.text((top_left[0] + 14, top_left[1] + 8), name, fill=ink, font=label)
    draw.text((650, yoffset - 20), "REAR / CABLE EXIT", font=font, fill=muted, anchor="ms")
    draw.text((650, 786), "FRONT / DEVICE ACCESS", font=font, fill=muted, anchor="mt")
    draw.rectangle((105, 851, 129, 875), fill=teal)
    draw.text((144, 849), "Reinforced stops", fill=ink, font=font)
    draw.rectangle((423, 851, 447, 875), fill=bg, outline=ink, width=2)
    draw.text((462, 849), "Through-vents", fill=ink, font=font)
    draw.rectangle((760, 851, 784, 875), fill="#b7c8d9", outline=ink, width=2)
    draw.text((799, 849), "3 mm floor / 2.75 mm rim", fill=ink, font=font)
    image.save(path)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    stl = OUTPUT / "Rax-U1-Bottom-Plate-H2S-v2.stl"
    preview = OUTPUT / "Rax-U1-Bottom-Plate-H2S-v2.png"
    write_stl(stl, mesh_plate(), "H2S U1", "flat placement")
    exported = read_stl(stl)
    check_mesh(exported)
    size = tuple(hi - lo for lo, hi in bounds(exported))
    assert all(abs(a - b) < 0.001 for a, b in zip(size, (WIDTH, DEPTH, FLOOR + STOP_HEIGHT)))
    assert size[0] + 20 <= 340 and size[1] + 20 <= 320
    for feature in STOPS + VENTS:
        left, front, right, rear = feature
        for dl, df, dr, db in DEVICES.values():
            if feature in STOPS:
                assert not (left < dr and right > dl and front < db and rear > df)
        assert RIM_WIDTH <= left < right <= WIDTH - RIM_WIDTH
        assert RIM_WIDTH <= front < rear <= DEPTH - RIM_WIDTH
    rim = [
        z for face in exported for x, y, z in face
        if x < RIM_WIDTH - 0.001 or x > WIDTH - RIM_WIDTH + 0.001
        or y < RIM_WIDTH - 0.001 or y > DEPTH - RIM_WIDTH + 0.001
    ]
    assert max(rim) == RIM_THICKNESS
    expected = WIDTH * DEPTH * FLOOR
    interior = (WIDTH - 2 * RIM_WIDTH) * (DEPTH - 2 * RIM_WIDTH)
    expected -= (WIDTH * DEPTH - interior) * (FLOOR - RIM_THICKNESS)
    expected -= sum((r-l)*(b-f)*FLOOR for l, f, r, b in VENTS)
    expected += sum((r-l)*(b-f)*STOP_HEIGHT for l, f, r, b in STOPS)
    assert abs(volume(exported) - expected) < 0.05
    write_preview(preview, exported)
    h2d = OUTPUT / "Rax-U1-Bottom-Plate-H2D-90deg-v2.stl"
    rotated = [tuple((DEPTH - y, x, z) for x, y, z in face) for face in exported]
    write_stl(h2d, rotated, "H2D U1", "90-degree placement")
    h2d_mesh = read_stl(h2d)
    check_mesh(h2d_mesh)
    footprint = tuple(hi - lo for lo, hi in bounds(h2d_mesh)[:2])
    assert footprint[0] + 6 <= 300 and footprint[1] + 6 <= 320
    assert abs(volume(h2d_mesh) - expected) < 0.05
    print(f"{stl.name}: {size[0]:.2f} × {size[1]:.2f} × {size[2]:.2f} mm")
    print(f"{len(exported)} triangles, {len(VENTS)} through-vents, {len(STOPS)} stops")
    print(preview.name)
    print(f"{h2d.name}: {footprint[0]:.2f} × {footprint[1]:.2f} mm footprint")


if __name__ == "__main__":
    main()

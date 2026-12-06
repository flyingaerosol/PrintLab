"""Build the P004 fit-check mount and place it with the existing H2S parts."""

from math import pi
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import xml.etree.ElementTree as ET

from manifold3d import Error, Manifold

PROJECT = Path(__file__).resolve().parents[1]
WIDTH = 334.275
HEIGHT = 44
CHASSIS_WIDTH = 226
CHASSIS_EDGE = (WIDTH - CHASSIS_WIDTH) / 2
HOLE_HEIGHTS = (6.323, 38.127)
FACE_VENT_WIDTH, FACE_VENT_HEIGHT, FACE_VENT_RADIUS = 8, 24, 3
NS = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'

def box(x, y, z, w, h, d):
    return Manifold.cube((w, h, d)).translate((x, y, z))

def bore(x, y):
    return Manifold.cylinder(8, 3.4, circular_segments=40).translate((x, y, -1))

def rounded_opening(x, y, width, height, radius):
    opening = box(x + radius, y, -1, width - 2 * radius, height, 6)
    opening += box(x, y + radius, -1, width, height - 2 * radius, 6)
    for cx in (x + radius, x + width - radius):
        for cy in (y + radius, y + height - radius):
            opening += Manifold.cylinder(
                6, radius, circular_segments=24
            ).translate((cx, cy, -1))
    return opening

def side_panel():
    width, height = 228.15, 175.90
    panel = box(0, 0, 0, width, height, 3)
    for x in (17.5, 70.9, 124.3, 177.65):
        for y in (18, 72.45, 126.9):
            panel -= rounded_opening(x, y, 33, 31, 5)
    return panel

def faceplate():
    plate = box(0, 0, 0, WIDTH, HEIGHT, 4)
    plate -= box((WIDTH - 227) / 2, 4, -1, 227, 36, 6)
    for x in (8, WIDTH - 8):
        for y in HOLE_HEIGHTS:
            plate -= bore(x, y)
    for x in (24, 39):
        for left in (x, WIDTH - x - FACE_VENT_WIDTH):
            plate -= rounded_opening(left, 10, FACE_VENT_WIDTH,
                                     FACE_VENT_HEIGHT, FACE_VENT_RADIUS)
    for x in (CHASSIS_EDGE - 1, WIDTH - CHASSIS_EDGE - 14):
        plate += box(x, 0.75, 3.5, 15, 3.5, 21.5)
    return plate

def left_rear():
    ear = box(0, 0, 0, 25, HEIGHT, 5)
    for y in HOLE_HEIGHTS:
        ear -= bore(8, y)
    # x points inward and z runs forward from the rear mounting face.
    web = box(20, 0, 0, 33, 20.75, 9)
    arm = box(45, 0, 5, 8, 13, 125)
    # Spread the load from the long arm into the full-depth mounting root.
    corner_gusset = Manifold.hull_points([
        (x, y, z)
        for y in (0, 13)
        for x, z in ((20, 6), (48, 6), (48, 36))
    ])
    height_transition = Manifold.hull_points([
        (x, y, z)
        for x in (45, 53)
        for y, z in ((12, 7), (20.75, 7), (12, 40))
    ])
    pad = box(48, 0, 109, CHASSIS_EDGE + 12 - 48, 4.25, 21)
    return ear + web + arm + corner_gusset + height_transition + pad

def q(name):
    return '{' + NS + '}' + name

def add_part(model, identifier, name, solid, x, y):
    assert solid.status() == Error.NoError and len(solid.decompose()) == 1
    mesh = solid.to_mesh()
    points = mesh.vert_properties[:, :3]
    points = points - points.min(axis=0)
    assert solid.volume() > 0
    part = ET.SubElement(model.find(q('resources')), q('object'),
                         id=str(identifier), name=name, type='model')
    geom = ET.SubElement(part, q('mesh'))
    vertices = ET.SubElement(geom, q('vertices'))
    for v in points:
        ET.SubElement(vertices, q('vertex'), dict(zip('xyz', map(str, v))))
    triangles = ET.SubElement(geom, q('triangles'))
    for triangle in mesh.tri_verts:
        ET.SubElement(triangles, q('triangle'),
                      dict(zip(('v1', 'v2', 'v3'), map(str, triangle))))
    ET.SubElement(model.find(q('build')), q('item'), objectid=str(identifier),
                  transform=f'1 0 0 0 1 0 0 0 1 {x} {y} 0')

def place_print_parts(model):
    resources = model.find(q('resources'))
    build = model.find(q('build'))
    resources.remove(next(part for part in resources if part.get('id') == '1'))
    build.remove(next(item for item in build if item.get('objectid') == '1'))
    for part in resources:
        # The original STL's y=28 face is its broad backing surface.
        vertices = part.find(q('mesh')).find(q('vertices'))
        for vertex in vertices:
            vertex.set('y', str(44 - float(vertex.get('y'))))
            vertex.set('z', str(28 - float(vertex.get('z'))))
    panel = side_panel()
    plate = faceplate()
    print(f'Panel solid volume reduced by {100*(1-panel.volume()/(228.15*175.9*3)):.1f}%')
    vent_area = FACE_VENT_WIDTH * FACE_VENT_HEIGHT - (4 - pi) * FACE_VENT_RADIUS**2
    unvented_plate_volume = plate.volume() + 4 * vent_area * 4
    print(f'Faceplate solid volume reduced by {100*(1-plate.volume()/unvented_plate_volume):.1f}%')
    add_part(model, 1, '5U Side Panel - vented', panel, 10, 15)
    add_part(model, 4, 'ER7212PC vented front faceplate', plate, (340-WIDTH)/2, 201)
    rear = left_rear()
    # Print on the continuous underside, with the 130 mm arm along the bed.
    add_part(model, 5, 'ER7212PC left rear support',
             rear.rotate((90, 0, 90)), 20, 251)
    add_part(model, 6, 'ER7212PC right rear support',
             rear.mirror((1, 0, 0)).rotate((90, 0, 90)), 173, 251)

def verify_layout(model):
    items = model.find(q('build'))
    resources = {part.get('id'): part for part in model.find(q('resources'))}
    rectangles = []
    for item in items:
        part = resources[item.get('objectid')]
        points = [tuple(float(v.get(k)) for k in 'xyz')
                  for v in part.find(q('mesh')).find(q('vertices'))]
        x, y, z = map(float, item.get('transform').split()[-3:])
        low = tuple(min(p[k] for p in points) + d for k, d in enumerate((x, y, z)))
        high = tuple(max(p[k] for p in points) + d for k, d in enumerate((x, y, z)))
        assert all(a >= -0.001 and b <= limit + 0.001
                   for a, b, limit in zip(low, high, (340, 320, 340)))
        assert abs(low[2]) < 0.001
        for a, b in rectangles:
            assert high[0] < a[0] or b[0] < low[0] or high[1] < a[1] or b[1] < low[1]
        rectangles.append((low, high))
        print(part.get('name'), tuple(round(b-a, 2) for a, b in zip(low, high)))

def main():
    exports = PROJECT / 'Exports'
    with ZipFile(exports / 'H2S-side-panel-and-two-holders.3mf') as base:
        model = ET.fromstring(base.read('3D/3dmodel.model'))
        metadata = {name: base.read(name) for name in ('[Content_Types].xml', '_rels/.rels')}
    ET.register_namespace('', NS)
    place_print_parts(model)
    verify_layout(model)
    out = exports / 'H2S-P004-ER7212PC-v3.3mf'
    with ZipFile(out, 'w', ZIP_DEFLATED) as package:
        for name, data in metadata.items():
            package.writestr(name, data)
        package.writestr('3D/3dmodel.model', ET.tostring(model, encoding='utf-8'))
    with ZipFile(out) as package:
        assert package.testzip() is None
        assert len(ET.fromstring(package.read('3D/3dmodel.model')).find(q('build'))) == 6
    print(out)

if __name__ == '__main__':
    main()

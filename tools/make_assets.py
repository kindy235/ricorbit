#!/usr/bin/env python3
"""Generate everything the moon is made of, apart from the scene and the prefabs.

    python tools/make_assets.py [models moon textures dust sky audio icon]

Generated, and the generator committed beside its output, so there is no licence
to track and every number here was chosen. Run twice, it writes the same bytes.
Standard library only. The writers came from Perihelion's tool of this name.

Models are written +Y up, as glTF has it; the engine turns them to its own -Y
at import. The ground is shaped by moon_map.py, and `moon` writes what the rules
need of that into assets/scripts/map.as.
"""
import json
import math
import os
import random
import struct
import sys
import wave
import zlib
from concurrent.futures import ProcessPoolExecutor

import moon_map

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', 'assets'))
RADIUS = moon_map.RADIUS


def out_path(*parts):
    path = os.path.join(OUT, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def report(path):
    print('%-36s %8.1f KB' % (os.path.relpath(path, OUT), os.path.getsize(path) / 1024.0), flush=True)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def mix(a, b, t):
    return a + (b - a) * t


def smoothstep(a, b, v):
    t = clamp((v - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def add(a, b):
    return [x + y for x, y in zip(a, b)]


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def scale(a, s):
    return [x * s for x in a]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def unit(a):
    n = math.sqrt(sum(x * x for x in a)) or 1.0
    return [x / n for x in a]


class Noise:
    """Value noise in three dimensions. `period` wraps x and y, for a texture
    that tiles."""

    def __init__(self, seed, period=None):
        rng = random.Random(seed)
        self.table = [rng.random() for _ in range(4096)]
        self.period = period

    def cell(self, x, y, z, period):
        if period:
            x %= period
            y %= period
        return self.table[(x * 73856093 ^ y * 19349663 ^ z * 83492791) & 4095]

    def at(self, x, y, z, period=None):
        xi, yi, zi = math.floor(x), math.floor(y), math.floor(z)
        u, v, w = (f * f * (3.0 - 2.0 * f) for f in (x - xi, y - yi, z - zi))
        c = self.cell
        lo = mix(mix(c(xi, yi, zi, period), c(xi + 1, yi, zi, period), u),
                 mix(c(xi, yi + 1, zi, period), c(xi + 1, yi + 1, zi, period), u), v)
        hi = mix(mix(c(xi, yi, zi + 1, period), c(xi + 1, yi, zi + 1, period), u),
                 mix(c(xi, yi + 1, zi + 1, period), c(xi + 1, yi + 1, zi + 1, period), u), v)
        return mix(lo, hi, w)

    def fbm(self, x, y, z, octaves):
        total = norm = 0.0
        amplitude, period = 1.0, self.period
        for _ in range(octaves):
            total += self.at(x, y, z, period) * amplitude
            norm += amplitude
            amplitude *= 0.5
            x, y, z = x * 2.0, y * 2.0, z * 2.0 + 11.0
            period = period * 2 if period else None
        return total / norm


class Mesh:
    """Flat-shaded triangles, each facet catching the light by itself, which is
    the look of everything but the ground."""

    def __init__(self):
        self.positions, self.normals, self.uvs = [], [], []
        self.colours = []           # of each vertex, for a mesh that has them; the material's is multiplied by it

    def triangle(self, a, b, c, uv=None, normals=None, colours=None):
        n = unit(cross(sub(b, a), sub(c, a)))
        for i, p in enumerate((a, b, c)):
            self.positions += p
            self.normals += normals[i] if normals else n
            self.uvs += uv[i] if uv else [p[0] * 0.5 + p[1] * 0.31, p[2] * 0.5 + p[1] * 0.27]
        self.colours += colours or []

    def quad(self, a, b, c, d):
        self.triangle(a, b, c)
        self.triangle(a, c, d)

    def plate(self, corners, outward, thickness):
        """A slab: `corners` counter-clockwise seen from outside."""
        inner = [sub(p, scale(outward, thickness)) for p in corners]
        n = len(corners)
        for i in range(1, n - 1):
            self.triangle(corners[0], corners[i], corners[i + 1])
            self.triangle(inner[0], inner[i + 1], inner[i])
        for i in range(n):
            j = (i + 1) % n
            self.quad(corners[j], corners[i], inner[i], inner[j])

    def convex(self, faces):
        """The faces of a convex solid, each turned to face away from its middle."""
        corners = [p for f in faces for p in f]
        middle = scale([sum(p[i] for p in corners) for i in range(3)], 1.0 / len(corners))
        for face in faces:
            n = cross(sub(face[1], face[0]), sub(face[2], face[0]))
            if sum(x * y for x, y in zip(n, sub(face[0], middle))) < 0.0:
                face = face[::-1]
            for i in range(1, len(face) - 1):
                self.triangle(face[0], face[i], face[i + 1])

    def write(self, name, colour, metallic, roughness):
        # Each different vertex once, in the order they are first met.
        rows, order = {}, []
        for i in range(len(self.positions) // 3):
            row = struct.pack('<8f', *self.positions[i * 3:i * 3 + 3], *self.normals[i * 3:i * 3 + 3], *self.uvs[i * 2:i * 2 + 2])
            if self.colours:
                row += bytes(int(clamp(c) * 255.0 + 0.5) for c in self.colours[i]) + b'\xff'
            order.append(rows.setdefault(row, len(rows)))
        blobs = [b''.join(row[a:b] for row in rows) for a, b in ((0, 12), (12, 24), (24, 32))]
        blobs.append(struct.pack('<%dI' % len(order), *order))
        axes = [self.positions[i::3] for i in range(3)]
        views, accessors, data = [], [], b''
        for i, blob in enumerate(blobs):
            views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(blob),
                          'target': 34963 if i == 3 else 34962})
            accessors.append({'bufferView': i, 'componentType': 5125 if i == 3 else 5126,
                              'count': len(order) if i == 3 else len(rows),
                              'type': ('VEC3', 'VEC3', 'VEC2', 'SCALAR')[i]})
            data += blob
        accessors[0].update(min=[min(a) for a in axes], max=[max(a) for a in axes])
        attributes = {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}
        if self.colours:
            blob = b''.join(row[32:36] for row in rows)
            views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(blob), 'target': 34962})
            accessors.append({'bufferView': 4, 'componentType': 5121, 'normalized': True, 'count': len(rows), 'type': 'VEC4'})
            attributes['COLOR_0'] = 4
            data += blob
        document = {
            'asset': {'version': '2.0', 'generator': 'what-goes-around tools/make_assets.py'},
            'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'name': name, 'mesh': 0}],
            'meshes': [{'name': name, 'primitives': [
                {'attributes': attributes, 'indices': 3, 'material': 0}]}],
            'materials': [{'name': name, 'pbrMetallicRoughness': {
                'baseColorFactor': list(colour) + [1.0], 'metallicFactor': metallic, 'roughnessFactor': roughness}}],
            'accessors': accessors, 'bufferViews': views, 'buffers': [{'byteLength': len(data)}]}
        text = json.dumps(document, separators=(',', ':')).encode('utf-8')
        text += b' ' * (-len(text) % 4)
        path = out_path('models', name + '.glb')
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(text) + len(data)))
            f.write(struct.pack('<II', len(text), 0x4E4F534A) + text)
            f.write(struct.pack('<II', len(data), 0x004E4942) + data)
        report(path)


def icosahedron():
    g = (1.0 + math.sqrt(5.0)) / 2.0
    points = [unit(p) for p in ([-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g],
                                [0, -1, -g], [0, 1, -g], [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1])]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
             (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
             (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    return [[points[i] for i in f] for f in faces]


def divided(faces):
    out = []
    for a, b, c in faces:
        ab, bc, ca = unit(add(a, b)), unit(add(b, c)), unit(add(c, a))
        out += [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]]
    return out


def make_moon():
    """The ground: the craters the rules know, shaped by the same `bowl`, then what
    is too slight for them to: dents, and an unevenness of a few centimetres.
    Its colour is in its vertices, since a texture this large would be a blur:
    darker seas, and pale dust thrown out of the youngest craters."""
    noise, shades, rng = Noise(5), Noise(29), random.Random(12)
    holes = [(p, r, d, math.cos(r * 3.4 / RADIUS), rng.random() < 0.4, rng.uniform(0.0, 40.0)) for p, r, d in moon_map.craters]
    dents = [(p, r, math.cos(r * moon_map.RIM_ENDS / RADIUS)) for p, r in moon_map.dents]

    def ground(p):
        x, y, z = p
        high = (0.10 * (noise.fbm(x * 9 + 20, y * 9 + 20, z * 9 + 20, 3) - 0.5) + 0.05 * (noise.at(x * 55 + 90, y * 55 + 90, z * 55 + 90) - 0.5))
        sea = smoothstep(0.44, 0.58, shades.fbm(x * 1.7 + 30, y * 1.7 + 30, z * 1.7 + 30, 4))
        shade = mix(0.80, 0.42, sea) + 0.16 * (shades.fbm(x * 14 + 60, y * 14 + 60, z * 14 + 60, 2) - 0.5)
        for (a, b, c), reach, depth, edge, young, spun in holes:
            if x * a + y * b + z * c > edge:
                d = math.acos(min(1.0, x * a + y * b + z * c)) * RADIUS / reach
                if d < moon_map.RIM_ENDS:
                    high += moon_map.bowl(d, depth)
                    # Seen along the ground from 10 m, a rim is all there is of a crater.
                    shade += 0.26 * math.exp(-((d - 1.0) / 0.15) ** 2) - 0.10 * smoothstep(0.8, 0.4, d)
                if young:       # rays, by the way out from its middle
                    side = unit(cross([a, b, c], [0.31, 0.87, 0.38]))
                    other = cross([a, b, c], side)
                    way = math.atan2(x * side[0] + y * side[1] + z * side[2], x * other[0] + y * other[1] + z * other[2])
                    ray = shades.at(math.cos(way) * 4.0 + spun, math.sin(way) * 4.0 + spun, 3.0)
                    shade += smoothstep(3.4, 0.9, d) * smoothstep(0.35, 0.8, d) * (0.10 + 0.42 * smoothstep(0.50, 0.75, ray))
        for (a, b, c), reach, edge in dents:
            if x * a + y * b + z * c > edge:
                d = math.acos(min(1.0, x * a + y * b + z * c)) * RADIUS / reach
                high += moon_map.bowl(d, 0.08 * reach, 0.015 * reach)
                shade += 0.05 * math.exp(-((d - 1.0) / 0.2) ** 2)
        warm = 0.5 + 0.5 * (1.0 - sea)
        # The map is the game's, and import turns a model about X into it.
        return scale([x, -y, -z], RADIUS + high), (shade, shade * mix(1.0, 0.975, warm), shade * mix(1.02, 0.93, warm))
    faces = icosahedron()
    for _ in range(7):
        faces = divided(faces)
    places, slopes, colours = {}, {}, {}
    keyed = [[tuple(round(c, 7) for c in p) for p in face] for face in faces]
    for face in keyed:
        for key in face:
            if key not in places:
                places[key], colours[key] = ground((key[0], -key[1], -key[2]))
                slopes[key] = [0.0, 0.0, 0.0]
        a, b, c = [places[key] for key in face]
        n = cross(sub(b, a), sub(c, a))
        for key in face:
            slopes[key] = add(slopes[key], n)
    mesh, smooth = Mesh(), {key: unit(n) for key, n in slopes.items()}
    for face in keyed:
        n = cross(sub(face[1], face[0]), sub(face[2], face[0]))
        axis = max(range(3), key=lambda i: abs(n[i]))
        corners = [places[key] for key in face]
        mesh.triangle(*corners, normals=[smooth[key] for key in face], colours=[colours[key] for key in face],
                      uv=[[p[(axis + 1) % 3] / 2.5, p[(axis + 2) % 3] / 2.5] for p in corners])
    mesh.write('moon', (0.45, 0.44, 0.43), 0.0, 0.9)
    path = out_path('scripts', 'map.as')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(moon_map.script())
    report(path)


def prism(mesh, sides, rings, turn=0.0, x=0.0, z=0.0, wide=1.0):
    """Rings of (radius, height) joined into a solid with `sides` sides."""
    def ring(r, y):
        return [[x + wide * r * math.cos(turn + 2 * math.pi * i / sides), y, z + r * math.sin(turn + 2 * math.pi * i / sides)]
                for i in range(sides)]
    for (r0, y0), (r1, y1) in zip(rings, rings[1:]):
        mesh.convex([ring(r0, y0), ring(r1, y1)] + [[ring(r0, y0)[i], ring(r0, y0)[(i + 1) % sides],
                                                    ring(r1, y1)[(i + 1) % sides], ring(r1, y1)[i]] for i in range(sides)])


def strut(mesh, low, high, wide, thick):
    """One length of a leg, from (out, up) to (out, up)."""
    a0, a1, wide = [low[0], low[1], 0.0], [high[0], high[1], 0.0], [0.0, 0.0, wide]
    quad0 = [add(add(a0, wide), thick), sub(add(a0, wide), thick), sub(sub(a0, wide), thick), add(sub(a0, wide), thick)]
    quad1 = [add(p, sub(a1, a0)) for p in quad0]
    mesh.convex([quad0, quad1] + [[quad0[k], quad0[(k + 1) % 4], quad1[(k + 1) % 4], quad1[k]] for k in range(4)])


def make_machine():
    """A lantern on three legs, in the parts it breaks into. The hull is about
    its own middle, 1.3 above the ground, and a leg about its hip, reaching out
    along +X. The eye is not here: it glows, so it is the scene's."""
    mesh = Mesh()
    prism(mesh, 8, [(0.10, 0.50), (0.34, 0.32), (0.46, 0.0), (0.30, -0.32), (0.12, -0.44)], math.pi / 8)
    prism(mesh, 8, [(0.52, 0.05), (0.52, -0.05)], math.pi / 8)
    mesh.write('hull', (0.2, 0.2, 0.22), 0.6, 0.4)
    mesh = Mesh()
    strut(mesh, (0.0, 0.0), (0.40, -0.27), 0.058, [0.0, 0.05, 0.0])
    strut(mesh, (0.40, -0.25), (0.28, -1.05), 0.045, [0.05, 0.0, 0.0])
    mesh.write('leg', (0.2, 0.2, 0.22), 0.6, 0.4)


def make_shield():
    """What a walker holds before it, +Z ahead, taller than the round's path."""
    mesh = Mesh()
    count, reach = 6, 0.80

    def post(i, r):
        a = math.radians(-54.0 + 108.0 * i / count)
        return math.sin(a) * r, math.cos(a) * r - 0.05
    for i in range(count):
        inner, outer = [post(i, reach), post(i + 1, reach)], [post(i, reach + 0.06), post(i + 1, reach + 0.06)]
        top = [2.02 - 0.10 * abs(k - count / 2.0) ** 1.5 for k in (i, i + 1)]
        low = [0.28 + 0.06 * abs(k - count / 2.0) for k in (i, i + 1)]
        a = [[inner[0][0], low[0], inner[0][1]], [inner[1][0], low[1], inner[1][1]],
             [inner[1][0], top[1], inner[1][1]], [inner[0][0], top[0], inner[0][1]]]
        b = [[outer[0][0], low[0], outer[0][1]], [outer[1][0], low[1], outer[1][1]],
             [outer[1][0], top[1], outer[1][1]], [outer[0][0], top[0], outer[0][1]]]
        mesh.convex([a, b] + [[a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]] for k in range(4)])
    mesh.write('shield', (0.1, 0.4, 0.6), 0.2, 0.3)


def make_tick():
    """Lower than a round in orbit: a plate on six legs, its middle 0.34 above
    the ground. A leg is about its hip, reaching out along +X."""
    mesh = Mesh()
    prism(mesh, 7, [(0.08, 0.17), (0.28, 0.11), (0.42, -0.01), (0.34, -0.09), (0.12, -0.13)], math.pi / 14)
    for i in range(3):      # a ridge down its back
        z = 0.20 - 0.20 * i
        mesh.convex(wedge([-0.03, 0.10, z - 0.07], [0.03, 0.10, z + 0.07], 0.24 - 0.03 * i, -0.05))
    mesh.write('tick', (0.2, 0.2, 0.22), 0.6, 0.4)
    mesh = Mesh()
    strut(mesh, (0.0, 0.0), (0.20, 0.13), 0.035, [0.0, 0.028, 0.0])
    strut(mesh, (0.19, 0.13), (0.36, -0.32), 0.026, [0.028, 0.0, 0.0])
    mesh.write('tick_leg', (0.2, 0.2, 0.22), 0.6, 0.4)


def wedge(low, high, top, back):
    """The faces of a fin: a base from @low to @high, and an edge @top high, set
    @back behind its middle."""
    (x0, y, z0), (x1, _, z1) = low, high
    base = [[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]]
    middle, z = (x0 + x1) / 2.0, (z0 + z1) / 2.0 + back
    edge = [[middle, top, z - 0.02], [middle, top, z + 0.02]]
    return [base, [base[0], base[1], edge[0]], [base[2], base[3], edge[1]], [base[1], base[2], edge[1], edge[0]],
            [base[3], base[0], edge[0], edge[1]]]


def make_scythe():
    """A mast on three legs, its middle 1.2 above the ground, and the blade it
    sweeps at the knee: a crescent about the mast, +Z ahead."""
    mesh = Mesh()
    prism(mesh, 6, [(0.05, 0.62), (0.15, 0.46), (0.21, 0.10), (0.10, -0.36), (0.19, -0.56), (0.19, -0.80), (0.08, -0.92)])
    prism(mesh, 6, [(0.27, 0.13), (0.27, 0.07)])
    mesh.write('scythe', (0.2, 0.2, 0.22), 0.6, 0.4)
    mesh, count = Mesh(), 10

    def across(i):
        a = math.radians(-78.0 + 156.0 * i / count)
        wide = 0.03 + 0.26 * math.cos(a) ** 0.8 if abs(a) < 1.55 else 0.03
        return [[math.sin(a) * r, y, math.cos(a) * r] for r, y in ((0.90 - wide, 0.022), (0.90, 0.0), (0.90 - wide, -0.022))]
    for i in range(count):
        a, b = across(i), across(i + 1)
        mesh.convex([a, b] + [[a[k], a[(k + 1) % 3], b[(k + 1) % 3], b[k]] for k in range(3)])
    mesh.write('blade', (0.5, 0.2, 0.8), 0.3, 0.3)


def make_magpie():
    """A bird of a thing on two of a lantern's legs, its middle 1.12 above the
    ground, +Z ahead: a beak, a back to lay rounds on and a tail."""
    mesh, sides = Mesh(), 7
    rings = [(0.06, -0.46, 0.06), (0.20, -0.24, 0.02), (0.27, 0.02, 0.0), (0.20, 0.24, 0.05), (0.13, 0.36, 0.09), (0.015, 0.68, 0.0)]

    def ring(r, z, y):
        return [[r * 0.85 * math.cos(math.pi / 2 + 2 * math.pi * i / sides), y + r * math.sin(math.pi / 2 + 2 * math.pi * i / sides), z]
                for i in range(sides)]
    for p, q in zip(rings, rings[1:]):
        a, b = ring(*p), ring(*q)
        mesh.convex([a, b] + [[a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]] for k in range(sides)])
    for side in (-1.0, 0.0, 1.0):
        root = [[side * 0.05 - 0.04, 0.05, -0.38], [side * 0.05 + 0.04, 0.05, -0.38]]
        tip = [[side * 0.24 + 0.05, 0.20 - 0.05 * abs(side), -0.98 + 0.10 * abs(side)], [side * 0.24 - 0.05, 0.20 - 0.05 * abs(side), -0.98 + 0.10 * abs(side)]]
        top = root + tip
        low = [sub(p, [0.0, 0.02, 0.0]) for p in top]
        mesh.convex([top, low] + [[top[k], top[(k + 1) % 4], low[(k + 1) % 4], low[k]] for k in range(4)])
    mesh.write('magpie', (0.2, 0.2, 0.22), 0.6, 0.4)


def limb(mesh, a, b, ra, rb, sides=7):
    """One length of an arm or a leg, from @a to @b, thinner or thicker at its end."""
    along = unit(sub(b, a))
    side = unit(cross(along, [1.0, 0.0, 0.0] if abs(along[0]) < 0.8 else [0.0, 1.0, 0.0]))
    other = cross(along, side)

    def ring(p, r):
        return [add(p, add(scale(side, r * math.cos(2 * math.pi * i / sides)), scale(other, r * math.sin(2 * math.pi * i / sides))))
                for i in range(sides)]
    low, high = ring(a, ra), ring(b, rb)
    mesh.convex([low, high] + [[low[k], low[(k + 1) % sides], high[(k + 1) % sides], high[k]] for k in range(sides)])


def box(mesh, low, high, bevel=0.0):
    """From one corner to the other, its top drawn in by @bevel."""
    (x0, y0, z0), (x1, y1, z1), e = low, high, bevel
    a = [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]]
    b = [[x0 + e, y1, z0 + e], [x1 - e, y1, z0 + e], [x1 - e, y1, z1 - e], [x0 + e, y1, z1 - e]]
    mesh.convex([a, b] + [[a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]] for k in range(4)])


def make_figure():
    """Somebody in a suit, for a deathmatch, in the parts figures.as poses and that
    come apart: the trunk about the hip, the head about the neck, 0.66 above it,
    each arm about its shoulder and reaching ahead, and a leg in two lengths of
    0.43, each hanging from its joint. +Z is ahead and +X is their left."""
    suit = ((0.6, 0.6, 0.62), 0.0, 0.75)
    mesh = Mesh()
    prism(mesh, 8, [(0.12, -0.10), (0.17, -0.02), (0.16, 0.12)], math.pi / 8, wide=1.15)
    prism(mesh, 8, [(0.15, 0.10), (0.18, 0.28), (0.20, 0.48), (0.12, 0.62)], math.pi / 8, wide=1.35)
    prism(mesh, 10, [(0.145, 0.60), (0.145, 0.66)])
    box(mesh, [-0.20, 0.14, -0.36], [0.20, 0.58, -0.12], 0.03)          # what they breathe
    box(mesh, [-0.10, 0.22, 0.13], [0.10, 0.38, 0.23], 0.02)
    for side in (-1.0, 1.0):
        limb(mesh, [side * 0.17, 0.52, 0.0], [side * 0.27, 0.51, 0.0], 0.10, 0.09)
    mesh.write('suit', *suit)
    mesh = Mesh()
    for face in divided(icosahedron()):
        mesh.triangle(*[add(scale(p, 0.165), [0.0, 0.13, 0.0]) for p in face])
    mesh.write('helmet', *suit)
    mesh = Mesh()
    limb(mesh, [0.0, 0.0, 0.0], [-0.05, -0.17, 0.17], 0.080, 0.062)
    limb(mesh, [-0.05, -0.17, 0.15], [0.10, -0.10, 0.40], 0.062, 0.050)
    limb(mesh, [0.09, -0.12, 0.40], [0.12, -0.05, 0.46], 0.055, 0.045)
    mesh.write('arm_aim', *suit)
    mesh = Mesh()
    limb(mesh, [0.0, 0.0, 0.0], [0.03, -0.06, 0.26], 0.080, 0.060)
    limb(mesh, [0.03, -0.06, 0.24], [0.0, 0.0, 0.48], 0.060, 0.048)
    limb(mesh, [0.0, -0.045, 0.53], [0.0, 0.045, 0.53], 0.060, 0.060, 6)
    for i in range(4):                                                  # fingers, wide
        a = math.radians(-36.0 + 24.0 * i)
        limb(mesh, [0.045 * math.sin(a), 0.045 * math.cos(a), 0.55], [0.13 * math.sin(a), 0.13 * math.cos(a), 0.62], 0.017, 0.012, 5)
    limb(mesh, [-0.03, -0.03, 0.54], [-0.11, -0.05, 0.60], 0.018, 0.012, 5)
    mesh.write('arm_hand', *suit)
    mesh = Mesh()
    limb(mesh, [0.12, -0.03, 0.30], [0.12, -0.03, 1.00], 0.030, 0.026, 8)
    limb(mesh, [0.12, -0.03, 0.95], [0.12, -0.03, 1.03], 0.042, 0.038, 8)
    limb(mesh, [0.12, -0.03, 0.50], [0.12, -0.03, 0.64], 0.095, 0.095, 12)
    limb(mesh, [0.12, -0.03, 0.12], [0.12, -0.03, 0.34], 0.034, 0.050, 6)
    mesh.write('figure_gun', (0.1, 0.1, 0.12), 0.6, 0.4)
    mesh = Mesh()
    limb(mesh, [0.0, 0.03, 0.0], [0.0, -0.43, 0.0], 0.105, 0.075)
    mesh.write('thigh', *suit)
    mesh = Mesh()
    limb(mesh, [0.0, 0.05, 0.01], [0.0, -0.05, 0.01], 0.085, 0.080)     # the knee
    limb(mesh, [0.0, -0.02, 0.0], [0.0, -0.36, 0.0], 0.075, 0.066)
    box(mesh, [-0.075, -0.43, -0.10], [0.075, -0.31, 0.17], 0.025)
    mesh.write('shin', *suit)


def make_beacon():
    mesh = Mesh()
    prism(mesh, 6, [(1.15, -0.6), (1.0, 0.5), (0.80, 0.7), (0.42, 13.0), (0.62, 13.3), (0.62, 13.8), (0.2, 14.0)])
    mesh.write('beacon', (0.3, 0.3, 0.33), 0.2, 0.6)


def make_monolith():
    """A slab that turns rounds, its two faces along Z, and what is cut into them,
    which glows and so is a model of its own."""
    wide, thick, tall = (moon_map.tuning('STONE_' + n) for n in ('WIDE', 'THICK', 'TALL'))
    w, t, edge = wide / 2.0, thick / 2.0, 0.07
    mesh = Mesh()

    def ring(x, z, y):
        return [[x, y, z - edge], [x - edge, y, z], [-x + edge, y, z], [-x, y, z - edge],
                [-x, y, -z + edge], [-x + edge, y, -z], [x - edge, y, -z], [x, y, -z + edge]]
    rings = [ring(w + 0.25, t + 0.25, -1.0), ring(w + 0.16, t + 0.16, 0.10), ring(w, t, 0.26), ring(w, t, tall - 0.08), ring(w - 0.08, t - 0.08, tall)]
    for a, b in zip(rings, rings[1:]):
        mesh.convex([a, b] + [[a[k], a[(k + 1) % 8], b[(k + 1) % 8], b[k]] for k in range(8)])
    mesh.write('monolith', (0.05, 0.05, 0.06), 0.0, 0.25)
    # The moon, a way round it, and a round on its way.
    mesh, middle, out = Mesh(), 5.4, t + 0.004

    def stroke(a, b, side, half=0.030):
        along = unit([b[0] - a[0], b[1] - a[1], 0.0])
        off = [-along[1] * half, along[0] * half]
        corners = [[p[0] + s * off[0], p[1] + s * off[1], side * out] for p, s in ((a, 1), (a, -1), (b, -1), (b, 1))]
        n = cross(sub(corners[1], corners[0]), sub(corners[2], corners[0]))
        mesh.quad(*(corners if n[2] * side > 0.0 else corners[::-1]))
    for side in (1.0, -1.0):
        def ringed(x, y, r, half, first=0, last=40):
            arc = [(x + r * math.sin(2 * math.pi * i / 40), y + r * math.cos(2 * math.pi * i / 40)) for i in range(first, last + 1)]
            for a, b in zip(arc, arc[1:]):
                stroke(a, b, side, half)
        ringed(0.0, middle, 0.20, 0.20)
        ringed(0.0, middle, 1.25, 0.030, 7, 40)
        ringed(1.25 * math.sin(0.55), middle + 1.25 * math.cos(0.55), 0.055, 0.055)
    mesh.write('carving', (1.0, 0.7, 0.3), 0.0, 1.0)


def make_gun():
    """A barrel, its muzzle to +Z, which import turns to -Z, and the drum of
    twelve it goes through, which turns. The rounds in the drum are the scene's,
    since they glow."""
    mesh = Mesh()

    def tube(sides, rings, wide=1.0, y=0.0):
        """Rings of (radius, z), widest first or last as they come."""
        def ring(r, z):
            return [[wide * r * math.cos(2 * math.pi * (i + 0.5) / sides), y + r * math.sin(2 * math.pi * (i + 0.5) / sides), z]
                    for i in range(sides)]
        for (r0, z0), (r1, z1) in zip(rings, rings[1:]):
            a, b = ring(r0, z0), ring(r1, z1)
            mesh.convex([a, b] + [[a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]] for k in range(sides)])
    tube(8, [(0.016, 0.02), (0.016, 0.30)])
    tube(8, [(0.024, 0.29), (0.026, 0.31), (0.022, 0.36)])
    tube(8, [(0.020, -0.20), (0.030, -0.14), (0.026, -0.02)], 0.7)
    mesh.write('gun', (0.15, 0.15, 0.17), 0.8, 0.35)
    mesh = Mesh()
    tube(12, [(0.066, -0.020), (0.078, -0.012), (0.078, 0.030), (0.060, 0.042)])
    # Teeth between the chambers, or nothing shows that it turns.
    for i in range(12):
        a = 2.0 * math.pi * (i + 0.5) / 12.0
        c, s = math.cos(a), math.sin(a)
        ends = [[[c * r - s * w, s * r + c * w, z] for r, w in ((0.074, -0.007), (0.087, -0.004), (0.087, 0.004), (0.074, 0.007))]
                for z in (-0.010, 0.028)]
        mesh.convex(ends + [[ends[0][k], ends[0][(k + 1) % 4], ends[1][(k + 1) % 4], ends[1][k]] for k in range(4)])
    mesh.write('drum', (0.15, 0.15, 0.17), 0.8, 0.35)


def make_rock():
    noise, mesh = Noise(11), Mesh()
    for face in divided(icosahedron()):
        mesh.triangle(*[scale(p, 0.55 + 0.6 * noise.fbm(p[0] * 1.7 + 5, p[1] * 1.7 + 5, p[2] * 1.7 + 5, 3)) for p in face])
    mesh.write('rock', (0.42, 0.41, 0.40), 0.0, 0.9)


def make_star():
    """Seen a pixel or two wide, hundreds at a time."""
    mesh = Mesh()
    for face in icosahedron():
        mesh.triangle(*face)
    mesh.write('star', (1.0, 1.0, 1.0), 0.0, 1.0)


def make_models():
    make_star()
    make_machine()
    make_shield()
    make_tick()
    make_scythe()
    make_magpie()
    make_figure()
    make_beacon()
    make_monolith()
    make_gun()
    make_rock()


def write_png(name, size, channels, pixels):
    path = out_path('textures', name + '.png')
    with open(path, 'wb') as f:
        f.write(png(*size, channels, pixels))
    report(path)


# The six sizes an icon is shown at, which are the ones Orbitus writes into a game.
ICON_SIZES = (16, 24, 32, 48, 64, 256)


def icon_at(size, x, y):
    """The icon's colour at a place from -1 to 1, +Y up: red, green, blue, in linear
    light, and how much of the tile is there. A round has gone nearly all the way round
    the moon, and is about to be back. @size thickens what a small one would lose."""
    corner, edge = 0.44, 0.98
    px, py = max(0.0, abs(x) - (edge - corner)), max(0.0, abs(y) - (edge - corner))
    if math.hypot(px, py) > corner:
        return 0.0, 0.0, 0.0, 0.0
    r, a = math.hypot(x, y), math.atan2(x, y) % (2.0 * math.pi)     # clockwise from the top
    low = clamp(0.5 - 0.5 * y)
    colour = [mix(0.010, 0.003, low), mix(0.012, 0.004, low), mix(0.030, 0.011, low)]
    moon, orbit = 0.45, 0.755
    if r < moon:
        # Lit from the upper left, with a crater or two where there is room for them.
        z = math.sqrt(moon * moon - r * r) / moon
        nx, ny = x / moon, y / moon
        for cx, cy, wide in ((-0.30, 0.22, 0.30), (0.28, 0.42, 0.17), (0.12, -0.34, 0.23)) if size >= 32 else ():
            dx, dy = nx - cx, ny - cy
            d = math.hypot(dx, dy) / wide
            if d < 1.0:
                nx, ny = nx - 0.55 * dx / wide * (1.0 - d * d), ny - 0.55 * dy / wide * (1.0 - d * d)
        light = 0.035 + 0.95 * max(0.0, (-0.56 * nx + 0.60 * ny + 0.57 * z)) ** 1.15
        colour = [0.80 * light, 0.70 * light, 0.58 * light]
    # Where it has been: from just past the top right, all the way round, wider and
    # brighter toward the round itself.
    start, end = math.radians(62.0), math.radians(386.0)
    gone = (a - start) % (2.0 * math.pi) / (end - start)
    thin = max(0.012, 0.9 / size)
    if gone < 1.0 and abs(r - orbit) < mix(thin, max(0.085, 1.7 / size), gone ** 1.6):
        glow = mix(0.10, 1.0, gone ** 1.3)
        colour = [1.0 * glow, 0.36 * glow, 0.035 * glow]
    hx, hy = orbit * math.sin(end), orbit * math.cos(end)
    ball = math.hypot(x - hx, y - hy)
    if ball < max(0.165, 2.6 / size):
        colour = [1.0, 0.72, 0.30]
    return colour[0], colour[1], colour[2], 1.0


def png(width, height, channels, pixels):
    def chunk(kind, data):
        body = kind + data
        return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body))

    stride = width * channels
    raw = b''.join(b'\0' + bytes(pixels[y * stride:(y + 1) * stride]) for y in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, {3: 2, 4: 6}[channels], 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def make_icon():
    """The game's icon, which the export puts on its window and into its executable. Each
    size is drawn for itself, and none reduced from another."""
    pictures = []
    for size in ICON_SIZES:
        over = 4 if size > 64 else 8
        pixels = bytearray()
        for row in range(size):
            for column in range(size):
                total = [0.0] * 4
                for i in range(over * over):
                    at = icon_at(size, ((column + (i % over + 0.5) / over) / size) * 2.0 - 1.0, 1.0 - ((row + (i // over + 0.5) / over) / size) * 2.0)
                    for k in range(4):
                        total[k] += at[k]
                there = total[3] or 1.0
                linear = [clamp(c / there) for c in total[:3]]
                pixels += bytes(int(255.0 * (12.92 * c if c < 0.0031308 else 1.055 * c ** (1.0 / 2.4) - 0.055) + 0.5) for c in linear)
                pixels.append(int(255.0 * total[3] / (over * over) + 0.5))
        pictures.append(png(size, size, 4, pixels))
    path, at = out_path('icon.ico'), 6 + 16 * len(pictures)
    with open(path, 'wb') as f:
        f.write(struct.pack('<HHH', 0, 1, len(pictures)))
        for size, picture in zip(ICON_SIZES, pictures):
            f.write(struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(picture), at))
            at += len(picture)
        f.write(b''.join(pictures))
    report(path)


def make_mask(name, width, height, covered):
    """A white image whose opacity is `covered` at each pixel's place, both from
    -1 to 1 with +Y up. The sprite's tint is its colour."""
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            a = covered((x + 0.5) / width * 2.0 - 1.0, 1.0 - (y + 0.5) / height * 2.0)
            pixels += bytes((255, 255, 255, int(clamp(a) * 255)))
    write_png(name, (width, height), 4, pixels)


def make_textures():
    make_mask('glow', 128, 128, lambda x, y: clamp(1.0 - math.hypot(x, y)) ** 3.0)
    make_mask('dot', 64, 64, lambda x, y: smoothstep(0.85, 0.65, math.hypot(x, y)))
    # An arrowhead pointing up, for a round that is coming.
    make_mask('mark', 64, 64, lambda x, y: smoothstep(0.10, 0.0, abs(x) * 1.1 + y - 0.75) *
              smoothstep(-0.10, 0.0, abs(x) * 1.1 + y - 0.15))
    # The same with a bar under it, for one to jump.
    make_mask('mark_low', 64, 64, lambda x, y: max(
        smoothstep(0.10, 0.0, abs(x) * 1.1 + y - 0.85) * smoothstep(-0.10, 0.0, abs(x) * 1.1 + y - 0.35),
        smoothstep(0.80, 0.72, abs(x)) * smoothstep(0.17, 0.11, abs(y + 0.62))))

    # Four ticks round the middle, for a shot of yours that landed.
    make_mask('hit', 64, 64, lambda x, y: smoothstep(0.10, 0.04, abs(abs(x) - abs(y))) *
              smoothstep(0.34, 0.42, math.hypot(x, y)) * smoothstep(0.98, 0.90, math.hypot(x, y)))
    # What comes out of the muzzle: a star of uneven points about a hot middle.

    def star(x, y):
        a, r = math.atan2(y, x), math.hypot(x, y)
        reach = 0.34 + 0.26 * abs(math.cos(2.5 * a)) ** 3 + 0.36 * abs(math.cos(1.5 * a + 0.7)) ** 7
        return clamp(1.0 - r / reach) ** 0.8 + 0.6 * clamp(1.0 - r) ** 4.0
    make_mask('flash', 128, 128, star)

    # The planet: bands, bent by a slow noise that meets itself round the back.
    wide, high, planet = 512, 256, bytearray()
    swirl = Noise(23)
    bands = ((0.86, 0.60, 0.42), (0.62, 0.36, 0.30), (0.93, 0.78, 0.60), (0.45, 0.30, 0.34))
    for y in range(high):
        for x in range(wide):
            a = 2.0 * math.pi * x / wide
            bend = swirl.fbm(math.cos(a) * 2.0 + 7.0, y / high * 9.0, math.sin(a) * 2.0 + 7.0, 4)
            t = (y / high * 11.0 + 2.2 * bend) % 4.0
            low, high_ = bands[int(t)], bands[(int(t) + 1) % 4]
            planet += bytes(int(255 * mix(p, q, smoothstep(0.2, 0.8, t % 1.0))) for p, q in zip(low, high_))
    write_png('planet_albedo', (wide, high), 3, planet)


def make_dust():
    """The ground from near: a tile of 2.5 m of fine dust, with grains, pits and
    pebbles in it. A height, and from it the normal map and the colour."""
    size, cells = 1024, 5
    noise, rng = Noise(3, period=cells), random.Random(33)
    coarse = 4          # what is broad is worked out for every fourth pixel, and is smooth between
    n = size // coarse
    broad = [noise.fbm(x * cells / n, y * cells / n, 0.5, 4) for y in range(n) for x in range(n)]
    grain = [rng.random() for _ in range(size * size)]
    field = [0.0] * (size * size)
    for y in range(size):
        v, fy = y // coarse, (y % coarse) / coarse
        row, below = v * n, ((v + 1) % n) * n
        up, down = ((y - 1) % size) * size, ((y + 1) % size) * size
        for x in range(size):
            u, fx = x // coarse, (x % coarse) / coarse
            w = (u + 1) % n
            here = y * size + x
            left, right = y * size + (x - 1) % size, y * size + (x + 1) % size
            field[here] = (0.55 * mix(mix(broad[row + u], broad[row + w], fx), mix(broad[below + u], broad[below + w], fx), fy) +
                           0.040 * (grain[here] * 2.0 + grain[left] + grain[right] + grain[up + x] + grain[down + x]) / 6.0)
    # Pits go down with a lip round them, and pebbles stand up.
    for i in range(700):
        reach, pebble = 2.0 + 15.0 * rng.random() ** 6.0, i % 3 == 0
        if pebble:
            reach = 2.0 + 6.0 * rng.random() ** 3.0
        cx, cy, far = rng.uniform(0, size), rng.uniform(0, size), int(reach * 1.4) + 1
        for y in range(int(cy) - far, int(cy) + far + 1):
            for x in range(int(cx) - far, int(cx) + far + 1):
                d = math.hypot(x + 0.5 - cx, y + 0.5 - cy) / reach
                if d < 1.4:
                    field[(y % size) * size + x % size] += reach * (
                        0.006 * math.sqrt(max(0.0, 1.0 - d * d)) if pebble else moon_map.bowl(d, 0.0042, 0.0014))
    normal, albedo = bytearray(), bytearray()
    for y in range(size):
        up, here, down = ((y - 1) % size) * size, y * size, ((y + 1) % size) * size
        for x in range(size):
            dx = field[here + (x + 1) % size] - field[here + (x - 1) % size]
            dy = field[down + x] - field[up + x]
            a, b = -dx * 14.0, -dy * 14.0
            long = 127.5 / math.sqrt(a * a + b * b + 1.0)
            normal += bytes((int(a * long + 127.5), int(b * long + 127.5), int(long + 127.5)))
            v = clamp(0.80 + 0.55 * (field[here + x] - 0.30) + 0.10 * (grain[here + x] - 0.5)) * 255.0
            albedo += bytes((int(v), int(v * 0.985), int(v * 0.955)))
    write_png('dust_normal', (size, size), 3, normal)
    write_png('dust_albedo', (size, size), 3, albedo)


def write_hdr(name, width, height, pixels):
    """Radiance RGBE, uncompressed scanlines."""
    path = out_path('sky', name + '.hdr')
    with open(path, 'wb') as f:
        f.write(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n' % (height, width))
        for i in range(0, len(pixels), 3):
            m = max(pixels[i:i + 3])
            if m < 1e-32:
                f.write(b'\0\0\0\0')
                continue
            fraction, exponent = math.frexp(m)
            s = fraction * 256.0 / m
            f.write(bytes((int(pixels[i] * s), int(pixels[i + 1] * s), int(pixels[i + 2] * s), exponent + 128)))
    report(path)


def make_sky():
    """Deep space: a cold haze and a thin nebula. Dim on purpose, since it is
    all that lights the night side. The stars are the scene's: a pixel of this is
    a third of a degree, which drew each one as a blob."""
    width, height = 1024, 512
    noise = Noise(17)
    pixels = []
    for y in range(height):
        elevation = (0.5 - (y + 0.5) / height) * math.pi
        for x in range(width):
            azimuth = ((x + 0.5) / width - 0.5) * 2.0 * math.pi
            d = [math.cos(elevation) * math.cos(azimuth), math.sin(elevation), math.cos(elevation) * math.sin(azimuth)]
            p = [c * 1.6 + 9.0 for c in d]
            warp = noise.fbm(p[0] + 3.0, p[1], p[2], 3) * 1.8
            cloud = smoothstep(0.50, 0.78, noise.fbm(p[0] + warp, p[1] - warp, p[2] + warp, 5))
            ember = smoothstep(0.54, 0.80, noise.fbm(p[0] * 1.4 - warp, p[1] * 1.4 + 4.0, p[2] * 1.4 + warp, 5))
            base = 0.6 + 0.4 * clamp(d[1] * 0.5 + 0.5)
            pixels += [0.0045 * base + 0.018 * cloud + 0.060 * ember,
                       0.0065 * base + 0.034 * cloud + 0.018 * ember,
                       0.0130 * base + 0.070 * cloud + 0.020 * ember]
    write_hdr('night', width, height, pixels)


RATE = 32000


def write_wav(name, samples, peak=0.8, fade=0.01):
    """Normalised to `peak`, its last `fade` seconds taken to silence so a
    one-shot never ends in a click."""
    loudest = max(abs(s) for s in samples) or 1.0
    tail = max(1, int(RATE * fade))
    count = len(samples)
    path = out_path('audio', name + '.wav')
    with wave.open(path, 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(b''.join(struct.pack('<h', int(s * peak / loudest * min(1.0, (count - i) / tail) * 32767.0))
                               for i, s in enumerate(samples)))
    report(path)


def tone(seconds, partials, attack=0.002):
    """Partials of (hertz, loudness, decay in seconds)."""
    out = []
    for i in range(int(RATE * seconds)):
        t = i / RATE
        out.append(min(1.0, t / attack) * sum(a * math.exp(-t / d) * math.sin(2.0 * math.pi * f * t)
                                              for f, a, d in partials))
    return out


def noise_burst(seconds, seed, low, high, envelope):
    """White noise between two one-pole filters whose cutoffs are functions of
    the time, shaped by `envelope`."""
    rng = random.Random(seed)
    slow = fast = 0.0
    out = []
    for i in range(int(RATE * seconds)):
        t = i / RATE
        white = rng.uniform(-1.0, 1.0)
        fast += (1.0 - math.exp(-2.0 * math.pi * high(t) / RATE)) * (white - fast)
        slow += (1.0 - math.exp(-2.0 * math.pi * low(t) / RATE)) * (fast - slow)
        out.append((fast - slow) * envelope(t))
    return out


def layered(*parts):
    return [sum(p[i] for p in parts if i < len(p)) for i in range(max(len(p) for p in parts))]


def make_audio():
    def falling(start, end, rate):
        return lambda t: start * math.exp(-t * rate) + end
    # The gun: a crack, a body under it, and the ring of the drum.
    write_wav('fire', layered(noise_burst(0.5, 1, lambda t: 200.0, falling(9000.0, 500.0, 16.0), lambda t: 1.5 * math.exp(-t * 17.0)),
                              tone(0.5, ((92.0, 1.3, 0.06), (184.0, 0.6, 0.04), (1318.0, 0.16, 0.16), (1975.0, 0.10, 0.12)), 0.001)),
              peak=0.8)
    write_wav('land', layered(tone(0.4, ((120.0, 1.0, 0.07), (77.0, 0.8, 0.09)), 0.001),
                              noise_burst(0.4, 3, lambda t: 200.0, falling(3000.0, 300.0, 12.0), lambda t: math.exp(-t * 16.0))), peak=0.6)
    write_wav('grasp', noise_burst(0.22, 4, lambda t: 500.0, falling(3500.0, 700.0, 9.0),
                                   lambda t: min(1.0, t / 0.03) * math.exp(-t * 15.0)), peak=0.35)
    write_wav('caught', layered(tone(0.9, ((659.3, 1.0, 0.24), (988.0, 0.6, 0.20), (1318.5, 0.5, 0.15), (2637.0, 0.15, 0.05)), 0.001),
                                tone(0.2, ((150.0, 1.2, 0.04),), 0.001)), peak=0.7)
    write_wav('stopped', layered(tone(0.7, ((523.0, 1.0, 0.16), (811.0, 0.8, 0.12), (1391.0, 0.6, 0.09), (2210.0, 0.4, 0.05)), 0.001),
                                 noise_burst(0.7, 7, lambda t: 1500.0, falling(8000.0, 2000.0, 20.0), lambda t: 0.8 * math.exp(-t * 40.0))),
              peak=0.6)
    write_wav('empty', tone(0.12, ((1900.0, 1.0, 0.012), (640.0, 0.7, 0.02)), 0.001), peak=0.35)
    write_wav('struck', layered(tone(0.8, ((66.0, 1.5, 0.18), (99.0, 0.6, 0.10)), 0.001),
                                noise_burst(0.8, 5, lambda t: 900.0, falling(6000.0, 700.0, 4.0), lambda t: 0.8 * math.exp(-t * 7.0))),
              peak=0.85, fade=0.05)
    rng = random.Random(8)
    shards = [(rng.uniform(900.0, 4200.0), rng.uniform(0.2, 1.0), rng.uniform(0.04, 0.25)) for _ in range(12)]
    write_wav('broke', layered(tone(1.2, ((58.0, 2.4, 0.22), (87.0, 1.2, 0.15)), 0.001), tone(1.2, shards, 0.001),
                               noise_burst(1.2, 6, lambda t: 100.0, falling(7000.0, 250.0, 4.0), lambda t: 2.0 * math.exp(-t * 5.0))),
              peak=0.85, fade=0.08)

    # A machine about to fire: a whine that climbs for as long as the warning lasts.
    out, turn = [], 0.0
    for i in range(int(RATE * 0.9)):
        t = i / RATE
        turn += 2.0 * math.pi * (240.0 + 900.0 * (t / 0.9) ** 2) / RATE
        out.append((0.15 + 0.85 * t / 0.9) * (math.sin(turn) + 0.35 * math.sin(2.0 * turn) + 0.2 * math.sin(3.0 * turn)))
    write_wav('charging', out, peak=0.5, fade=0.02)

    # A round's voice, which goes round and round: whole cycles only, so its ends
    # meet. Once as it is and once dull, as what is behind your head sounds: a
    # script says how much of each. The partials they share are in step.
    def voice(partials):
        return [sum(a * math.sin(2.0 * math.pi * f * t + 0.6 * math.sin(2.0 * math.pi * 31 * t)) for f, a in partials)
                for t in (i / RATE for i in range(RATE))]
    # Both are as loud, by their mean square, or behind would sound nearer.
    write_wav('hum', voice(((196, 0.70), (294, 0.65), (392, 0.55), (590, 0.55), (1180, 0.50), (1770, 0.38), (2360, 0.28), (3540, 0.15))),
              peak=0.6, fade=1.0 / RATE)
    write_wav('hum_behind', voice(((196, 1.0), (294, 0.7), (392, 0.25))), peak=0.37, fade=1.0 / RATE)

    # A part of a machine coming down: plate struck, and the dust under it.
    write_wav('fall', layered(tone(0.45, ((311.0, 1.0, 0.07), (508.0, 0.7, 0.09), (877.0, 0.5, 0.06), (1493.0, 0.35, 0.04), (104.0, 0.9, 0.05)), 0.001),
                              noise_burst(0.45, 9, lambda t: 300.0, falling(5000.0, 400.0, 18.0), lambda t: 0.7 * math.exp(-t * 22.0))), peak=0.6)
    # A foot in dust.
    write_wav('step', layered(noise_burst(0.16, 10, lambda t: 180.0, falling(2600.0, 500.0, 22.0),
                                          lambda t: min(1.0, t / 0.006) * math.exp(-t * 30.0)),
                              tone(0.16, ((82.0, 0.35, 0.03),), 0.002)), peak=0.5)

    # A tick's feet, a second of them that goes round: light, dry and uneven.
    steps, rng = [0.0] * RATE, random.Random(14)
    for i in range(18):
        start, high, loud = int(RATE * (i + rng.uniform(-0.18, 0.18)) / 18.0) % RATE, rng.uniform(1500.0, 3100.0), rng.uniform(0.55, 1.0)
        for k in range(int(RATE * 0.035)):
            t = k / RATE
            steps[(start + k) % RATE] += loud * min(1.0, t / 0.0008) * math.exp(-t * 190.0) * (
                math.sin(2.0 * math.pi * high * t) + 0.6 * rng.uniform(-1.0, 1.0) + 0.5 * math.sin(2.0 * math.pi * 240.0 * t))
    write_wav('skitter', steps, peak=0.85, fade=1.0 / RATE)
    # A magpie with something of yours: two notes, the wrong way round.
    cry = [0.0] * int(RATE * 0.5)
    for start, high, low in ((0.0, 1480.0, 1100.0), (0.16, 1100.0, 660.0)):
        turn = 0.0
        for k in range(int(RATE * 0.22)):
            t = k / RATE
            turn += 2.0 * math.pi * mix(high, low, min(1.0, t / 0.12)) / RATE
            cry[int(RATE * start) + k] += min(1.0, t / 0.004) * math.exp(-t * 14.0) * (math.sin(turn) + 0.45 * math.sin(2.0 * turn) + 0.3 * math.sin(3.0 * turn))
    write_wav('taken', cry, peak=0.6)

    def chord(seconds, notes, spacing):
        return layered(*[[0.0] * int(RATE * spacing * i) + tone(seconds - spacing * i, ((f, 1.0, 1.1), (f * 2, 0.35, 0.6), (f * 3, 0.12, 0.3)), 0.01)
                         for i, f in enumerate(notes)])
    write_wav('wave', chord(1.8, (146.8, 220.0, 293.7), 0.10), peak=0.5, fade=0.3)
    write_wav('still', chord(2.4, (220.0, 277.2, 329.6, 440.0), 0.11), peak=0.5, fade=0.4)
    write_wav('lost', chord(3.2, (220.0, 207.7, 174.6, 130.8), 0.30), peak=0.6, fade=0.4)


STAGES = {'models': make_models, 'moon': make_moon, 'textures': make_textures, 'dust': make_dust, 'sky': make_sky, 'audio': make_audio,
          'icon': make_icon}


def run(name):
    STAGES[name]()


def main(argv):
    names = argv or list(STAGES)
    for name in names:
        if name not in STAGES:
            print('unknown stage %r; there are %s' % (name, ', '.join(STAGES)))
            return 1
    # No stage reads what another writes, so each has a process of its own.
    with ProcessPoolExecutor(len(names)) as pool:
        list(pool.map(run, names))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

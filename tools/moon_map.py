"""Where everything on the moon is, for whatever has to agree about it.

make_assets.py shapes the ground by it and writes the craters into
assets/scripts/map.as, where the rules read them; make_scene.py stands the
monoliths and the beacons by it; play.py knows from it where to walk.
Up is -Y, as in the game, and a place is a unit vector out of the middle.
"""
import math
import os
import random
import re

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'scripts')


def tuning(name):
    with open(os.path.join(SCRIPTS, 'tuning.as'), encoding='utf-8') as f:
        return float(re.search(r'\b%s = ([\d.]+)f?;' % name, f.read()).group(1))


RADIUS = tuning('RADIUS')
RIM = tuning('RIM')
RIM_ENDS = tuning('RIM_ENDS')
START, AHEAD = [0.0, -1.0, 0.0], [0.0, 0.0, 1.0]
STONES, BEACONS, CRATERS, DENTS = 10, 8, 34, 170


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def unit(v):
    long = math.sqrt(dot(v, v)) or 1.0
    return [c / long for c in v]


def walk(a, b):
    return math.atan2(math.sqrt(max(0.0, dot(cross(a, b), cross(a, b)))), dot(a, b)) * RADIUS


def turned(axis, angle, v):
    c, s, across = math.cos(angle), math.sin(angle), cross(axis, v)
    along = dot(axis, v) * (1.0 - c)
    return [v[i] * c + across[i] * s + axis[i] * along for i in range(3)]


def from_start(degrees, metres):
    """The place that many degrees to the right of ahead, and that far."""
    a = math.radians(degrees)
    right = cross(AHEAD, START)
    way = [AHEAD[i] * math.cos(a) + right[i] * math.sin(a) for i in range(3)]
    return unit([START[i] * math.cos(metres / RADIUS) + way[i] * math.sin(metres / RADIUS) for i in range(3)])


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def bowl(d, depth, rim=RIM):
    """How high the ground is @d of a crater's reach from its middle: a flat
    floor, a wall, a rim, and a slope down to the ball. moon.as has the same."""
    if d < 1.0:
        return (depth + rim) * smoothstep((d - 0.25) / 0.75) - depth
    return rim * (1.0 - smoothstep((d - 1.0) / (RIM_ENDS - 1.0)))


def _spread(rng, count, taken, room, ok, tries=400):
    """@count places, each as far as may be from the last ones and from @taken."""
    found = []
    for _ in range(count):
        best, far = None, room
        for _ in range(tries):
            p = unit([rng.gauss(0.0, 1.0) for _ in range(3)])
            near = min([walk(p, q) for q in found + taken] or [1000.0])
            if near > far and ok(p):
                best, far = p, near
        assert best, 'no room for another'
        found.append(best)
    return found


def _off_first_shot(p, by):
    """The first shot anybody fires goes round by x = 0, and finds nothing there."""
    return abs(math.asin(p[0])) * RADIUS > by


def _make(seed, degrees):
    rng = random.Random(seed)
    # One of each in sight of where a run begins.
    first = from_start(degrees, 19.0)
    stones = [first] + _spread(rng, STONES - 1, [first], 14.0, lambda p: _off_first_shot(p, 4.0) and walk(p, START) > 24.0)
    beacons = _spread(rng, BEACONS, stones, 9.0, lambda p: _off_first_shot(p, 3.0) and walk(p, START) > 16.0)
    faced = []
    for p in stones:
        faced.append((p, unit(turned(p, rng.uniform(0.0, math.pi), unit(cross(p, [0.3, 0.2, 0.9]))))))

    craters = [(from_start(42.0, 15.0), 6.5)]
    sizes = sorted((3.8 + 5.4 * rng.random() ** 1.4 for _ in range(CRATERS - 1)), reverse=True)
    for reach in sizes:
        for _ in range(4000):
            p = unit([rng.gauss(0.0, 1.0) for _ in range(3)])
            along = walk(p, START) if abs(math.asin(p[0])) * RADIUS < reach * RIM_ENDS + 2.5 and p[2] > 0.0 else 1000.0
            if (walk(p, START) > reach * RIM_ENDS + 6.0 and along > 24.0 + reach * RIM_ENDS
                    and all(walk(p, q) > (reach + r) * RIM_ENDS + 0.5 for q, r in craters)
                    and all(walk(p, q) > reach * RIM_ENDS + 2.5 for q in stones + beacons)):
                craters.append((p, reach))
                break
    # Too shallow for the rules to know of.
    dents = [(unit([rng.gauss(0.0, 1.0) for _ in range(3)]), 0.6 + 2.2 * rng.random() ** 2.2) for _ in range(DENTS)]
    dents = [d for d in dents if all(walk(d[0], q) > r * RIM_ENDS + d[1] for q, r in craters)]
    return faced, beacons, [(p, r, max(1.1, min(1.9, 0.30 * r))) for p, r in craters], dents



# The sun as a run begins, to the left and ahead and low, so shadows rake across,
# and what it goes round. It climbs, but never to straight overhead.
_c, _s = math.cos(math.radians(20.0)), math.sin(math.radians(20.0))
SUN = [-0.8 * _c, -_s, 0.6 * _c]
_over = unit(cross(SUN, START))
SUN_AXIS = unit([_over[i] + 0.45 * unit(cross(_over, SUN))[i] for i in range(3)])


def ground(up):
    """How far the ground the rules know is above the ball."""
    for middle, reach, depth in craters:
        if dot(up, middle) > math.cos(reach * RIM_ENDS / RADIUS):
            return bowl(walk(up, middle) / reach, depth)
    return 0.0


def route(up, way, most=2.0 * math.pi):
    """What a round that goes round from @up along @way meets within @most radians:
    (radians, 'stone' or 'beacon') in turn. One turned by a stone goes on, by
    another way; a beacon is the end of it."""
    met, gone, wide, girth = [], 0.0, tuning('STONE_WIDE') / 2.0 + tuning('ROUND_SIZE'), tuning('POST_GIRTH')
    while True:
        first = (most - gone, None, None)
        for p, face in stones:
            near = math.atan2(-dot(up, face), dot(way, face)) % math.pi
            for a in (near, near + math.pi):
                q = [up[i] * math.cos(a) + way[i] * math.sin(a) for i in range(3)]
                if 1e-6 < a < first[0] and dot(q, p) > 0.0 and abs(dot(q, cross(face, p))) * RADIUS < wide:
                    first = (a, 'stone', face)
        for p in beacons:
            a = math.atan2(dot(p, way), dot(p, up)) % (2.0 * math.pi)
            if a < first[0] and abs(dot(p, cross(up, way))) * RADIUS < girth:
                first = (a, 'beacon', None)
        a, what, face = first
        if what is None:
            return met
        gone += a
        met.append((gone, what))
        if what == 'beacon':
            return met
        up, way = ([up[i] * math.cos(a) + way[i] * math.sin(a) for i in range(3)],
                   [way[i] * math.cos(a) - up[i] * math.sin(a) for i in range(3)])
        way = [way[i] - 2.0 * dot(way, face) * face[i] for i in range(3)]


def _settle():
    """The first stone is the one that teaches what they do, so a shot at it from
    the start finds nothing else for two laps: turned, turned back, and home."""
    global stones, beacons, craters, dents
    for seed in range(41, 60):
        for degrees in (-40.0, -34.0, -46.0, -30.0, -50.0):
            stones, beacons, craters, dents = _make(seed, degrees)
            first = stones[0][0]
            home = unit([START[i] - first[i] * dot(START, first) for i in range(3)])
            shot = unit([first[i] - START[i] * dot(START, first) for i in range(3)])
            for lean in (27.0, 32.0, 22.0, 37.0, -27.0, -32.0, -22.0, -37.0):
                stones[0] = (first, unit(turned(first, math.radians(lean), home)))
                if [what for _, what in route(START, shot, 4.0 * math.pi - 0.02)] == ['stone', 'stone']:
                    return
    raise RuntimeError('no first stone has two clear laps')


_settle()


def script():
    """map.as."""
    def vec(v):
        return 'vec3(%s)' % ', '.join('%.6ff' % c for c in v)

    def listed(name, kind, rows, per):
        lines = [', '.join(rows[i:i + per]) for i in range(0, len(rows), per)]
        return 'const array<%s> %s = {\n    %s};\n' % (kind, name, ',\n    '.join(lines))
    return ('// Written by tools/make_assets.py from tools/moon_map.py, which has why each is where it is.\n'
            '// The ground\'s model is made from the same: change it there, never here.\n' +
            listed('CRATER_AT', 'vec3', [vec(p) for p, _, _ in craters], 3) +
            '// To its rim, in metres; how deep; and the cosine inside which it is the ground.\n' +
            listed('CRATER_REACH', 'float', ['%.4ff' % r for _, r, _ in craters], 10) +
            listed('CRATER_DEPTH', 'float', ['%.4ff' % d for _, _, d in craters], 10) +
            listed('CRATER_EDGE', 'float', ['%.7ff' % math.cos(r * RIM_ENDS / RADIUS) for _, r, _ in craters], 8) +
            '// Where the sun is as a run begins, and what it goes round.\n' +
            'const vec3 SUN = %s;\nconst vec3 SUN_AXIS = %s;\n' % (vec(SUN), vec(SUN_AXIS)))


if __name__ == '__main__':
    # How often a level shot from anywhere comes back, and what becomes of the rest.
    rng, clean, turned_, stopped, n = random.Random(1), 0, 0, 0, 4000
    for _ in range(n):
        up = unit([rng.gauss(0, 1) for _ in range(3)])
        way = unit(cross(up, unit([rng.gauss(0, 1) for _ in range(3)])))
        first = (route(up, way) or [(0.0, None)])[0][1]
        clean, turned_, stopped = clean + (first is None), turned_ + (first == 'stone'), stopped + (first == 'beacon')
    print('%d stones, %d beacons, %d craters, %d dents' % (len(stones), len(beacons), len(craters), len(dents)))
    print('of level shots, %.0f %% come straight back, %.0f %% meet a stone first, %.0f %% a beacon' % (
        100.0 * clean / n, 100.0 * turned_ / n, 100.0 * stopped / n))
    print('craters: %.1f %% of the ground; nearest the start %s' % (
        sum(math.pi * r * r for _, r, _ in craters) / (4 * math.pi * RADIUS ** 2) * 100,
        ['%.0f m, reach %.1f, depth %.1f' % (walk(p, START), r, d) for p, r, d in sorted(craters, key=lambda c: walk(c[0], START))[:4]]))
    print('stones from the start', sorted('%.0f' % walk(p, START) for p, _ in stones))
    p = stones[0][0]
    print('a shot from the start at the first stone meets', [('%.2f laps' % (a / (2 * math.pi)), what) for a, what in route(
        START, unit([p[i] - START[i] * dot(p, START) for i in range(3)]), 4.0 * math.pi)])
    noon = max(-turned(SUN_AXIS, t * math.pi / 180, SUN)[1] for t in range(360))
    lit = [t for t in range(360) if -turned(SUN_AXIS, t * math.pi / 180, SUN)[1] > 0]
    print('noon at the start %.0f degrees high; lit %d of 360, first until %d' % (
        math.degrees(math.asin(noon)), len(lit), next(t for t in range(360) if t not in lit)))

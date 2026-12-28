#!/usr/bin/env python3
"""Build the materials, prefabs and the moon through a running Orbitus editor.

    ORBITUS_AUTOMATION=1 OrbitusEditor          (in another terminal)
    python tools/make_scene.py [--endpoint path/to/automation.json]

Everything goes through the commands a person's edit goes through, so what this
saves is what the editor would, in its current format. It opens this project in
that editor, and refuses while the editor holds unsaved work. Run
tools/make_assets.py first: this places what that made.

**Up is -Y**: a height is a negative y, and the player starts at the moon's top,
(0, -RADIUS, 0). `at` turns one into the other. The moon's middle is the origin.
"""
import argparse
import math
import os
import random
import time

import moon_map
from moon_map import RADIUS, cross, tuning, unit
from orbitus import PROJECT, client

SCRIPT = 'assets/scripts/goes_around.as'
SCENE = 'assets/scenes/moon.orbscene'


def at(x, height, z):
    return [x, -height, z]


class Editor:
    def __init__(self, session):
        self.session = session
        self.calls = 0
        self.waiting = []

    def call(self, method, **params):
        """The answer, after everything `later` was given is done. One request is
        one frame of the editor however many calls it holds, and an editor
        without the focus draws 20 a second."""
        self.calls += 1
        asked, self.waiting = self.waiting + [(method, params)], []
        answers = self.session.batch(asked)
        for (name, given), answer in zip(asked, answers):
            if isinstance(answer, Exception):
                raise RuntimeError('%s %s: %s' % (name, given, answer))
        return answers[-1]

    def later(self, method, **params):
        self.calls += 1
        self.waiting.append((method, params))

    def entity(self, name, template=None, parent=None):
        params = {'name': name}
        if template:
            params['template'] = template
        if parent is not None:
            params['parent'] = parent
        return self.call('entity.create', **params)['entity']

    def set(self, entity, component, **fields):
        self.later('component.set', entity=entity, component=component, fields=fields)

    def add(self, entity, component, **fields):
        self.later('component.add', entity=entity, component=component, fields=fields)

    def place(self, entity, position, scale=None, rotation=None):
        fields = {'translation': position}
        if scale is not None:
            fields['scale'] = [scale] * 3
        if rotation is not None:
            fields['rotation'] = rotation
        self.set(entity, 'TransformComponent', **fields)

    def drop(self, entity, path, **extra):
        return self.call('asset.drop', path=path, entity=entity, **extra)

    def loaded(self, entity, seconds=30.0):
        """A dropped model loads after the reply, and one still loading cannot
        take a material."""
        until = time.monotonic() + seconds
        while True:
            resources = self.call('entity.get', entity=entity)['resources']
            if resources and all(r['state'] == 'GPU_READY' for r in resources):
                return
            if any(r['state'] == 'FAILED' for r in resources) or time.monotonic() > until:
                raise RuntimeError('entity %s did not load: %s' % (entity, resources))
            time.sleep(0.03)

    def model(self, name, path, material, parent=None, shadows=True):
        e = self.entity(name, parent=parent)
        self.drop(e, 'assets/models/%s.glb' % path)
        self.loaded(e)
        self.drop(e, material)
        if not shadows:
            self.set(e, 'VisibilityComponent', castShadows=False)
        return e

    def ball(self, name, radius, material, parent=None):
        """Something that glows, and so throws no shadow: the light is inside
        some of them."""
        e = self.entity(name, 'mesh.sphere', parent)
        self.place(e, [0, 0, 0], radius)
        self.drop(e, material)
        self.set(e, 'VisibilityComponent', castShadows=False)
        return e

    def script(self, entity, behaviour, **properties):
        self.drop(entity, SCRIPT)
        self.set(entity, 'ScriptComponent', className=behaviour,
                 properties=[{'name': k, 'value': v} for k, v in sorted(properties.items())])

    def body(self, entity, radius, mass, locks, **fields):
        self.add(entity, 'ColliderComponent', shapeType='sphere')
        self.set(entity, 'ColliderComponent', radius=radius)
        self.add(entity, 'RigidBodyComponent', mass=mass, useGravity=False, **dict(locks, **fields))

    def sprite(self, name, image, size, tint, parent=None, billboard='camera'):
        e = self.entity(name, 'sprite.world', parent)
        if image:
            self.drop(e, 'assets/textures/%s.png' % image, component='SpriteComponent')
        self.set(e, 'SpriteComponent', size=size, tint=tint, billboard=billboard)
        self.set(e, 'VisibilityComponent', castShadows=False)
        return e

    def words(self, name, content, height, colour, parent, position):
        """Text in the world, its letters `height` units tall, facing the camera, and
        each line of it centred on its place, which is all the engine does with it."""
        e = self.entity(name, 'text.world', parent)
        self.place(e, position)
        world = self.call('entity.get', entity=e)['components']['TextComponent']['world']
        world.update(fixedSize=False, worldHeight=height)
        self.set(e, 'TextComponent', content=content, alignment='CENTER', color=colour, world=world)
        return e

    def remove(self, entity):
        self.call('selection.set', entities=[entity])
        self.call('action.run', id='edit.delete')

    def save(self, path):
        """The active scene, to @path: its id."""
        self.call('selection.set', entities=[])
        reply = self.call('scene.saveAs', path=path)
        if 'warning' in reply:
            raise RuntimeError(reply['warning'])
        return reply['scene']

    def prefab(self, entity, name):
        """Saved, then taken out of the scene: the game spawns its copies."""
        path = 'assets/prefabs/%s.orbprefab' % name
        self.call('prefab.save', entity=entity, path=path)
        self.remove(entity)
        return path


# ---------------------------------------------------------------------------
# Turning things to stand on a ball
# ---------------------------------------------------------------------------
def scale3(v, by):
    return [c * by for c in v]


def standing(up, turn=0.0):
    """The quaternion that stands a model on the ground at @up, turned about it.
    A model's own up is -Y, so -Y goes to @up."""
    side = unit(cross(up, [1.0, 0.0, 0.0] if abs(up[0]) < 0.9 else [0.0, 0.0, 1.0]))
    other = cross(up, side)
    x = [side[i] * math.cos(turn) + other[i] * math.sin(turn) for i in range(3)]
    y = [-c for c in up]
    return turned_to(x, y, cross(x, y))


def facing(up, ahead):
    """The one that stands a model at @up with its Z along @ahead."""
    y = [-c for c in up]
    return turned_to(cross(y, ahead), y, ahead)


def turned_to(x, y, z):
    m = [[x[i], y[i], z[i]] for i in range(3)]
    trace = m[0][0] + m[1][1] + m[2][2]
    if trace > 0.0:
        s = 2.0 * math.sqrt(trace + 1.0)
        return [(m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, s / 4.0]
    i = max(range(3), key=lambda k: m[k][k])
    j, k = (i + 1) % 3, (i + 2) % 3
    s = 2.0 * math.sqrt(1.0 + m[i][i] - m[j][j] - m[k][k])
    q = [0.0, 0.0, 0.0, (m[k][j] - m[j][k]) / s]
    q[i], q[j], q[k] = s / 4.0, (m[j][i] + m[i][j]) / s, (m[k][i] + m[i][k]) / s
    return q


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def make_materials(ed):
    carrier = ed.entity('Material Carrier', 'mesh.cube')
    m = {}

    def material(name, fields, **maps):
        # A texture dropped on the carrier gives it a fresh material each time;
        # editing the one it holds would edit the last asset saved.
        ed.drop(carrier, 'assets/textures/glow.png')
        ed.call('material.set', entity=carrier, fields=fields, maps=dict({'albedo': ''}, **maps))
        m[name] = 'assets/materials/%s.orbmat' % name
        ed.call('material.saveAs', entity=carrier, path=m[name])

    def surface(name, colour, metallic, roughness, **more):
        maps = more.pop('maps', {})
        material(name, dict({'albedo': list(colour) + [1.0],
                             'metallicRoughnessAoEmission': [metallic, roughness, 1.0, 0.0]}, **more), **maps)

    def glow(name, colour, strength):
        material(name, {'albedo': [0.02, 0.02, 0.02, 1.0], 'emissiveColor': list(colour),
                        'metallicRoughnessAoEmission': [0.0, 0.6, 1.0, strength]})

    dust = {'albedo': 'assets/textures/dust_albedo.png', 'normal': 'assets/textures/dust_normal.png'}
    surface('moon', (0.66, 0.645, 0.62), 0.0, 0.92, normalScale=1.0, maps=dust)     # and its vertices darken it
    surface('monolith', (0.30, 0.31, 0.36), 1.0, 0.16)
    glow('carving', (1.0, 0.62, 0.24), 0.9)
    surface('rock', (0.44, 0.42, 0.41), 0.0, 0.9)
    surface('beacon', (0.24, 0.25, 0.28), 0.3, 0.55)
    surface('machine', (0.16, 0.16, 0.19), 0.6, 0.38)
    surface('gun', (0.030, 0.030, 0.036), 0.0, 0.42)      # near black: the lantern is close
    surface('planet', (0.9, 0.9, 0.9), 0.0, 1.0, maps={'albedo': 'assets/textures/planet_albedo.png'})
    glow('star', (0.80, 0.88, 1.0), 2.2)
    glow('sun', (1.0, 0.92, 0.78), 60.0)
    glow('round_mine', (1.0, 0.62, 0.20), 9.0)
    glow('round_theirs', (1.0, 0.14, 0.06), 9.0)
    glow('round_low', (0.72, 0.14, 1.0), 9.0)
    material('shield', {'albedo': [0.06, 0.20, 0.30, 1.0], 'emissiveColor': [0.10, 0.55, 1.0],
                        'metallicRoughnessAoEmission': [0.3, 0.35, 1.0, 0.16]})
    glow('core', (0.15, 0.65, 1.0), 8.0)
    glow('beam', (1.0, 0.62, 0.20), 2.5)
    glow('lead', (0.80, 0.90, 1.0), 3.0)
    surface('suit', (0.58, 0.58, 0.60), 0.0, 0.70)
    surface('visor', (0.03, 0.03, 0.04), 1.0, 0.10)
    material('blade', {'albedo': [0.10, 0.05, 0.16, 1.0], 'emissiveColor': [0.62, 0.16, 1.0],
                       'metallicRoughnessAoEmission': [0.5, 0.30, 1.0, 0.9]})
    for kind, colour in (('eye', (1.0, 0.18, 0.06)), ('eye_tick', (0.60, 1.0, 0.06)), ('eye_scythe', (0.72, 0.14, 1.0)),
                         ('eye_magpie', (0.85, 0.90, 1.0))):
        glow(kind, colour, 6.0)
    glow('beacon_a', (0.20, 0.75, 1.0), 6.0)
    glow('beacon_b', (0.55, 0.35, 1.0), 6.0)
    ed.remove(carrier)
    return m


# ---------------------------------------------------------------------------
# Prefabs
# ---------------------------------------------------------------------------
def make_prefabs(ed, m):
    p = {}
    size = tuning('ROUND_SIZE')
    for field, material, tint in (('mine', 'round_mine', [1.5, 0.80, 0.24, 0.75]), ('theirs', 'round_theirs', [1.7, 0.24, 0.09, 0.8]),
                                  ('low', 'round_low', [1.2, 0.22, 1.7, 0.8])):
        # Longer than it is wide, along the way it flies.
        r = ed.entity('Round')
        ball = ed.ball('Round Core', size, m[material], r)
        ed.set(ball, 'TransformComponent', scale=[size * 0.8, size * 0.8, size * 4.0])
        ed.sprite('Round Glow', 'glow', [1.5, 1.5], tint, r)
        if field == 'mine':
            # In the round's own space, which lies squashed to a fifth ahead.
            beam = ed.ball('Round Beam', 1.0, m['beam'], r)
            ed.set(beam, 'TransformComponent', translation=[0.0, tuning('BEAM_TALL') * 0.5, 0.0],
                   scale=[0.045, tuning('BEAM_TALL') * 0.5, 0.225])
        p[field] = ed.prefab(r, 'round_' + field)

    for kind in ('lantern', 'walker', 'tick', 'scythe', 'magpie'):
        p[kind] = make_machine(ed, m, kind)
    p['rival'] = make_figure(ed, m)
    return p


def make_figure(ed, m):
    """Somebody else in a deathmatch, in a heap: figures.as poses it, and gives it a
    name and a colour, which are of its seat. Its trunk, visor and glow go by the
    names a machine's have."""
    rival = ed.entity('Rival')
    ed.model('Machine Hull', 'suit', m['suit'], rival)
    ed.model('Figure Head', 'helmet', m['suit'], rival)
    lens = ed.ball('Machine Lens', 0.135, m['visor'], rival)
    ed.set(lens, 'TransformComponent', scale=[0.135, 0.120, 0.135])
    ed.sprite('Machine Eye', 'glow', [0.55, 0.55], [1.0, 1.0, 1.0, 0.8], rival)
    ed.sprite('Figure Lamp', 'glow', [0.45, 0.45], [1.0, 1.0, 1.0, 0.8], rival)
    arm = ed.model('Figure Aim', 'arm_aim', m['suit'], rival)
    ed.model('Figure Gun', 'figure_gun', m['gun'], arm)
    ed.model('Figure Hand', 'arm_hand', m['suit'], rival)
    for _ in range(2):
        ed.model('Figure Thigh', 'thigh', m['suit'], rival)
        ed.model('Figure Shin', 'shin', m['suit'], rival)
    ed.words('Figure Name', '', 0.26, [1.0, 1.0, 1.0, 0.9], rival, at(0.0, 2.14, 0.0))
    return ed.prefab(rival, 'rival')


def make_machine(ed, m, kind):
    """Its parts, each where the living machine has it: they are what it breaks
    into. The names are what machines.as finds them by."""
    machine = ed.entity('Machine')

    def legs(model, count, out, high, start):
        for i in range(count):
            a = 2.0 * math.pi * i / count + start
            ed.place(ed.model('Machine Leg', model, m['machine'], machine), at(out * math.cos(a), high, -out * math.sin(a)),
                     rotation=[0.0, math.sin(a / 2.0), 0.0, math.cos(a / 2.0)])

    def eye(material, radius, high, ahead, size, tint):
        lens = ed.ball('Machine Lens', radius, m[material], machine)
        ed.place(lens, at(0.0, high, -ahead), radius)
        glow = ed.sprite('Machine Eye', 'glow', [size, size], tint, machine)
        ed.place(glow, at(0.0, high, -ahead - 0.20))

    if kind in ('lantern', 'walker'):
        ed.place(ed.model('Machine Hull', 'hull', m['machine'], machine), at(0.0, 1.30, 0.0))
        legs('leg', 3, 0.22, 1.05, math.pi / 6.0)
        eye('eye', 0.17, 1.42, 0.36, 0.9, [1.6, 0.35, 0.12, 0.75])
    if kind == 'walker':
        ed.model('Walker Shield', 'shield', m['shield'], machine)
        # On its back, where it can be hurt.
        core = ed.ball('Walker Core', 0.16, m['core'], machine)
        ed.place(core, at(0.0, 1.30, 0.44), 0.16)
        glow = ed.sprite('Walker Glow', 'glow', [1.6, 1.6], [0.15, 0.7, 1.4, 0.7], machine)
        ed.place(glow, at(0.0, 1.30, 0.62))
    if kind == 'tick':
        ed.place(ed.model('Machine Hull', 'tick', m['machine'], machine), at(0.0, 0.34, 0.0))
        legs('tick_leg', 6, 0.30, 0.33, 0.0)              # none before its eye
        eye('eye_tick', 0.11, 0.37, 0.36, 0.75, [0.95, 1.5, 0.12, 0.75])
    if kind == 'scythe':
        ed.place(ed.model('Machine Hull', 'scythe', m['machine'], machine), at(0.0, 1.20, 0.0))
        legs('leg', 3, 0.14, 1.05, math.pi / 6.0)       # and none before the blade
        ed.place(ed.model('Scythe Blade', 'blade', m['blade'], machine), at(0.0, tuning('KNEE'), 0.0))
        eye('eye_scythe', 0.13, tuning('KNEE') + 0.10, 0.26, 0.9, [1.2, 0.25, 1.7, 0.75])
    if kind == 'magpie':
        ed.place(ed.model('Machine Hull', 'magpie', m['machine'], machine), at(0.0, 1.12, 0.0))
        legs('leg', 2, 0.08, 1.05, 0.0)
        eye('eye_magpie', 0.09, 1.28, 0.33, 0.6, [1.3, 1.3, 1.5, 0.7])
        for i in range(int(tuning('MAGPIE_HOLDS'))):
            one = ed.ball('Magpie Round', 0.075, m['round_mine'], machine)
            ed.place(one, at(0.09 * (1 if i % 2 else -1), 1.41 - 0.035 * (i // 2), 0.0 + 0.17 * (i // 2)), 0.075)
        # The light that stands over a round on the ground goes with it.
        tall = tuning('BEAM_TALL')
        beam = ed.ball('Magpie Beam', 1.0, m['beam'], machine)
        ed.set(beam, 'TransformComponent', translation=at(0.0, 1.4 + tall * 0.5, 0.15), scale=[0.045, tall * 0.5, 0.045])
    return ed.prefab(machine, kind)


# ---------------------------------------------------------------------------
# The moon
# ---------------------------------------------------------------------------
def make_moon(ed, m):
    moon = ed.entity('Moon')
    ground = ed.model('Ground', 'moon', m['moon'], moon)
    # What the machines' feet and what is left of them come down on. Nothing in
    # the rules asks it: they have the craters from map.as, and not the dents.
    ed.add(ground, 'ColliderComponent', shapeType='mesh')
    ed.set(ground, 'ColliderComponent', convex=False)
    ed.drop(ground, 'assets/models/moon.glb', component='ColliderComponent')
    ed.add(ground, 'RigidBodyComponent', mass=0.0, useGravity=False)

    rng = random.Random(4)
    rows = []
    for i in range(700):
        up = unit([rng.gauss(0.0, 1.0) for _ in range(3)])
        if i % 2:                                   # half of them where a crater threw them
            middle, reach, _ = moon_map.craters[rng.randrange(len(moon_map.craters))]
            way = unit(cross(middle, up))
            up = moon_map.turned(way, reach * rng.uniform(0.95, 1.9) / RADIUS, middle)
        size = 0.08 + 0.34 * rng.random() ** 4
        rows.append(' '.join('%.4f' % v for v in [c * (RADIUS + moon_map.ground(up) - 0.25 * size) for c in up] +
                             standing(up, rng.uniform(0.0, 6.28)) + [size * rng.uniform(0.8, 1.4), size, size]))
    rocks = ed.model('Rocks', 'rock', m['rock'], moon)
    ed.add(rocks, 'MeshInstancesComponent', instances=rows)

    # Two colours, one for each half, so a look round says where you are.
    for i, up in enumerate(moon_map.beacons):
        beacon = ed.model('Beacon', 'beacon', m['beacon'], moon)
        ed.place(beacon, [c * RADIUS for c in up], rotation=standing(up, i * 1.0))
        half = 'a' if up[2] >= 0.0 else 'b'
        lamp = ed.ball('Beacon Lamp', 0.5, m['beacon_' + half], beacon)
        ed.place(lamp, at(0.0, 14.3, 0.0), 0.5)
        glow = ed.sprite('Beacon Glow', 'glow', [6.0, 6.0], [0.25, 0.9, 1.3, 0.5] if half == 'a' else [0.7, 0.42, 1.4, 0.5], beacon)
        ed.place(glow, at(0.0, 14.3, 0.0))
        # What it lights at night, when nothing in it is hidden. A little wider than
        # the rules' circle, since its edge is dim. It shines down its beacon, as a new
        # spot light does: its direction turns with what it hangs from.
        pool = ed.entity('Beacon Light', 'light.spot', beacon)
        ed.place(pool, at(0.0, 13.0, 0.0))
        wide = math.atan(tuning('POST_LIGHTS') * 1.15 / 13.0)
        ed.set(pool, 'SpotLightComponent', color=[0.45, 0.80, 1.0] if half == 'a' else [0.72, 0.52, 1.0], intensity=1800.0,
               innerCutoff=wide * 0.55, outerCutoff=wide, range=40.0, castShadows=False, iconSize=0.0)

    for up, face in moon_map.stones:
        stone = ed.model('Monolith', 'monolith', m['monolith'], moon)
        ed.place(stone, [c * RADIUS for c in up], rotation=facing(up, face))
        ed.model('Carving', 'carving', m['carving'], stone, shadows=False)
        for side in (1.0, -1.0):
            glow = ed.sprite('Stone Glow', 'glow', [tuning('STONE_WIDE') * 1.7, tuning('STONE_TALL') * 1.3], [0.0, 0.0, 0.0, 0.0], stone,
                             billboard='none')
            ed.place(glow, at(0.0, 0.5 * tuning('STONE_TALL'), side * (0.5 * tuning('STONE_THICK') + 0.03)),
                     rotation=[0.0, 0.0, 0.0, 1.0] if side > 0 else [0.0, 1.0, 0.0, 0.0])

    # Low where a run begins, so a long shadow says where a thing stands. The rules
    # carry it round: this turns about the moon's middle, and all that is of it.
    sun = ed.entity('Sun', 'light.directional', moon)
    ed.set(sun, 'DirectionalLightComponent', direction=moon_map.SUN, color=[1.0, 0.90, 0.76], intensity=4.2,
           castShadows=True)
    disc = ed.ball('Sun Disc', 9.0, m['sun'], sun)
    ed.place(disc, scale3(moon_map.SUN, 600.0), 9.0)
    glow = ed.sprite('Sun Glow', 'glow', [190.0, 190.0], [1.5, 1.15, 0.8, 0.55], sun)
    ed.place(glow, scale3(moon_map.SUN, 590.0))

    planet = ed.ball('Planet', 130.0, m['planet'], moon)
    ed.place(planet, scale3(unit([0.62, -0.42, 0.66]), 560.0), 130.0, rotation=standing(unit([0.3, -1.0, 0.2])))
    rows = []
    for _ in range(1500):
        up = unit([rng.gauss(0.0, 1.0) for _ in range(3)])
        size = 0.45 + 1.2 * rng.random() ** 6
        rows.append(' '.join('%.4f' % v for v in scale3(up, 800.0) + [0.0, 0.0, 0.0, 1.0, size, size, size]))
    stars = ed.model('Stars', 'star', m['star'], moon, shadows=False)
    ed.add(stars, 'MeshInstancesComponent', instances=rows)

    ed.call('environment.set', sky='assets/sky/night.hdr', faceSize=512, fields={'exposure': 1.0})
    settings = ed.call('renderSettings.get')
    settings['bloom'].update(threshold=1.1, intensity=0.5, scatter=0.62)
    settings['tonemap'].update(operator='ACES')
    settings['vignette'].update(enabled=True, intensity=0.32, radius=0.9, softness=0.34)
    ed.call('renderSettings.set', fields={k: settings[k] for k in ('bloom', 'tonemap', 'vignette')})


def make_effects(ed, m):
    effects = ed.entity('Effects')

    # Over whoever leads a deathmatch, about its own middle.
    light = ed.ball('Lead Light', 1.0, m['lead'], effects)
    ed.set(light, 'TransformComponent', scale=[0.07, tuning('LEAD_TALL') * 0.5, 0.07])

    def sparks(name, count, start, end, speed, life, size, **more):
        for _ in range(count):
            e = ed.entity(name, 'effects.particles', effects)
            ed.place(e, at(0.0, RADIUS + 1.0, 6.0))
            ed.set(e, 'ParticleEmitterComponent', **dict(dict(
                enabled=False, maxParticles=140, lifetime=life, minVelocity=[-speed] * 3, maxVelocity=[speed] * 3,
                startSize=size, endSize=0.01, startColor=start, endColor=end, gravity=[0.0, 0.0, 0.0]), **more))
    sparks('Gold Sparks', 4, [1.0, 0.72, 0.30, 1.0], [1.0, 0.30, 0.05, 0.0], 4.5, 0.55, 0.09)
    sparks('Red Sparks', 5, [1.0, 0.30, 0.14, 1.0], [0.6, 0.02, 0.01, 0.0], 5.5, 0.7, 0.11)
    sparks('Blue Sparks', 3, [0.45, 0.80, 1.0, 1.0], [0.05, 0.3, 0.9, 0.0], 5.0, 0.5, 0.08)
    sparks('Dust', 5, [0.62, 0.58, 0.54, 0.8], [0.4, 0.38, 0.36, 0.0], 1.7, 0.9, 0.20, endSize=0.45)

    def sound(name, clip, volume, count=1, spatial=True, pitch=1.0, **more):
        for _ in range(count):
            e = ed.entity(name, parent=effects)
            ed.drop(e, 'assets/audio/%s.wav' % clip)
            ed.set(e, 'AudioSourceComponent', **dict(dict(
                spatial=spatial, volume=volume, pitch=pitch, looping=False, playOnStart=False, minDistance=3.0,
                maxDistance=60.0, dopplerFactor=0.0), **more))
    # The mixer has 32 voices and every source holds one from the start: all are taken. How loud
    # and how high each plays is view.as's to say, as it plays it.
    sound('Fire Sound', 'fire', 0.7, 3)
    sound('Land Sound', 'land', 0.7, 2)
    sound('Grasp Sound', 'grasp', 0.5, 1, spatial=False)
    sound('Caught Sound', 'caught', 0.8, 1, spatial=False)
    sound('Stopped Sound', 'stopped', 0.9, 1, minDistance=5.0)
    sound('Empty Sound', 'empty', 0.6, 1, spatial=False)
    sound('Struck Sound', 'struck', 0.9, 1, spatial=False)
    sound('Broke Sound', 'broke', 1.0, 2, minDistance=6.0)
    sound('Charging Sound', 'charging', 0.55, 2)
    sound('Wave Sound', 'wave', 0.5, 1, spatial=False)
    sound('Still Sound', 'still', 0.5, 1, spatial=False)
    sound('Lost Sound', 'lost', 0.6, 1, spatial=False)
    sound('Fall Sound', 'fall', 0.8, 2, minDistance=2.0)
    sound('Step Sound', 'step', 0.3, 1, spatial=False)
    sound('Taken Sound', 'taken', 0.9, 1, minDistance=5.0)
    # Heard from 15 m behind you, or it is no warning.
    sound('Skitter', 'skitter', 0.0, 1, looping=True, playOnStart=True, minDistance=7.0, maxDistance=60.0)
    # The voices of the five nearest rounds, each as it is and as it is behind
    # you. They are carried from round to round, and start silent. They grow
    # fainter all the way to the far side of the moon, so nearer is always louder.
    for _ in range(5):
        for name, clip in (('Hum', 'hum'), ('Hum Behind', 'hum_behind')):
            sound(name, clip, 0.0, 1, looping=True, playOnStart=True, minDistance=1.6, maxDistance=110.0,
                  dopplerFactor=1.4, rolloffFactor=1.0)

    def lamp(name, count):
        for _ in range(count):
            e = ed.entity(name, 'light.point', effects)
            ed.set(e, 'PointLightComponent', color=[1.0, 1.0, 1.0], lightIntensity=0.0, radius=20.0, castShadows=False, iconSize=0.0)
    # With the lantern, seven of the ten a scene may have.
    lamp('Flash Light', 3)
    lamp('Round Light', 3)


def make_camera(ed, camera, m):
    ed.set(camera, 'TagComponent', tag='Camera')
    ed.set(camera, 'CameraComponent', position=at(0.0, RADIUS + 1.65, 0.0), up=[0.0, -1.0, 0.0], target=[0.0, 0.15, 1.0],
           fov=78.0, primary=True, freeFlight=False)
    ed.add(camera, 'AudioListenerComponent')

    gun = ed.model('Gun', 'gun', m['gun'], camera, shadows=False)
    ed.place(gun, [0.30, -0.23, -0.62])
    drum = ed.model('Drum', 'drum', m['gun'], gun, shadows=False)
    flame = ed.sprite('Muzzle Flame', 'flash', [0.3, 0.3], [5.0, 3.0, 1.3, 1.0], gun, billboard='none')
    ed.place(flame, [0.0, 0.0, -0.42])
    for i in range(int(tuning('MAGAZINE'))):
        # The last one in is at the top when the drum has turned to it.
        turn = 2.0 * math.pi * (i + 1) / tuning('MAGAZINE')
        one = ed.ball('Loaded %d' % (i + 1), tuning('LOADED_SIZE'), m['round_mine'], drum)
        ed.place(one, [0.052 * math.sin(turn), 0.052 * math.cos(turn), 0.020], tuning('LOADED_SIZE'))

    # A lantern, for the night side: lights.as has it out by day.
    lantern = ed.entity('Lantern', 'light.point', camera)
    ed.place(lantern, [0.0, 1.1, 0.7])       # behind the head, or the gun is all it lights
    ed.set(lantern, 'PointLightComponent', color=[1.0, 0.86, 0.66], lightIntensity=16.0, radius=18.0, castShadows=False,
           iconSize=0.0)

    # On the glass, a metre before the eye: a script may not ask how large the
    # picture is, so what must be in its middle hangs there instead.
    glass = ed.entity('Glass', parent=camera)
    dot = ed.sprite('Crosshair', 'dot', [0.013, 0.013], [1.0, 0.95, 0.85, 0.9], glass, billboard='none')
    ed.place(dot, [0.0, 0.0, -1.0])
    hit = ed.sprite('Hit', 'hit', [0.06, 0.06], [0.0, 0.0, 0.0, 0.0], glass, billboard='none')
    ed.place(hit, [0.0, 0.0, -1.0])
    # Red over everything, for the moment after a hit.
    hurt = ed.sprite('Hurt', None, [6.0, 4.0], [0.0, 0.0, 0.0, 0.0], glass, billboard='none')
    ed.place(hurt, [0.0, 0.0, -1.1])
    for name, image, count, size in (('Mark', 'mark', 6, 0.05), ('Low Mark', 'mark_low', 3, 0.066)):
        for _ in range(count):
            mark = ed.sprite(name, image, [size, size], [0.0, 0.0, 0.0, 0.0], glass, billboard='none')
            ed.place(mark, [0.0, 0.0, -1.0])
    ed.words('Message', '', 0.055, [1.0, 0.90, 0.74, 0.0], glass, [0.0, 0.32, -1.0])
    ed.words('Tally', '', 0.036, [1.0, 0.86, 0.50, 0.0], glass, [0.0, -0.13, -1.0])
    # How everybody stood, at the end of a deathmatch: a column of text for each thing
    # that is counted, on a dark ground.
    board = ed.sprite('Board', None, [2.06, 0.37], [0.01, 0.01, 0.02, 0.86], glass, billboard='none')
    ed.place(board, [0.0, 0.120, -1.04])
    for i, x in enumerate((-0.82, -0.46, -0.24, -0.06, 0.12, 0.35, 0.57, 0.83)):
        ed.words('Column %d' % (i + 1), '', 0.036, [0.95, 0.93, 0.88, 1.0], glass, [x, 0.10, -1.0])


def make_screen(ed):
    screen = ed.entity('Screen')

    def pip(name, x, y, size, tint):
        e = ed.entity(name, 'sprite.screen', screen)
        ed.drop(e, 'assets/textures/dot.png', component='SpriteComponent')
        ed.set(e, 'SpriteComponent', pivot=[0.0, 0.0], screenPosition=[x, y], screenSize=[size, size], tint=tint)
    for i in range(int(tuning('PLAYER_HEALTH'))):
        pip('Heart %d' % (i + 1), 32.0 + i * 30.0, 30.0, 24.0, [0.5, 1.7, 2.0, 1.0])
    for i in range(int(tuning('MAGAZINE'))):
        pip('Chamber %d' % (i + 1), 32.0 + i * 20.0, 64.0, 16.0, [2.4, 1.5, 0.5, 1.0])
    wave = ed.entity('Wave Text', 'text.screen', screen)
    ed.set(wave, 'TextComponent', content='', scale=0.9, screenPosition=[32.0, 97.0], color=[0.86, 0.80, 0.70, 1.0])

    # A deathmatch's: a row for each who plays it, and under them the last hits.
    def line(name, x, y, scale, alignment='LEFT'):
        e = ed.entity(name, 'text.screen', screen)
        ed.set(e, 'TextComponent', content='', scale=scale, screenPosition=[x, y], alignment=alignment, color=[1.0, 1.0, 1.0, 1.0])
    for i in range(int(tuning('FIGHTERS'))):
        line('Points %d' % (i + 1), 62.0, 126.0 + 22.0 * i, 0.9, 'RIGHT')
        line('Name %d' % (i + 1), 74.0, 126.0 + 22.0 * i, 0.9)
    for i in range(4):
        line('Told %d' % (i + 1), 32.0, 272.0 + 20.0 * i, 0.75)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--endpoint', help='the automation.json of the editor to drive; the newest one running if omitted')
    args = parser.parse_args(argv)

    session = client.connect(args.endpoint)
    ed = Editor(session)
    started = time.monotonic()
    project = os.path.join(PROJECT, 'what-goes-around.orbproj').replace(os.sep, '/')
    if os.path.normcase(os.path.normpath(ed.call('project.get').get('file') or '')) != os.path.normcase(
            os.path.normpath(project)):
        ed.call('project.open', path=project)
    for folder in ('materials', 'prefabs', 'scenes'):
        os.makedirs(os.path.join(PROJECT, 'assets', folder), exist_ok=True)

    ed.call('scene.new', name='moon')
    camera = ed.call('scene.entities')['entities'][0]['id']
    m = make_materials(ed)
    prefabs = make_prefabs(ed, m)
    make_moon(ed, m)
    make_effects(ed, m)
    make_camera(ed, camera, m)
    make_screen(ed)
    game = ed.entity('Game')
    ed.script(game, 'Game')
    for field, path in sorted(prefabs.items()):
        ed.drop(game, path, component='ScriptComponent', field=field)
    ed.save(SCENE)
    print('saved the moon: %d calls in %.0f s' % (ed.calls, time.monotonic() - started))


if __name__ == '__main__':
    main()

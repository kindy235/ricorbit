#!/usr/bin/env python3
"""Export the game, then play the package and say what it did.

    python tools/play.py                  # export, then smoke-test and play it
    python tools/play.py --no-export      # play the last export again
    python tools/play.py --only orbit     # one part of it

Each part plays a copy of the package of its own, and they run at once:

- **orbit**: a level shot, ducked: it comes back to where it was fired from.
- **stood**: the same shot, not ducked, hits whoever fired it.
- **jumped**, **caught**: the same shot, jumped, and turned round to and caught.
- **falls**: the same shot, left to go round until it falls, and fetched.
- **target**: a machine that stands still, shot at.
- **own**: a machine that never moves is broken by its own round.
- **walker**: its shield stops a round; one fired the other way breaks it.
- **tick**: a round in orbit passes over it, and one aimed low breaks it.
- **leap**: a tick left to itself runs up, leaps and hurts.
- **scythe**: its rounds hit somebody who crouches, and pass under a jump.
- **magpie**: it runs off with a round that lies about; caught, it gives it back.
- **lost**: a player who does nothing loses, and fires to begin again.
- **ears**: a round goes round, and which side it is on, how far and whether
  ahead or behind are told from a recording of the game alone. Windows only.
- **waves**: a bot plays, and has to see the third wave gone.
- **soak**: the game plays itself, several games at once and many times as fast,
  for ten minutes of each: no machine may be stuck, and later waves have to hurt
  more than earlier ones.
- **smoke**: `orbcook --smoke-test`, 300 frames from a copy of the package.

What is seen is the game's own state, through the automation API, and what its
scripts log. What is expected is worked out here from tuning.as. It needs a
display, a Vulkan device, and an Orbitus source tree built in Release: `--build`
names the tree, `$ORBITUS_HOME/build-windows` by default.
"""
import argparse
import glob
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from orbitus import HOME, PROJECT, client
import listen
import orbitus_experiment
import session_log

TITLE = 'What Goes Around'
NAME = 'WhatGoesAround'
SCENE = 'assets/scenes/moon.orbscene'
EXE = '.exe' if os.name == 'nt' else ''
CENTRE = (640, 360)


def tuning(name):
    with open(os.path.join(PROJECT, 'assets', 'scripts', 'tuning.as'), encoding='utf-8') as f:
        return float(re.search(r'\b%s = ([\d.]+)f?;' % name, f.read()).group(1))


RADIUS = tuning('RADIUS')
LAP = tuning('LAP')


def copy_of(package, tuned=None, **game):
    """A copy of the package. @tuned are numbers of tuning.as to change, and
    @game the fields of the scene's Game to set."""
    copy = os.path.join(tempfile.mkdtemp(prefix='goes-around-'), NAME)

    def bring(source, target):
        # What is edited here is copied; the rest is the same file.
        if not source.endswith(('.orbscene', '.as', '.json')):
            try:
                return os.link(source, target)
            except OSError:
                pass
        return shutil.copy2(source, target)
    shutil.copytree(package, copy, copy_function=bring, ignore=shutil.ignore_patterns('logs'))
    path = os.path.join(copy, SCENE)
    with open(path, encoding='utf-8') as f:
        scene = json.load(f)
    script = next(e for e in scene['entities'] if e['name'] == 'Game')['components']['ScriptComponent']
    script['properties'] = [p for p in script['properties'] if p['name'] not in game] + [
        {'name': k, 'value': str(v)} for k, v in game.items()]
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(scene, f)
    path = os.path.join(copy, 'assets', 'scripts', 'tuning.as')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    for name, value in (tuned or {}).items():
        text, made = re.subn(r'(\b%s = )[\d.]+' % name, lambda m: m.group(1) + str(value), text)
        assert made == 1, name
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return copy


# -- Vectors ------------------------------------------------------------------
def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def add(a, b, by=1.0):
    return [x + y * by for x, y in zip(a, b)]


def length(v):
    return math.sqrt(dot(v, v))


def unit(v):
    long = length(v) or 1.0
    return [c / long for c in v]


def turned(q, v):
    """@v turned by the quaternion @q, (x, y, z, w)."""
    t = [2.0 * c for c in cross(q[:3], v)]
    return add(add(v, t, q[3]), cross(q[:3], t))


def bearing(a, b):
    """The way along the ground from @a toward @b."""
    return unit(add(b, a, -dot(a, b)))


def scaled(v, by):
    return [c * by for c in v]


def walk(a, b):
    return math.atan2(length(cross(a, b)), dot(a, b)) * RADIUS


class Look(object):
    """The game at one frame."""

    def __init__(self, names, got):
        self.at = time.time()
        self.machines, self.rounds, self.health, self.gun = {}, {}, 0, 0
        self.walkers = {parent for name, parent in names.values() if name == 'Walker Shield'}
        legs = [parent for name, parent in names.values() if name == 'Machine Leg']
        self.ticks = {parent for parent in set(legs) if legs.count(parent) == 6}
        self.whining = set()        # the machines about to fire, whose eyes swell
        self.message = self.wave = ''
        for i, (name, parent) in names.items():
            c = got.get(i)
            if c is None:
                continue
            place = c['TransformComponent']['translation']
            if name == 'Camera':
                self.eye = place
                self.up = unit(place)
                q = c['TransformComponent']['rotation']
                self.way = turned(q, [0.0, 0.0, -1.0])
                self.right = turned(q, [1.0, 0.0, 0.0])
                self.ahead = unit(add(self.way, self.up, -dot(self.way, self.up)))
                self.pitch = math.asin(max(-1.0, min(1.0, dot(self.way, self.up))))
            elif name == 'Machine' and length(place) > 1.0:     # a broken one is at the moon's middle
                self.machines[i] = place
            elif name == 'Machine Eye' and c['SpriteComponent']['size'][0] > 1.4:
                self.whining.add(parent)
            elif name == 'Round' and not (c.get('VisibilityComponent') or {}).get('hidden'):
                self.rounds[i] = (place, c['TransformComponent']['scale'][2] < 0.5)
            elif name.startswith('Heart '):
                self.health += c['SpriteComponent']['tint'][2] > 1.0
            elif name.startswith('Chamber '):
                self.gun += c['SpriteComponent']['tint'][0] > 1.0
            elif name == 'Message':
                self.message = c['TextComponent']['content'] if c['TextComponent']['color'][3] > 0.0 else ''
            elif name == 'Wave Text':
                self.wave = c['TextComponent']['content']

    def pixels_to(self, place):
        """How far the mouse has to go to put the crosshair on @place."""
        to = unit(add(place, self.eye, -1.0))
        turn = math.atan2(dot(to, self.right), dot(to, self.ahead))
        tilt = math.asin(max(-1.0, min(1.0, dot(to, self.up)))) - self.pitch
        by = tuning('RADIANS_PER_PIXEL')
        return turn / by, -tilt / by


class Game(object):
    """One running copy of the package."""

    WATCHED = re.compile(r'Camera|Machine|Machine Eye|Round|Heart \d+|Chamber \d+|Message|Wave Text')

    def __init__(self, package):
        self.package = package
        self.launched = time.time()
        env = dict(os.environ, ORBITUS_AUTOMATION='1', ORBITUS_VALIDATION='1')
        env.pop('ORBITUS_EXIT_AFTER_FRAMES', None)
        self.process = subprocess.Popen([os.path.join(package, NAME + EXE)], cwd=package, env=env,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.eyes = self._connect(60)
        self.log_path = os.path.join(os.path.dirname(self.eyes.endpoint_path), 'engine.log')
        self.names = {}
        self.ticks, self.frame, self.frames_seen = [], 0.007, []
        self.look()

    def _connect(self, seconds):
        until = time.time() + seconds
        while time.time() < until:
            if self.process.poll() is not None:
                raise RuntimeError('the game exited with %s before it answered' % self.process.returncode)
            for path in glob.glob(os.path.join(self.package, 'logs', NAME + '*', 'automation.json')):
                try:
                    with open(path, encoding='utf-8') as f:
                        if json.load(f).get('pid') == self.process.pid:
                            return client.Session(path)
                except (OSError, ValueError, client.TransportError):
                    pass
            time.sleep(0.05)
        raise RuntimeError('the game did not answer in %d s' % seconds)

    def _tick(self, tick):
        """Keeps `frame`, how long a frame lasts here: about 7 ms with the focus
        and 50 without, and input is held for a number of them."""
        now = time.time()
        self.ticks.append((now, tick))
        while len(self.ticks) > 2 and now - self.ticks[1][0] > 0.25:
            self.ticks.pop(0)
        (then, first), span = self.ticks[0], tick - self.ticks[0][1]
        if now - then > 0.2 and span > 0:
            self.frame = (now - then) / span
            self.frames_seen.append(self.frame)

    def look(self):
        """What is watched, at one frame. The list of entities is the last
        look's, so what appeared since is seen on the next."""
        wanted = [i for i, (n, _p) in self.names.items() if self.WATCHED.fullmatch(n)]
        answers = self.eyes.batch([('scene.entities', {})] + [('entity.get', {'entity': i}) for i in wanted]
                                  + [('engine.status', {})])
        if isinstance(answers[0], Exception):
            raise answers[0]
        self._tick(answers.pop()['simulation']['tick'])
        fresh = not self.names
        self.names = {e['id']: (e['name'], e['parent']) for e in answers[0]['entities']}
        got = {i: a['components'] for i, a in zip(wanted, answers[1:]) if not isinstance(a, Exception) and i in self.names}
        return self.look() if fresh else Look(self.names, got)

    def send(self, *steps):
        self.eyes.call('input.send', {'steps': list(steps)})

    def frames(self, seconds):
        return min(560, max(1, int(round(seconds / self.frame))))

    def press(self, key):
        steps = [{'down': key}, {'up': key}]
        self.send(*([{'move': list(CENTRE)}] if key.startswith('Mouse') else []) + steps)

    def turn(self, right, down, then=()):
        """The mouse, by that many pixels, in steps no larger than 400."""
        steps, count = [{'move': list(CENTRE)}], max(1, int(math.ceil(max(abs(right), abs(down)) / 400.0)))
        for i in range(1, count + 1):
            steps.append({'move': [int(round(CENTRE[0] + right * i / count)), int(round(CENTRE[1] + down * i / count))]})
        self.send(*steps + list(then))

    def aim(self, place, then=()):
        self.turn(*self.look().pixels_to(place), then=then)

    def level(self):
        """Look along the ground, neither up nor down."""
        look = self.look()
        self.turn(0.0, look.pitch / tuning('RADIANS_PER_PIXEL'))

    def said(self):
        """What the game's scripts have logged, in order."""
        with open(self.log_path, encoding='utf-8', errors='replace') as f:
            text = f.read()
        mark = text.rfind('(process %d)' % self.process.pid)
        return re.findall(r'\[script\] \S+ \([^)]*\): (.*)', text[mark:])

    def heard(self, start, wanted, seconds=8.0):
        """The first line logged from line @start on that begins with @wanted.
        The log is written out every few seconds, so a line is there some time
        after what it tells of."""
        end = time.time() + seconds
        while True:
            found = next((l for l in self.said()[start:] if l.startswith(wanted)), None)
            if found or time.time() > end:
                return found
            time.sleep(0.1)

    def picture(self, path):
        w, h, rgba = client.read_rgba(self.eyes.call('frame.capture', {'source': 'scene'})['image'])
        write_png(path, w, h, rgba)

    def close(self):
        """Closed, then what the session's log says of the whole run."""
        orbitus_experiment.close_program(self.process, 30)
        return self.process.returncode, session_log.find(os.path.join(self.package, 'logs'), NAME, self.process.pid,
                                                          self.launched)


def write_png(path, w, h, rgba):
    import struct
    import zlib

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data))
    rows = b''.join(b'\0' + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
                chunk(b'IDAT', zlib.compress(rows, 6)) + chunk(b'IEND', b''))


# ---------------------------------------------------------------------------
# The parts
# ---------------------------------------------------------------------------
def alone(name, play, tuned=None, **game_fields):
    """@play in a copy of the package of its own, then its log."""
    def run(args):
        copy = copy_of(args.package, tuned, **game_fields)
        results, game = [], None
        try:
            game = Game(copy)
            try:
                results.append((name,) + play(game))
            except Exception as e:      # told as this part's failure, and the others still play
                results.append((name, False, '%s: %s' % (type(e).__name__, e)))
            if args.pictures:
                os.makedirs(args.pictures, exist_ok=True)
                game.picture(os.path.join(args.pictures, name + '.png'))
        finally:
            if game:
                results.append((name + ' log',) + log_verdict(game, *game.close()))
            shutil.rmtree(os.path.dirname(copy), ignore_errors=True)
        return results
    return run


def level_shot(game, then=()):
    """One round fired along the ground: when. @then follows at once."""
    game.level()
    game.look()
    mark = time.time()
    game.send({'move': list(CENTRE)}, {'down': 'MouseLeft'}, {'up': 'MouseLeft'}, *then)
    return mark


def duck(game, when):
    """Down from a while before @when to a while after, in one hold if it lasts:
    between two a key comes up for a frame, and a round was once there in that
    frame. One is cut short when the game gets the focus while it lasts, since
    its frames are then a seventh as long, so the clock says whether to go on."""
    while time.time() < when - 0.8:
        game.look()                 # for the length of a frame, which a hold is counted in
        time.sleep(0.05)
    while time.time() < when + 0.4:
        game.send({'down': 'LeftCtrl'}, {'wait': game.frames(when + 0.6 - time.time())}, {'up': 'LeftCtrl'})
        game.look()


def play_orbit(game):
    began = level_shot(game)
    duck(game, began + LAP)
    look = game.look()
    told = game.heard(0, 'lap 1')
    if not told:
        return False, 'no lap was made: %s' % game.said()
    after, off, height = map(float, re.match(r'lap 1: after (\S+) s, (\S+) from where it was fired, at (\S+)', told).groups())
    return (abs(after - LAP) < 0.05 * LAP and off < 1.0 and abs(height - tuning('ORBIT_HEIGHT')) < 0.1 and look.health == 3
            and look.gun == 11, '%s; ducked, with %d health and %d rounds' % (told, look.health, look.gun))


def play_falls(game):
    """After its last lap it lies where it was fired from, and is had back."""
    began, laps = level_shot(game), int(tuning('TIRES_AFTER'))
    for lap in range(1, laps + 1):
        duck(game, began + lap * LAP)
    time.sleep(0.4)
    look, told = game.look(), game.heard(0, 'lap %d' % laps)
    flying = [p for p, lying in look.rounds.values() if not lying]
    return (bool(told) and not flying and look.gun == 12 and look.health == 3,
            '%s; %d in flight, %d rounds in the gun' % (told or game.said(), len(flying), look.gun))


def play_stood(game):
    level_shot(game)
    time.sleep(LAP + 0.7)
    look, told = game.look(), game.heard(0, 'hurt')
    return (bool(told) and 'their own' in told and look.health == 2 and look.gun == 12,
            '%s; %d health, and the round at their feet makes %d' % (told, look.health, look.gun))


def play_jumped(game):
    """In the air from 0.28 s to 0.75 s after, high enough."""
    began = level_shot(game)
    time.sleep(max(0.0, began + LAP - 0.62 - time.time()))
    game.press('Space')
    time.sleep(1.4)
    look, told = game.look(), game.heard(0, 'lap 1')
    return bool(told) and look.health == 3, '%s; %d health' % (told or game.said(), look.health)


def play_caught(game):
    began = level_shot(game)
    game.turn(math.pi / tuning('RADIANS_PER_PIXEL'), 0.0)
    time.sleep(max(0.0, began + LAP - 0.3 - time.time()))
    game.press('MouseRight')
    time.sleep(0.8)
    look, told = game.look(), game.heard(0, 'caught')
    return (bool(told) and 'their own' in told and look.health == 3 and look.gun == 12,
            '%s; %d health, %d rounds' % (told or game.said(), look.health, look.gun))


def play_target(game):
    game.look()
    machine = list(game.look().machines.values())[0]
    game.aim(add(machine, unit(machine), 1.1), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    time.sleep(1.0)
    look, told = game.look(), game.heard(0, 'broken')
    return told == 'broken: a lantern by the player' and not look.machines, '%s; %d machines left' % (told, len(look.machines))


def play_own(game):
    """Any way round a ball comes back to where it began, so one that never
    moves is always behind its own gun. In a copy where the first hit is the
    only one the player takes, so what follows it flies on."""
    told = game.heard(0, 'broken', 30.0)
    return told == 'broken: a lantern by its own round', told or 'none broke in 30 s: %s' % game.said()


def play_walker(game):
    """From the front its shield stops a round. Turned away from and fired at
    the far side of the sky, it is broken from behind: about a lap later."""
    walker = list(game.look().machines.values())[0]
    game.aim(add(walker, unit(walker), 1.1), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    stopped = game.heard(0, 'stopped')
    look = game.look()
    if not stopped or not look.machines or look.health < 1:
        return False, 'the shot at its face: %s; %d machines' % (stopped, len(look.machines))
    walker = list(look.machines.values())[0]
    behind = add(look.eye, bearing(look.up, unit(walker)), -10.0)
    game.aim(behind, [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    told = game.heard(0, 'broken', LAP + 6.0)
    return told == 'broken: a walker by the player', '%s; then fired the other way: %s' % (stopped, told)


def play_tick(game):
    """Fired at along the ground, twice over it: going, and coming back a lap
    later. Then aimed at."""
    began = level_shot(game)
    duck(game, began + LAP)
    lap, look = game.heard(0, 'lap 1'), game.look()
    if not lap or len(look.machines) != 1:
        return False, 'a level shot: %s; %d machines' % (lap or game.said(), len(look.machines))
    tick = list(look.machines.values())[0]
    game.aim(add(tick, unit(tick), 0.3), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    told = game.heard(0, 'broken')
    return told == 'broken: a tick by the player', '%s, over it; then aimed at: %s' % (lap, told)


def play_leap(game):
    told = game.heard(0, 'hurt', 15.0)
    return bool(told) and 'leap' in told, told or 'not hurt in 15 s: %s' % game.said()


def play_scythe(game):
    """Crouched for the first, which hits. Jumped for those after, which do not. In
    a copy where none lasts long enough to come round on top of the next."""
    until, hurt = time.time() + 15.0, None
    while time.time() < until and not hurt:
        game.send({'down': 'LeftCtrl'}, {'wait': game.frames(0.6)}, {'up': 'LeftCtrl'})
        game.look()
        hurt = next((l for l in game.said() if l.startswith('hurt')), None) or (game.look().health < 3 and game.heard(0, 'hurt'))
    if not hurt or 'scythe' not in hurt:
        return False, 'crouched for 15 s: %s' % (hurt or game.said())
    health, last, jumps, until = game.look().health, {}, [], time.time() + 30.0
    while time.time() < until and (len(jumps) < 3 or time.time() < jumps[-1] + 1.0):
        look = game.look()
        now = {i: (length(add(p, look.eye, -1.0)), look.at) for i, (p, lying) in look.rounds.items() if not lying}
        for i, (far, at) in now.items():
            pace = (last[i][0] - far) / (at - last[i][1]) if i in last and at > last[i][1] else 0.0
            if pace > 5.0 and far / pace < 0.55 and (not jumps or look.at > jumps[-1] + 1.1):
                game.press('Space')
                jumps.append(look.at)
        last = now
        if look.health < health:
            return False, '%s; jumped, and hurt all the same: %s' % (hurt, game.said()[-3:])
        time.sleep(0.02)
    return len(jumps) == 3, 'crouched: %s; jumped, and %d went by underneath' % (hurt, len(jumps))


def play_magpie(game):
    """One round into the ground out of reach, which it takes. Then after it on
    foot, and a hand put out."""
    look = game.look()
    there = add(scaled(look.up, RADIUS), look.ahead, 11.0)
    game.aim(scaled(unit(there), RADIUS), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    taken = game.heard(0, 'taken', 20.0)
    if not taken:
        return False, 'it took nothing: %s; %s' % (game.look().rounds, game.said())
    until = time.time() + 45.0
    while time.time() < until:
        look = game.look()
        if not look.machines:
            break
        place = list(look.machines.values())[0]
        chest, far = add(place, unit(place), 1.1), walk(unit(place), look.up)
        then = [{'down': 'MouseRight'}, {'up': 'MouseRight'}] if far < 2.0 else []
        game.aim(chest, then + [{'down': 'W'}, {'wait': game.frames(0.5)}, {'up': 'W'}])
    told, look = game.heard(0, 'seized'), game.look()
    return told == 'seized: a magpie' and look.gun == 12, '%s; run after: %s, and %d rounds in the gun' % (taken, told, look.gun)


def play_ears(game):
    """A round fired, and stepped aside from, so that it goes by on the left from
    behind; then on the right from ahead; then across. `listen.told` hears the
    recording and nothing else, and is held here against where the round was."""
    seconds, path = 18.5, os.path.join(game.package, 'heard.f32')
    game.level()
    tape = listen.Tape(game.process.pid, seconds, path)
    time.sleep(0.4)
    began, seen, turns = level_shot(game), [], [LAP + 2.2, 2 * LAP + 2.0]
    game.send({'down': 'D'}, {'wait': game.frames(1.0)}, {'up': 'D'})
    while time.time() < began + 3 * LAP - 0.5:
        if turns and time.time() > began + turns[0]:
            game.turn((math.pi if len(turns) == 2 else math.pi / 2) / tuning('RADIANS_PER_PIXEL'), 0.0)
            turns.pop(0)
        look = game.look()
        flying = [p for p, lying in look.rounds.values() if not lying]
        if flying:
            to = add(flying[0], look.eye, -1.0)
            seen.append((look.at, dot(unit(to), look.right), dot(unit(to), look.way), length(to)))
        time.sleep(0.02)
    first, left, right = tape.finish()
    late = listen.onset(left, began - first)
    if late is None:
        return False, 'the shot was not heard'
    side, sides, front, fronts, loud, near = 0, 0, 0, 0, [], []
    for at, balance, level, bright in listen.told(left, right):
        # After the shot and the steps have died away. What is heard is as old
        # as the shot was when it was.
        when = first + at - late
        if when < began + 2.0 or not seen or when > seen[-1][0]:
            continue
        _, across, ahead, far = min(seen, key=lambda s: abs(s[0] - when))
        # On the far side of the moon it is faint, and all of it is as faint.
        if far < 80.0:
            loud.append(level)
            near.append(-far)
        if far < 30.0 and abs(across) > 0.4:
            sides += 1
            side += (balance > 0.0) == (across > 0.0)
        if far < 30.0 and abs(ahead) > 0.5:
            fronts += 1
            front += (bright > listen.BRIGHT) == (ahead > 0.0)
    if not sides or not fronts:
        return False, 'nothing to judge by: %d moments heard, %d seen' % (len(loud), len(seen))
    distance = listen.agreement(loud, near)
    return (side >= 0.95 * sides and distance > 0.9 and front >= 0.9 * fronts and late < 0.2,
            'by ear alone: the side right %d times of %d, ahead or behind %d of %d, and louder as it is nearer (%.2f of 1); '
            'a shot is heard after %d ms' % (side, sides, front, fronts, distance, late * 1e3))


def play_lost(game):
    told = game.heard(0, 'run: lost', 75.0)
    if not told:
        return False, 'not lost in 75 s: %s' % game.said()
    look = game.look()
    message = look.message
    time.sleep(1.2)
    game.press('MouseLeft')
    time.sleep(0.5)
    again = game.look()
    return ('BROKEN' in message and look.health == 0 and again.health == 3 and again.gun == 12 and not again.machines,
            '%s; message %r; fired: %d health, %d rounds, %d machines' % (
                told, message, again.health, again.gun, len(again.machines)))


class Bot(object):
    """Aims at the nearest machine, ducks what comes, and goes for its rounds. It
    turns its back on a walker and fires, then sees to the others for a lap."""

    def __init__(self, game):
        self.game = game
        self.last = None
        self.sent = {}          # when a round was last sent round to each walker
        self.dodged = 0.0       # when it last stepped out of a line
        self.side = 'D'

    def ducks(self, look):
        """Whether a round will be here within half a second."""
        if self.last is None:
            return False
        for i, (place, lying) in look.rounds.items():
            before = self.last.rounds.get(i)
            if lying or before is None or before[1]:
                continue
            step = add(place, before[0], -1.0)
            pace = length(step) / max(0.001, look.at - self.last.at)
            if pace < 5.0 or pace > 90.0:
                continue
            to = add(look.eye, place, -1.0)
            ahead = dot(to, unit(step))
            aside = length(add(to, unit(step), -ahead))
            if 0.0 < ahead < pace * 0.5 + 3.0 and aside < 3.0:
                return True
        return False

    def step(self):
        game, look = self.game, self.game.look()
        keys, aim, fire = [], None, False
        now = time.time()
        due = [i for i in look.machines if i not in look.walkers or now - self.sent.get(i, 0.0) > LAP + 0.5]
        near = min(due, key=lambda i: walk(unit(look.machines[i]), look.up)) if due else None
        lying = [p for p, down in look.rounds.values() if down]
        fetch = min(lying, key=lambda p: walk(unit(p), look.up)) if lying and look.gun < 12 else None
        if near and look.gun:
            place = add(look.machines[near], unit(look.machines[near]), 0.3 if near in look.ticks else 1.0)
            far = length(add(place, look.eye, -1.0))
            if self.last and near in self.last.machines:
                moved = add(look.machines[near], self.last.machines[near], -1.0)
                lead = (far / (2 * math.pi * RADIUS / LAP) + 2 * game.frame) / max(0.01, look.at - self.last.at)
                place = add(place, moved, min(6.0, lead))
            aim, fire = place, far < (12.0 if near in look.ticks else 22.0)
            keys = ['W'] if far > 18.0 else ['S'] if near in look.ticks and far < 9.0 else []
            if near in look.walkers and fire:
                aim = add(look.eye, bearing(look.up, unit(look.machines[near])), -10.0)
                keys = []
                self.sent[near] = now
        elif fetch:
            aim = add(fetch, unit(fetch), 0.4)
            keys = ['W']
        if any(now - at < LAP and i in look.machines for i, at in self.sent.items()) and 'W' in keys and look.gun:
            keys = []               # stays on the line its round is coming back along
        if self.ducks(look):
            keys = ['LeftCtrl']
        # An eye swells for the last half of its warning. Moving until the shot is
        # past is what makes it miss: a machine aims at where you are as it fires.
        # The other side the next time, which keeps to the line of what was sent.
        elif now - self.dodged > 1.2 and any(walk(unit(look.machines[i]), look.up) < 20.0 for i in look.whining & set(look.machines)):
            self.dodged = now
            self.side = 'A' if self.side == 'D' else 'D'
            keys, fire = [self.side], False
        self.last = look
        steps = [{'down': k} for k in keys]
        if aim:
            right, down = look.pixels_to(aim)
            steps += [{'move': list(CENTRE)}, {'move': [int(CENTRE[0] + max(-900, min(900, right))), int(CENTRE[1] + max(-500, min(500, down)))]}]
            if near in self.sent and self.sent[near] == now and abs(right) >= 900:
                self.sent[near] = 0.0       # not round yet
            if fire and abs(right) < 900:
                steps += [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}]
        steps += [{'wait': game.frames(0.35 if 'LeftCtrl' in keys else 0.70 if self.side in keys else 0.12)}] + [{'up': k} for k in keys]
        game.send(*steps)


def play_waves(game, seconds=130.0, wanted=3):
    bot, end, runs = Bot(game), time.time() + seconds, 0
    while time.time() < end:
        bot.step()
        said = game.said()
        if any(l.startswith('wave %d: gone' % wanted) for l in said):
            broken = [l for l in said if l.startswith('broken')]
            return True, '%d machines broken, %d of them by machines, hurt %d times, %d runs lost first' % (
                len(broken), sum('player' not in l for l in broken), sum(l.startswith('hurt') for l in said), runs)
        lost = sum(l.startswith('run: lost') for l in said)
        if lost > runs:
            runs = lost
            time.sleep(1.2)
            game.press('MouseLeft')
            bot.last = None
    return False, 'wave %d was not over in %d s: %s' % (wanted, seconds, said[-12:])


TRIAL_GAMES, TRIAL_PACE, TRIAL_SECONDS = 4, 12.0, 600.0


def soak(args):
    """Several games that play themselves, and what their waves add up to."""
    def play_trial(game):
        # A game whose scripts stopped says nothing more, and is not waited for.
        waves, heard, since = [], 0, time.time()
        while time.time() < since + 20.0:
            time.sleep(1.0)
            said = game.said()
            if len(said) > heard:
                heard, since = len(said), time.time()
            waves = [tuple(map(float, re.match(r'trial: wave (\S+) took (\S+) s and hurt (\S+), at (\S+)', l).groups()))
                     for l in said if l.startswith('trial')]
            if waves and waves[-1][3] >= TRIAL_SECONDS:
                break
        every.append(waves)
        stuck = [l for l in said if l.startswith('stuck')]
        return (bool(waves) and waves[-1][3] >= TRIAL_SECONDS and not stuck,
                '%d waves in %.0f s of play, the longest %.0f s; %s' % (
                    len(waves), waves[-1][3] if waves else 0, max([w[1] for w in waves] or [0]), '; '.join(stuck[:3]) or 'no machine stuck'))
    every, results = [], []
    with ThreadPoolExecutor(TRIAL_GAMES) as pool:
        for told in pool.map(lambda n: alone('soak %d' % n, play_trial, seed=n, trial=TRIAL_PACE)(args), range(1, TRIAL_GAMES + 1)):
            results += told
    # In fives: what a wave is made of is drawn, so three of them from four games
    # do not tell it from luck. Fives came out in this order in three sets of five games.
    spans = ((1, 5), (6, 10), (11, 15))
    rates = []
    for low, high in spans:
        those = [w for waves in every for w in waves if low <= w[0] <= high]
        rates.append(sum(w[2] for w in those) / max(1, len(those)))
    results.append(('harder', all(a < b for a, b in zip(rates, rates[1:])), 'times hurt in a wave: ' + ', '.join(
        '%.1f in waves %d to %d' % (rate, low, high) for rate, (low, high) in zip(rates, spans))))
    return results


# What a copy with other numbers in it says of itself.
CHANGED = re.compile(r'Package: \d+ of \d+ files differ from its manifest')


def log_verdict(game, code, session):
    seen = sorted(game.frames_seen) or [0.0]
    if session is None:
        return False, 'the game did not close'
    findings = session.errors + session.validation_warnings
    warnings = [e for e in session.entries if e[1] == 'warning' and 'Automation is ON' not in e[2]
                and not session_log.is_environment(e[2]) and not CHANGED.match(e[2])]
    return (code == 0 and not findings and session.summary_clean() and session.shutdown_complete,
            'left with %s; %d errors, %d validation warnings, %d other warnings%s; frames of %.1f ms' % (
                code, len(session.errors), len(session.validation_warnings), len(warnings),
                '; first: ' + (findings or warnings)[0][2].splitlines()[0][:150] if findings or warnings else '',
                seen[len(seen) // 2] * 1e3))


# ---------------------------------------------------------------------------
def orbcook(build):
    return os.path.join(build, 'bin', 'orbcook' + EXE)


def told_of(done, what):
    lines = (done.stdout + done.stderr).splitlines()
    told = [l for l in lines if '[failed]' in l] or [l for l in lines if l.startswith('orbcook: %s ' % what)]
    return done.returncode == 0, '; '.join(told) or 'orbcook exited %d' % done.returncode


def export(build, out):
    return told_of(subprocess.run(
        [orbcook(build), '--export', '--build', build, '--content', os.path.join(PROJECT, 'assets'), '--scene', SCENE,
         '--title', TITLE, '--width', '1280', '--height', '720', '--out', out], cwd=PROJECT, capture_output=True, text=True),
        'export')


def smoke(args):
    return [('smoke',) + told_of(subprocess.run([orbcook(args.build), '--smoke-test', args.package, '--frames', '300'],
                                                capture_output=True, text=True), 'smoke-test')]


# The longest first, so the short ones fill in beside them.
PARTS = {
    'soak': soak,
    'waves': alone('waves', play_waves, seed=7),
    'lost': alone('lost', play_lost, seed=7, firstPause=0.5),
    'own': alone('own', play_own, {'MACHINE_RUN': 0.0, 'SAFE_SECONDS': 1000.0}, quiet='true', target=14.0, wakes='true'),
    'orbit': alone('orbit', play_orbit, quiet='true'),
    'stood': alone('stood', play_stood, quiet='true'),
    'jumped': alone('jumped', play_jumped, quiet='true'),
    'caught': alone('caught', play_caught, quiet='true'),
    'target': alone('target', play_target, quiet='true', target=10.0),
    'walker': alone('walker', play_walker, quiet='true', target=14.0, targetKind=2),
    'tick': alone('tick', play_tick, quiet='true', target=9.0, targetKind=3),
    'leap': alone('leap', play_leap, quiet='true', target=12.0, targetKind=3, wakes='true'),
    'scythe': alone('scythe', play_scythe, {'MACHINE_ROUND_LASTS': 8.0}, quiet='true', target=20.0, targetKind=4, wakes='true'),
    'magpie': alone('magpie', play_magpie, quiet='true', target=16.0, targetKind=5, wakes='true'),
    'falls': alone('falls', play_falls, quiet='true'),
    'ears': alone('ears', play_ears, quiet='true'),
    'smoke': smoke,
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--build', default=os.path.join(HOME, 'build-windows' if os.name == 'nt' else 'build-linux'))
    parser.add_argument('--package', default=os.path.join(PROJECT, 'packages', NAME))
    parser.add_argument('--no-export', action='store_true')
    parser.add_argument('--only', choices=list(PARTS), action='append')
    parser.add_argument('--pictures', metavar='DIR', help='a picture of the end of each part, there')
    parser.add_argument('--jobs', type=int, default=5, help='how many games to play at once')
    args = parser.parse_args(argv)
    started, results = time.time(), []

    def tell(name, ok, evidence):
        results.append((name, ok))
        print('%s %s: %s' % ('PASS' if ok else 'FAIL', name, evidence), flush=True)
    if not args.no_export:
        tell('export', *export(args.build, args.package))
        if not results[0][1]:
            return 1
    parts = list(args.only or PARTS)
    if 'ears' in parts and not listen.can():
        parts.remove('ears')
        print('SKIP ears: it needs Windows and g++', flush=True)
    with ThreadPoolExecutor(args.jobs) as pool:
        for run in as_completed([pool.submit(PARTS[p], args) for p in parts if p != 'ears']):
            for told in run.result():
                tell(*told)
    # On its own: beside four other games it heard 81 moments of 292.
    if 'ears' in parts:
        for told in PARTS['ears'](args):
            tell(*told)
    failed = [r[0] for r in results if not r[1]]
    print('%d of %d passed in %.0f s%s' % (len(results) - len(failed), len(results), time.time() - started,
                                           '; failed: ' + ', '.join(failed) if failed else ''))
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())

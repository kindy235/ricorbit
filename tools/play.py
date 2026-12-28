#!/usr/bin/env python3
"""Export the game, then play the package and say what it did.

    python tools/play.py                  # export, then smoke-test and play it
    python tools/play.py --no-export      # play the last export again
    python tools/play.py --only orbit     # one part of it
    python tools/play.py --software       # where the processor draws: a Linux with no GPU

Each part plays a copy of the package of its own. Those that play as a person does
have the focus, one after another, and those that only watch run behind them:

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
- **lost**: a player who does nothing loses, is shown how far they came, and begins again.
- **hole**: down in a crater a round passes over without ducking, and one fired
  into its wall comes to lie at its bottom.
- **wall**: nor does a slow frame carry a round through that wall: the rules by
  themselves, stepped at 144 to 20 frames a second.
- **level**: a level shot flies as high whatever the frame rate, and not over anybody's
  head. The rules by themselves.
- **feet**: what hits somebody falls where they stand, whatever the frame rate, and is
  theirs. The rules by themselves.
- **stone**: a round fired at a monolith is turned, comes back to its other side a
  lap later, is turned again, and finds whoever fired it after two.
- **night**: a machine in reach by day sees nobody in the dark, until they fire.
- **cover**: nor anybody behind a monolith, until they step out.
- **fast**: 144 frames a second at 1920 x 1080, in as full a wave as there is, and in
  a deathmatch.
- **ears**: a round goes round, and which side it is on, how far and whether
  ahead or behind are told from a recording of the game alone. Windows only.
- **beyond**: in a deathmatch, a level shot at a rival over the horizon is worth two,
  puts the light over whoever fired it, and their own round costs them one. The
  rival's name is not shown until they can be seen.
- **down**: three shots at one in sight are a point each, and break them. The first two
  rounds are theirs by then, since what hits somebody falls at their feet. All they
  held but three lies there, and they are back, whole, far from anybody, with none
  taken from where the player stands.
- **keys**, **mouse**, **gamepad**: every screen, by each of the three. The title, with
  a match behind it; the credits; the waves; the pause, which holds everything still; the
  controls; the settings, which change what they say they do; back to the title; a deathmatch.
- **told**: a corner of the screen says what to press for what has not been done yet, and
  each goes as it is done: a catch when something was caught, and not when a hand was put
  out. It says nothing the next time the game is started.
- **kept**: what was set is there the next time the game is started, and so is the
  best run.
- **sight**: a rival fires at somebody in the light, not at one in the dark or behind
  a monolith, and at one in the dark who has fired. The rules by themselves.
- **match**: a deathmatch plays to its summary with no player, three at once: what the
  screen says is what the hits add up to, no round is lost or made, nobody is stuck,
  everybody hits and catches, and the rounds that went round matter.
- **waves**: a bot plays, and has to see the third wave gone.
- **soak**: the game plays itself, several games at once and many times as fast,
  for ten minutes of each: no machine may be stuck, and later waves have to hurt
  more than earlier ones.
- **smoke**: `orbcook --smoke-test`, 300 frames from a copy of the package.

What is seen is the game's own state, through the automation API, and what its
scripts log. What is expected is worked out here from tuning.as. It needs a
display, a Vulkan device, and an Orbitus source tree built in Release: `--build`
names the tree, `$ORBITUS_HOME/build-windows` by default, or `build-linux`.

**With `--software` the game is played in slow motion.** Where Mesa's lavapipe draws, a
frame takes a tenth of a second, and no rule here was written for that, nor is it a
frame rate anybody plays at. So its time passes at an eighth of its pace, this script's
clock with it, and a frame is again as long as on a GPU. The window is small and the sun
throws no shadow, which is half of what a frame costs there. `smoke` alone has the game
as it is. `fast` and `ears` are not judged. It takes about 11 min.

**Leave the mouse alone on Windows** for the four minutes the parts with the focus take:
their windows hear it too. One that failed while it was used says so.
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
import time as clock
from concurrent.futures import ThreadPoolExecutor, as_completed

from orbitus import HOME, PROJECT, client
import listen
import moon_map
import orbitus_experiment
import session_log

NAME = 'Ricorbit'
SCENE = 'assets/scenes/moon.orbscene'
EXE = '.exe' if os.name == 'nt' else ''
CENTRE = (640, 360)
SLOWER = 8.0        # with --software


class Time(object):
    """The clock every part goes by: seconds of the game's time, which with --software
    pass more slowly than the world's."""
    slower = 1.0

    def time(self):
        return clock.time() / self.slower

    def sleep(self, seconds):
        clock.sleep(seconds * self.slower)


time = Time()


tuning = moon_map.tuning
RADIUS = tuning('RADIUS')
LAP = tuning('LAP')


def copy_of(package, tuned=None, **game):
    """A copy of the package. @tuned are numbers of tuning.as to change, and
    @game the fields of the scene's Game to set."""
    copy = os.path.join(tempfile.mkdtemp(prefix='ricorbit-'), NAME)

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
    game = dict({'straight': 'true'}, **game)
    script['properties'] = [p for p in script['properties'] if p['name'] not in game] + [
        {'name': k, 'value': str(v)} for k, v in game.items()]
    if time.slower > 1.0:
        next(e for e in scene['entities'] if e['name'] == 'Sun')['components']['DirectionalLightComponent']['castShadows'] = False
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(scene, f)
    if time.slower > 1.0:
        # Where the screens are gone through, a mouse has to find a choice in it.
        wide = 320 if game['straight'] == 'false' else 160
        change_window(copy, width=wide, height=wide * 9 // 16)
        # Not where the game plays itself: that counts its own steps, and never comes here.
        patch(copy, 'game.as', 'time::scale = screens.paused ? 0.0f : 1.0f;', 'time::scale = screens.paused ? 0.0f : %.4ff;' % (1.0 / time.slower))
    path = os.path.join(copy, 'assets', 'scripts', 'tuning.as')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    for name, value in (tuned or {}).items():
        text, made = re.subn(r'(\b%s = )[\d.]+' % name, lambda m: m.group(1) + str(value), text)
        assert made == 1, name
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return copy


def change_window(copy, **to):
    path = os.path.join(copy, 'game.json')
    with open(path, encoding='utf-8') as f:
        settings = json.load(f)
    settings['window'].update(to)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(settings, f)
    return copy


def patch(copy, script, old, new):
    """In a copy of the package, @old in one of its scripts as @new."""
    path = os.path.join(copy, 'assets', 'scripts', script)
    with open(path, encoding='utf-8') as f:
        text = f.read()
    assert text.count(old) == 1, old
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text.replace(old, new))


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
            elif name in ('Machine', 'Rival') and length(place) > 1.0:     # a broken one is at the moon's middle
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

    WATCHED = re.compile(r'Camera|Machine|Rival|Machine Eye|Round|Heart \d+|Chamber \d+|Message|Wave Text')

    def __init__(self, package, **environment):
        self.package = package
        self.launched = clock.time()        # the log's own clock
        env = dict(dict(os.environ, ORBITUS_AUTOMATION='1', ORBITUS_VALIDATION='1',
                        ORBITUS_USER_DATA=os.path.join(package, 'user')), **environment)
        env.pop('ORBITUS_EXIT_AFTER_FRAMES', None)
        self.process = subprocess.Popen([os.path.join(package, NAME + EXE)], cwd=package, env=env,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.eyes = self._connect(60)
        self.log_path = os.path.join(os.path.dirname(self.eyes.endpoint_path), 'engine.log')
        self.names = {}
        self.ticks, self.frame, self.frames_seen = [], 0.007 * time.slower, []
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
        for _ in range(4):
            look = self.look()
            if abs(look.pitch) < 0.01:
                break
            self.turn(0.0, look.pitch / tuning('RADIANS_PER_PIXEL'))

    def words(self, pattern):
        return dict(self.texts(pattern))

    def names_shown(self):
        """Of the rivals, those with their name over them."""
        return [said for _, said in self.texts('Figure Name') if said]

    def texts(self, pattern):
        """Each text whose name matches, and what it says, or None where it is hidden."""
        listed = [e for e in self.eyes.call('scene.entities', {})['entities'] if re.fullmatch(pattern, e['name'])]
        got = self.eyes.batch([('entity.get', {'entity': e['id']}) for e in listed])
        return [(e['name'], None if (a['components'].get('VisibilityComponent') or {}).get('hidden') else a['components']['TextComponent']['content'])
                for e, a in zip(listed, got) if not isinstance(a, Exception)]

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

    pictures = None     # where to keep them, when they are wanted
    shown = False       # one was, so the end needs none, and may be the game's own

    def show(self, what):
        """A picture in the middle of a part, when pictures are wanted."""
        if self.pictures:
            self.shown = True
            self.picture('%s %s.png' % (self.pictures, what))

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
# These wait for what happens, and act at most once. They run behind the others, in
# windows that open without the focus: here one that has lost it gets 20 frames a
# second instead of 144, and a check that ducks, chases or aims fails there now and
# then.
BEHIND = ('soak', 'match', 'wall', 'level', 'feet', 'sight', 'smoke', 'lost', 'own', 'stood', 'leap', 'stone', 'beyond', 'down', 'kept')
UNSEEN = {'SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN': '1'}


def alone(name, play, tuned=None, patches=(), **game_fields):
    """@play in a copy of the package of its own, then its log."""
    def run(args):
        copy = copy_of(args.package, tuned, **game_fields)
        for each in patches:
            patch(copy, *each)
        results, game, began = [], None, clock.time()
        try:
            game = Game(copy, **(UNSEEN if name.split()[0] in BEHIND else {}))
            if args.pictures:
                os.makedirs(args.pictures, exist_ok=True)
                game.pictures = os.path.join(args.pictures, name)
            try:
                results.append((name,) + play(game))
            except Exception as e:      # told as this part's failure, and the others still play
                results.append((name, False, '%s: %s' % (type(e).__name__, e)))
            if not results[0][1] and touched(began):
                results[0] = (name, False, 'SOMEBODY USED THE MOUSE OR THE KEYS MEANWHILE, so play it again. ' + results[0][2])
            if args.pictures and not game.shown:
                game.picture(game.pictures + '.png')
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
    # Turning as it runs, and in strides of many frames: at the 20 a second a window
    # behind another gets, one that stops to look and turn is outrun. Within reach
    # of the stride the hand goes out again and again.
    until = time.time() + 45.0
    while time.time() < until:
        look = game.look()
        if not look.machines:
            break
        place = list(look.machines.values())[0]
        far, (right, down) = walk(unit(place), look.up), look.pixels_to(add(place, unit(place), 1.1))
        stride, again = max(0.4, 20 * game.frame), tuning('CATCH_AGAIN') + 0.05
        grasp = [{'down': 'MouseRight'}, {'up': 'MouseRight'}, {'wait': game.frames(again)}] * int(1 + stride / again) if far < 4.0 else [
            {'wait': game.frames(1.0 if far > 7.0 else stride)}]
        game.send({'move': list(CENTRE)}, {'down': 'W'},
                  {'move': [int(CENTRE[0] + max(-600, min(600, right))), int(CENTRE[1] + max(-350, min(350, down)))]},
                  *grasp + [{'up': 'W'}])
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


def play_beyond(game):
    """One still rival, 33 m ahead: 14 m past where the ground hides them."""
    named = game.names_shown()
    time.sleep(tuning('SAFE_AT_FIRST'))
    level_shot(game)
    first = game.heard(0, 'hit') or ''
    time.sleep(0.3)
    row, tally = game.words(r'(Points|Name) 1'), game.words('Tally')
    lit = [e for e in game.eyes.call('scene.entities', {})['entities'] if e['name'] == 'Lead Light']
    light = game.eyes.call('entity.get', {'entity': lit[0]['id']})['components']
    look = game.look()
    over = walk(unit(light['TransformComponent']['translation']), look.up) if not (light.get('VisibilityComponent') or {}).get('hidden') else None
    # Then one that nothing stands in the way of, and no ducking.
    side = cross(look.ahead, look.up)
    ways = [add(scaled(look.ahead, math.cos(a)), side, math.sin(a)) for a in (i * math.pi / 24 for i in range(6, 43))]
    clear = next(w for w in ways if not moon_map.route(look.up, w))
    game.aim(add(look.eye, clear, 10.0), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    time.sleep(LAP + 0.7)
    own = game.heard(0, 'hit: YOU by YOU') or ''
    after = game.words(r'(Points|Name) 1')
    return (re.match(r'hit: VESTA by YOU from 3[1-4]\S* m, 2 to make 2, health 2', first) is not None and row == {'Points 1': '2', 'Name 1': 'YOU'}
            and tally['Tally'].startswith('VESTA, FROM 3') and over is not None and over < 0.5 and not named
            and re.match(r'hit: YOU by YOU from 3\S* m, -1 to make 1, health 2', own) is not None and after == {'Points 1': '1', 'Name 1': 'YOU'},
            '%s; the screen says %s, the light %s; names shown over the horizon: %d; then %s, and %s' % (
                first or game.said(), row, 'over them' if over is not None and over < 0.5 else 'is not', len(named), own or 'nothing', after))


def play_down(game):
    """One still rival, 10 m ahead, who stands 40 m and more from everybody else."""
    look = game.look()
    place = unit(add(scaled(look.up, math.cos(10.0 / RADIUS)), look.ahead, math.sin(10.0 / RADIUS)))
    names = game.names_shown()
    kept = int(tuning('KEPT_WHEN_DOWN'))
    time.sleep(tuning('SAFE_AT_FIRST'))
    for shot in range(3):
        game.aim(scaled(place, RADIUS + 1.1), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
        time.sleep(tuning('SAFE_SECONDS') + 0.5)
    told = game.heard(0, 'down') or ''
    look = game.look()
    near = [p for p, lying in look.rounds.values() if lying and walk(unit(p), place) < 5.0]
    back = game.heard(0, 'back') or ''
    hits = [l for l in game.said() if l.startswith('hit')]
    came = re.match(r'back: VESTA with (\d+), (\S+) m from anybody', back)
    fell = int(tuning('ROUNDS_EACH')) + 2 - kept
    return (len(hits) == 3 and all(', 1 to make %d, health %d' % (i + 1, 2 - i) in l for i, l in enumerate(hits)) and names == ['VESTA']
            and told == 'down: VESTA, and %d rounds fell' % fell and len(near) == fell + 1 and bool(came) and int(came.group(1)) == kept and float(came.group(2)) > 26.0,
            '%d hits, a point each; %s, %d lie there; %s' % (len(hits), told or game.said(), len(near), back or 'not back'))


# -- The screens --------------------------------------------------------------
class Hand(object):
    """Whoever goes through the screens, with one of the three. `go` is to the choice of
    that name on the screen that is up, and `choose` it."""
    WAYS = {'keys': ('Up', 'Down', 'Left', 'Right', 'Enter', 'Escape', 'Escape'),
            'gamepad': ('GamepadDpadUp', 'GamepadDpadDown', 'GamepadDpadLeft', 'GamepadDpadRight', 'GamepadSouth', 'GamepadEast', 'GamepadStart')}

    SCREENS = ('Title', 'Pause', 'Controls', 'Settings', 'Credits', 'Ending', 'Screen')

    def __init__(self, game, by):
        self.game, self.by = game, by
        self.up, self.down, self.left, self.right, self.yes, self.back, self.stop = self.WAYS['keys' if by == 'mouse' else by]

    def press(self, key):
        # A key held for 0.4 s goes on by itself, and the interface has no slow motion:
        # where the processor draws, two frames are longer than that.
        held = [{'wait': 2}] if time.slower == 1.0 else []
        self.game.send({'down': key}, *held, {'up': key}, {'wait': 3})

    def entities(self):
        listed = self.game.eyes.call('scene.entities', {})['entities']
        names = {e['id']: (e['name'], e['parent']) for e in listed}

        def path(i):
            name, parent = names[i]
            return name if parent not in names else path(parent) + '/' + name
        return {path(i): i for i in names if path(i).split('/')[0] in self.SCREENS}

    def get(self, path):
        return self.game.eyes.call('entity.get', {'entity': self.entities()[path]})['components']

    def screens(self):
        there = self.entities()
        return {name for name in self.SCREENS
                if not (self.game.eyes.call('entity.get', {'entity': there[name]})['components'].get('VisibilityComponent') or {}).get('hidden')}

    def box(self, path):
        """Where an element is in the window, left, top, wide and high: from the corners and
        the stacks it is under, which is all these screens are made of. They are laid out
        for one 720 high, and grow and shrink with it."""
        names, there, left, top = path.split('/'), list(self.entities()), 0.0, 0.0
        with open(os.path.join(self.game.package, 'game.json'), encoding='utf-8') as f:
            by = json.load(f)['window']['height'] / 720.0
        for n in range(2, len(names) + 1):
            here, above = '/'.join(names[:n]), '/'.join(names[:n - 1])
            rect, stack = self.get(here)['UIRectComponent'], self.get(above).get('UIStackComponent')
            wide, high = (b - a for a, b in zip(rect['offsetMin'], rect['offsetMax']))
            if stack:
                top += [p for p in there if p.rpartition('/')[0] == above].index(here) * (high + stack['spacing'])
            else:
                left, top = left + rect['offsetMin'][0], top + rect['offsetMin'][1]
        return left * by, top * by, wide * by, high * by

    def choose(self, path, number):
        """@path, which is @number down from the first choice of its screen."""
        if self.by == 'mouse':
            left, top, wide, high = self.box(path)
            self.game.send({'move': [int(left + wide / 2), int(top + high / 2)]}, {'wait': 2}, {'down': 'MouseLeft'}, {'wait': 2}, {'up': 'MouseLeft'}, {'wait': 3})
            return
        for _ in range(number):
            self.press(self.down)
        self.press(self.yes)


# What a catch is on each: the keyboard's own letters differ from one to the next, but not E.
CATCH = {'Keys': 'RIGHT CLICK OR E', 'Buttons': 'LT'}


def reminders(game):
    """What the corner of the screen says to press, by what it is for."""
    said = game.words('Press|To Do')
    return dict(zip(said['To Do'].split('\n'), said['Press'].split('\n'))) if said['To Do'] else {}


def through(by):
    def play(game):
        hand, found = Hand(game, by), []

        def told(what, yes, more=''):
            found.append((what, bool(yes), more))
        time.sleep(0.5)
        told('the title', hand.screens() == {'Title'})
        game.show('title')
        one = game.look()
        time.sleep(0.6)
        told('a match behind it', len(game.look().rounds) + len(one.machines) > 4 and one.eye != game.look().eye)
        hand.choose('Title/Choices/To Credits', 4)
        time.sleep(0.2)
        names, how = [said for _, said in game.texts('Credited')], game.words('Made How')['Made How']
        game.show('credits')
        told('the credits', hand.screens() == {'Credits'} and len(names) == 2 and all(names) and 'MADE BY AI' in how, names + [how])
        if by == 'mouse':
            hand.choose('Credits/Choices/Done', 0)
        else:
            hand.press(hand.back)
            for _ in range(4):      # they are where they came from
                hand.press(hand.up)
        told('and back', hand.screens() == {'Title'})
        hand.choose('Title/Choices/Waves', 0)
        time.sleep(0.4)
        look = game.look()
        game.show('waves')
        told('the waves', hand.screens() == {'Screen'} and look.gun == 12 and look.health == 3 and not look.machines)
        left = reminders(game)      # none is gone for having been chosen with, nor for what was caught behind the title
        told('what to press', len(left) == 5 and left.get('CATCH A ROUND, FACING IT') == CATCH['Buttons' if by == 'gamepad' else 'Keys'], left)
        game.press('MouseLeft')
        time.sleep(0.3)
        hand.press(hand.stop)
        # A round is another entity when it was last shown in another colour, which the
        # match behind the title decides, and a look sees only what the one before it listed.
        game.look()
        still = [game.look(), time.sleep(0.8), game.look()]
        game.show('pause')
        told('held still', hand.screens() == {'Pause'} and still[0].rounds and still[0].rounds == still[2].rounds and still[0].gun == 11,
             '%s, %d rounds and then %d, %d in the gun, looking up by %.2f' % (
                 '/'.join(sorted(hand.screens())), len(still[0].rounds), len(still[2].rounds), still[0].gun, still[0].pitch))
        hand.choose('Pause/Choices/To Controls', 2)
        time.sleep(0.2)
        rows = {key: [said for _, said in game.texts(key)] for key in CATCH}
        game.show('controls')
        told('the controls', hand.screens() == {'Controls'} and all(len(r) == 7 and all(r) and r[3] == CATCH[key] for key, r in rows.items()), rows)
        if by == 'mouse':
            hand.choose('Controls/Choices/Done', 0)
        else:
            hand.press(hand.back)
        told('and back to the pause', hand.screens() == {'Pause'})
        # The keys are on what they came from.
        hand.choose('Pause/Choices/To Settings', 1)
        told('the settings', hand.screens() == {'Settings'})
        rows = 'Settings/Rows/'
        if by == 'mouse':
            left, top, wide, high = hand.box(rows + 'Volume/Set')
            at = lambda part: [int(left + wide * part), int(top + high / 2)]
            game.send({'move': at(0.8)}, {'wait': 2}, {'down': 'MouseLeft'}, {'wait': 2}, {'move': at(0.4)}, {'wait': 3}, {'up': 'MouseLeft'}, {'wait': 3})
            hand.choose(rows + 'Upside Down/Set', 0)
        else:
            for _ in range(8):
                hand.press(hand.left)
            for _ in range(3):
                hand.press(hand.down)
            hand.press(hand.yes)
        volume, over = hand.get(rows + 'Volume/Set')['UIRangeComponent']['value'], hand.get(rows + 'Upside Down/Set')['UIToggleComponent']['on']
        game.show('settings')
        told('set', abs(volume - 0.4) < 0.026 and over, '%.2f, %s' % (volume, over))
        if by == 'mouse':
            hand.choose('Settings/Choices/Done', 0)
        else:
            hand.press(hand.back)
        told('back to the pause', hand.screens() == {'Pause'})
        if by == 'mouse':
            hand.choose('Pause/Choices/Go On', 0)
        else:
            hand.press(hand.back)
        time.sleep(0.3)
        before = game.look()
        game.turn(0.0, 200.0)
        time.sleep(0.2)
        after = game.look()
        told('and the game', hand.screens() == {'Screen'} and after.gun == 11 and after.rounds != still[2].rounds)
        told('upside down', after.pitch - before.pitch > 0.3, '%.2f' % (after.pitch - before.pitch))
        hand.press(hand.stop)
        hand.choose('Pause/Choices/To Title', 4)
        time.sleep(0.4)
        told('the title again', hand.screens() == {'Title'})
        hand.choose('Title/Choices/Deathmatch', 1)
        time.sleep(0.5)
        there = game.words(r'Name \d')
        game.show('deathmatch')
        told('a deathmatch', hand.screens() == {'Screen'} and len(set(there.values())) == 6 and all(there.values()), ', '.join(v or '-' for v in there.values()))
        hand.press(hand.stop)
        hand.choose('Pause/Choices/To Title', 4)
        time.sleep(0.3)
        try:
            hand.choose('Title/Choices/Leave', 5)
        except client.TransportError:
            pass            # it left before it could answer
        try:
            code = game.process.wait(15)
        except subprocess.TimeoutExpired:
            code = None
        told('and out', code == 0, code)
        wrong = [(w, m) for w, ok, m in found if not ok]
        return not wrong, 'not right: %s' % wrong if wrong else ', '.join(w for w, _o, _m in found)
    return play


def kept(args):
    """The game started twice: what was set the first time, and how far the run went."""
    copy, results, found = copy_of(args.package, straight='false', seed=7, firstPause=0.5), [], []
    try:
        for again in (False, True):
            game = None
            try:
                game = Game(copy, **UNSEEN)
                time.sleep(0.8)
                hand, best = Hand(game, 'keys'), game.words('Best')['Best']
                hand.choose('Title/Choices/To Settings', 3)
                if not again:
                    for key in [hand.left] * 5 + [hand.down] * 4 + [hand.yes]:
                        hand.press(key)
                found += [best, round(hand.get('Settings/Rows/Volume/Set')['UIRangeComponent']['value'], 2),
                          hand.get('Settings/Rows/Shakes/Set')['UIToggleComponent']['on']]
                if not again:
                    for key in [hand.back] + [hand.up] * 3 + [hand.yes]:
                        hand.press(key)
                    lost = game.heard(0, 'run: lost', 75.0)
                    time.sleep(2.4)
                    found.append(game.words('What')['What'] if lost else 'not lost in 75 s')
            finally:
                if game:
                    results.append(('kept log' + (', again' if again else ''),) + log_verdict(game, *game.close()))
        good = (found[:3] == ['', 0.55, False] and re.fullmatch(r'WAVE \d+', found[3]) and found[4].startswith('BEST RUN   ' + found[3] + ',')
                and found[5:] == [0.55, False])
        results.insert(0, ('kept', bool(good), 'first %s, then %s' % (found[:4], found[4:])))
    except Exception as e:
        results.insert(0, ('kept', False, '%s: %s; %s' % (type(e).__name__, e, found)))
    finally:
        shutil.rmtree(os.path.dirname(copy), ignore_errors=True)
    return results


def told(args):
    """Each reminder until what it is for has been done, in a game started twice."""
    copy, results, seen, began = copy_of(args.package, quiet='true'), [], [], clock.time()
    want = ['WALK', 'FIRE', 'CATCH A ROUND, FACING IT', 'JUMP OVER ONE', 'CROUCH UNDER ONE']
    try:
        for again in (False, True):
            game = None
            try:
                game = Game(copy)
                time.sleep(0.5)
                seen.append(list(reminders(game)))
                if again:
                    break
                if args.pictures:
                    os.makedirs(args.pictures, exist_ok=True)
                    game.picture(os.path.join(args.pictures, 'told.png'))
                for key in ('Space', 'E', 'W', 'C'):        # E, with nothing there to be caught
                    game.press(key)
                    time.sleep(0.9)
                    seen.append(list(reminders(game)))
                caught = play_caught(game)
                time.sleep(2.0)     # it is written to the disk a second after
                seen.append(list(reminders(game)))
            finally:
                if game:
                    results.append(('told log' + (', again' if again else ''),) + log_verdict(game, *game.close()))
        good = seen == [want, want[:3] + want[4:], want[:3] + want[4:], want[1:3] + want[4:], want[1:3], [], []]
        results.insert(0, ('told', caught[0] and good, '%s; then, one by one: %s' % (caught[1], [len(s) for s in seen]) if good else '%s; %s' % (caught[1], seen)))
    except Exception as e:
        results.insert(0, ('told', False, '%s: %s; %s' % (type(e).__name__, e, seen)))
    finally:
        shutil.rmtree(os.path.dirname(copy), ignore_errors=True)
    if not results[0][1] and touched(began):
        results[0] = ('told', False, 'SOMEBODY USED THE MOUSE OR THE KEYS MEANWHILE, so play it again. ' + results[0][2])
    return results


# Whether a rival 22 m from the player, who does nothing, has fired at them within 1.2 s:
# in the light, in the dark, in the dark once the player has fired, and with a stone
# between. The rules alone, before the game draws its first frame, and three times each:
# one call of a script may run a million statements.
SIGHT = '''
        array<string> cases = {"light", "dark", "shown", "stone"};
        for (uint f = 0; f < cases.length(); ++f)
        {
            int fired = 0;
            for (int k = 0; k < 3; ++k)
            {
                Deathmatch one;
                @one.rounds.moon = moon;
                one.begin(uint(k + 1), false, cases[f] == "light" || cases[f] == "stone" ? 0.0f : 200.0f);
                for (uint i = 2; i < one.fighters.length(); ++i)
                {
                    one.fighters[i].body.health = 0;
                    one.fighters[i].away = 1000.0f;
                }
                Body@ foe = one.fighters[1].body;
                vec3 way = one.player.ahead;
                if (cases[f] == "stone")
                {
                    one.player.appear(rolled(moon.stones[0].up, moon.stones[0].face, 3.0f / RADIUS) * moon.stones[0].up, anyWay(moon.stones[0].up));
                    way = bearing(one.player.up, moon.stones[0].up);
                }
                foe.appear(rolled(one.player.up, way, 22.0f / RADIUS) * one.player.up, way);
                foe.ahead = bearing(foe.up, one.player.up);
                for (float t = 0.0f; t < 1.2f && foe.sinceFired > 2.0f; t += TRIAL_STEP)
                {
                    if (cases[f] == "shown")
                        one.player.sinceFired = 0.5f;
                    Command none;
                    one.step(none, TRIAL_STEP);
                }
                fired += foe.sinceFired < 2.0f ? 1 : 0;
            }
            log("sight: " + cases[f] + " " + fired);
        }
'''


def rules_only(name, snippet, judge, **fields):
    """A part that asks the rules alone: @snippet runs once, as the game begins, and
    @judge has what it logged."""
    def run(args):
        copy = copy_of(args.package, quiet='true', **fields)
        begun = 'run.begin(chosen, firstPause, firstWave, hour);'
        patch(copy, 'game.as', begun, begun + snippet)
        game = Game(copy, **UNSEEN)
        try:
            game.heard(0, name, 10.0)
            verdict = judge([l for l in game.said() if l.startswith(name)])
        finally:
            told = log_verdict(game, *game.close())
            shutil.rmtree(os.path.dirname(copy), ignore_errors=True)
        return [(name,) + verdict, (name + ' log',) + told]
    return run


def judge_sight(lines):
    seen = {l.split()[1]: int(l.split()[2]) for l in lines}
    return (len(seen) == 4 and seen['light'] == seen['shown'] == 3 and seen['dark'] == 0 and seen['stone'] == 0,
            'of three, fired at somebody 22 m off within 1.2 s: ' + ', '.join('%s %d' % s for s in seen.items()))


def go_to(game, place, near=0.4, seconds=12.0):
    """On foot, by the shortest way: whether it got there."""
    until = time.time() + seconds
    while time.time() < until:
        look = game.look()
        far = walk(look.up, place)
        if far < near:
            return True
        # The way there, seen level.
        ahead = add(look.eye, bearing(look.up, place), 10.0)
        game.aim(ahead, [{'down': 'W'}, {'wait': game.frames(min(0.4, max(0.02, (far - 0.5 * near) / tuning('RUN'))))}, {'up': 'W'}])
        time.sleep(0.05)
    return False


def play_hole(game):
    middle, reach, depth = moon_map.craters[0]
    if not go_to(game, middle):
        return False, 'did not get to it: %.1f m off' % walk(game.look().up, middle)
    time.sleep(0.5)
    look = game.look()
    down = RADIUS + tuning('TALL') - tuning('EYE_BELOW_TOP') - length(look.eye)
    # Up over the rim, along a way with nothing in it.
    side = cross(look.ahead, look.up)
    ways = [add(scaled(look.ahead, math.cos(a)), side, math.sin(a)) for a in (i * math.pi / 24 for i in range(48))]
    clear = next(w for w in ways if not moon_map.route(look.up, w))
    game.aim(add(add(look.eye, clear, 10.0), look.up, 2.2), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    lap = game.heard(0, 'lap 1', LAP + 6.0)
    after = game.look()
    # And into the wall just under its crest, where the ground is higher than the
    # ball: it is back at the feet.
    look = game.look()
    game.aim(add(add(look.eye, look.ahead, 10.0), look.up, 1.0), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    time.sleep(0.25)
    lies = [walk(unit(p), middle) for p, lying in game.look().rounds.values() if lying]
    time.sleep(reach / tuning('ROLL'))
    look = game.look()
    came = [walk(unit(p), middle) for p, lying in look.rounds.values() if lying] or ([0.0] if look.gun == 11 else [])      # had back
    return (abs(down - depth) < 0.1 and bool(lap) and after.health == 3 and after.gun == 11 and len(lies) == len(came) == 1
            and lies[0] > 0.5 * reach and came[0] < 0.27 * reach,
            '%.2f m down; %s, over a head that did not duck, %d health; one in under the crest was %s m from the middle, and then %s' % (
                down, lap or game.said(), after.health, *(', '.join('%.1f' % l for l in at) for at in (lies, came))))


# Eight rounds up the wall of the first crater, half of them level, and how far from
# its middle each came down, or -1. The rules alone, a frame of each length after
# another, before the game draws its first.
WALL = '''
        array<float> rates = {144.0f, 60.0f, 30.0f, 20.0f};
        for (uint f = 0; f < rates.length(); ++f)
        {
            string lay;
            for (int k = 0; k < 8; ++k)
            {
                Rounds up;
                Events none;
                Body@[] nobody;
                @up.moon = moon;
                vec3 way = anyWay(CRATER_AT[0]);
                Body@ by = made(PERSON, (CRATER_AT[0] + way * (0.05f * k / RADIUS)).normalized(), way);
                up.fire(by, (by.ahead + by.up * (k < 4 ? 0.0f : 0.1f)).normalized(), none);
                for (float t = 0.0f; t < 1.0f && up.all[0].flying(); t += 1.0f / rates[f])
                    up.step(1.0f / rates[f], nobody, none);
                lay += " " + (up.all[0].flight == LYING ? walk(up.all[0].at.normalized(), CRATER_AT[0]) : -1.0f);
            }
            log("wall:" + lay);
        }
'''


def judge_wall(lines):
    """Whether a slow frame carries a round through a crater's wall."""
    lay = [[float(v) for v in l.split()[1:]] for l in lines]
    through = sum(v < 0.0 for rate in lay for v in rate)
    apart = max([max(shot) - min(shot) for shot in zip(*lay)] or [9.9])
    return (len(lay) == 4 and not through and apart < 0.3,
            '%d of %d rounds went through it, at 144 to 20 frames a second, and each came down within %.2f m of the same place' % (
                through, sum(map(len, lay)), apart))


# How high a round is 33 m on, fired a little down, level and a little up, at four paces
# of the game.
LEVEL = '''
        array<float> rates = {144.0f, 60.0f, 30.0f, 20.0f};
        array<float> tilts = {-0.02f, -0.005f, -0.0005f, 0.0f, 0.005f};
        for (uint f = 0; f < rates.length(); ++f)
        {
            string high;
            for (uint k = 0; k < tilts.length(); ++k)
            {
                Rounds up;
                Events none;
                Body@[] nobody;
                @up.moon = moon;
                Body@ by = made(PERSON, vec3(0, -1, 0), vec3(0, 0, 1));
                up.fire(by, (by.ahead + by.up * tilts[k]).normalized(), none);
                while (up.all[0].flying() && up.all[0].turned < 33.0f / RADIUS)
                    up.step(1.0f / rates[f], nobody, none);
                high += " " + up.all[0].height;
            }
            log("level:" + high);
        }
'''


def judge_level(lines):
    high = [[float(v) for v in l.split()[1:]] for l in lines]
    apart = max([max(shot) - min(shot) for shot in zip(*high)] or [9.9])
    most = max([v for rate in high for v in rate] or [9.9])
    return (len(high) == 4 and apart < 0.1 and most < tuning('TALL'),
            '33 m on, shots aimed within a degree of level were %.2f m up at the most, and within %.2f m of the same at 144 to 20 frames a second' % (
                most, apart))


# A round fired at somebody 8 to 11 m off, at four paces of the game: where it comes down
# from them, and whether they have it a moment later.
FEET = '''
        array<float> rates = {144.0f, 60.0f, 30.0f, 20.0f};
        for (uint f = 0; f < rates.length(); ++f)
        {
            string lay;
            for (int k = 0; k < 8; ++k)
            {
                Rounds up;
                Events none;
                @up.moon = moon;
                Body@ by = made(PERSON, vec3(0, -1, 0), vec3(0, 0, 1));
                Body@ hit = made(PERSON, rolled(by.up, by.ahead, (8.0f + 0.4f * k) / RADIUS) * by.up, by.ahead);
                hit.gun = hit.holds;
                Body@[] both = {by, hit};
                up.fire(by, (hit.chest() - by.muzzle()).normalized(), none);
                for (float t = 0.0f; t < 1.0f && up.all[0].flying(); t += 1.0f / rates[f])
                    up.step(1.0f / rates[f], both, none);
                float off = hit.health < PLAYER_HEALTH && up.all[0].flight == LYING ? walk(up.all[0].at.normalized(), hit.up) : 99.0f;
                hit.gun -= 1;
                up.step(1.0f / rates[f], both, none);
                lay += " " + off + (hit.gun == hit.holds ? "+" : "-");
            }
            log("feet:" + lay);
        }
'''


def judge_feet(lines):
    lay = [v for l in lines for v in l.split()[1:]]
    return (len(lay) == 32 and all(v.endswith('+') for v in lay) and max(float(v[:-1]) for v in lay) < 1.0,
            '%d of %d rounds that hit somebody were theirs at once, at 144 to 20 frames a second, and lay up to %.2f m from their feet' % (
                sum(v.endswith('+') for v in lay), len(lay), max([float(v[:-1]) for v in lay] or [99.0])))


def play_stone(game):
    place, _face = moon_map.stones[0]
    far = walk(game.look().up, place)
    game.aim(scaled(place, RADIUS + 1.5), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    told = game.heard(0, 'hurt', 2.0 * LAP + 6.0) or ''
    turned = [float(l.split()[-2]) for l in game.said() if l.startswith('turned')]
    pace = 2.0 * math.pi * RADIUS / LAP
    after = re.match(r'hurt: by their own after (\S+) s', told)
    return (len(turned) == 2 and abs(turned[0] - far / pace) < 0.1 and abs(turned[1] - turned[0] - LAP) < 0.05 * LAP
            and bool(after) and abs(float(after.group(1)) - 2.0 * LAP) < 0.05 * LAP,
            '%.0f m off, turned after %s s; then %s' % (far, ' and '.join('%.2f' % t for t in turned) or 'no', told or game.said()))


def whines(game, seconds):
    """Whether a machine is about to fire within that long, and after how long."""
    began = time.time()
    while time.time() < began + seconds:
        if game.look().whining:
            return time.time() - began
        time.sleep(0.03)
    return None


def play_night(game):
    """One that cannot move, 18 m off, where by day it would fire within 4 s."""
    before = whines(game, 6.0)
    game.aim(add(game.look().eye, game.look().up, 10.0), [{'down': 'MouseLeft'}, {'up': 'MouseLeft'}])
    after = whines(game, 3.0)
    return before is None and after is not None, 'in the dark %s; fired: %s' % (
        'seen after %.1f s' % before if before is not None else 'not seen in 6 s', 'seen after %.1f s' % after if after is not None else 'not seen in 3 s')


def play_cover(game):
    """Behind the first stone from a machine that cannot move, then a step aside."""
    look = game.look()
    machine = unit(list(look.machines.values())[0])
    place, _face = moon_map.stones[0]
    way = bearing(place, scaled(machine, -1.0))
    behind = unit(add(scaled(place, math.cos(2.2 / RADIUS)), way, math.sin(2.2 / RADIUS)))
    # Round the end of it, not through.
    round_ = unit(add(behind, unit(cross(way, place)), -4.0 / RADIUS))
    if not go_to(game, round_, 0.8) or not go_to(game, behind):
        return False, 'did not get behind it: %.1f m off' % walk(game.look().up, behind)
    time.sleep(2.0)             # what it had begun, it ends
    hidden = whines(game, 5.0)
    went = go_to(game, round_, 0.8)
    seen = whines(game, 6.0)
    return hidden is None and went and seen is not None, 'behind it %s; beside it, %.1f m from where it meant to be, %s' % (
        'seen after %.1f s' % hidden if hidden is not None else 'not seen in 5 s', walk(game.look().up, round_),
        'seen after %.1f s' % seen if seen is not None else 'not seen in 6 s: %s' % game.said())


FRAME = 1000.0 / 144.0


def fast(args):
    """In a full wave, where another machine comes for each that breaks, or half of it
    is gone before it is measured. And in a deathmatch, which nobody wins meanwhile."""
    gone = 'bodies.removeAt(uint(bodies.findByRef(gone)));'
    return (timed(args, 'fast', int(tuning('MOST_MACHINES')) - 1, 'machines', None, [('survival.as', gone, gone + ' place(gone.kind, -gone.up);')],
                  seed=3, trial=1.0, firstWave=22, firstPause=0.5) +
            timed(args, 'fast match', int(tuning('FIGHTERS')) - 2, 'rivals', {'POINTS_TO_WIN': 1000}, [], seed=3, trial=1.0, deathmatch='true'))


def timed(args, part, least, whom, tuned, patches, **fields):
    """The game plays itself at its own pace, with validation and vsync off, and by
    itself: another program on the machine would be measured with it."""
    copy = copy_of(args.package, tuned, **fields)
    for each in patches:
        patch(copy, *each)
    change_window(copy, width=1920, height=1080, vsync=False)
    game, rows, counts, size = Game(copy, ORBITUS_VALIDATION='0', ORBITUS_VSYNC='0'), [], [], None
    try:
        game.eyes.call('profiler.set', {'enabled': True})
        time.sleep(4.0)
        game.look()             # asks for the names again: it knows none who came since
        for _ in range(20):
            time.sleep(0.7)
            counts.append(len(game.look().machines))
            rows.append(game.eyes.call('profiler.timings', {}))
        w, h, _ = client.read_rgba(game.eyes.call('frame.capture', {'source': 'scene'})['image'])
        size = (w, h)
    finally:
        told = log_verdict(game, *game.close())
        shutil.rmtree(os.path.dirname(copy), ignore_errors=True)

    def middle(name):
        return sorted(r[name] for r in rows)[len(rows) // 2]
    slow, there = max(middle('cpuWorkP99Ms'), middle('gpuBusyP99Ms')), sorted(counts)[len(counts) // 2]
    # With vsync off the display still sets the pace, here at 144 a second: the
    # frame's length says it was kept up with, and the work how much room is left.
    return [(part, slow < FRAME and middle('frameMedianMs') < 1.02 * FRAME and size == (1920, 1080) and there >= least,
             'at %s with %d %s and %d at the least, a frame each %.2f ms: CPU %.2f ms and GPU %.2f ms at the median, %.2f and %.2f at the 99th of 100, of %.2f' % (
                 '%d x %d' % size, there, whom, min(counts), middle('frameMedianMs'), middle('cpuWorkMedianMs'), middle('gpuBusyMedianMs'), middle('cpuWorkP99Ms'),
                 middle('gpuBusyP99Ms'), FRAME)), (part + ' log',) + told]


def play_lost(game):
    told = game.heard(0, 'run: lost', 75.0)
    if not told:
        return False, 'not lost in 75 s: %s' % game.said()
    health = game.look().health
    time.sleep(2.4)
    shown = game.words('What|More')
    game.show('end')
    game.press('Enter')
    time.sleep(0.5)
    again = game.look()
    return (health == 0 and re.fullmatch(r'WAVE \d+', shown['What'] or '') and 'BROKEN' in shown['More'] and again.health == 3 and again.gun == 12
            and not again.machines, '%s; %s, %s; again: %d health, %d rounds, %d machines' % (
                told, shown['What'], shown['More'], again.health, again.gun, len(again.machines)))


class Bot(object):
    """Aims at the nearest machine, ducks what comes, and goes for its rounds. It
    turns its back on a walker and fires, then sees to the others for a lap. Where a
    stone or a beacon stands in that round's way it steps aside until none does."""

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
                back = scaled(bearing(look.up, unit(look.machines[near])), -1.0)
                fire = not moon_map.route(look.up, back, 2.0 * math.pi - far / RADIUS)
                keys = [] if fire else [self.side]
                if fire:
                    aim = add(look.eye, back, 10.0)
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


STOOD = re.compile(r'stood: (\w+) (-?\d+) points, (\d+) hits, (\d+) far, (\d+) own, (\d+) caught, (\d+) down, farthest (\S+)')


def match(args):
    """Three deathmatches with nobody at the keys, many times as fast, and what they add up to."""
    every, points = [], {'near': 0, 'far': 0}
    wins, lasts = int(tuning('POINTS_TO_WIN')), tuning('MATCH_LASTS')
    # The last is one that nobody wins before its time is up.
    games = {1: {}, 2: {}, 3: {'POINTS_TO_WIN': 1000, 'MATCH_LASTS': 100.0}}

    def play_match(game, timed_out):
        until = time.time() + 60.0
        while time.time() < until and len([l for l in game.said() if l.startswith('stood')]) < 6:
            time.sleep(0.5)
        time.sleep(0.6)
        said, columns = game.said(), game.words(r'Column \d')
        message = game.words('What')['What'] or ''
        stood = [STOOD.match(l).groups() for l in said if l.startswith('stood')]
        ended = re.search(r'match: over after (\S+) s, won by (\w+) with (\d+)', '\n'.join(said))
        if not ended or len(stood) != 6:
            return False, 'no summary: %s' % said[-4:]
        # The table on the screen, line by line, against the hits as they were told.
        table = list(zip(*[(columns['Column %d' % (i + 1)] or '').split('\n')[1:] for i in range(7)]))
        added = {s[0]: 0 for s in stood}
        for by, won in re.findall(r'^hit: \w+ by (\w+) from \S+ m, (-?\d+) to', '\n'.join(said), re.M):
            added[by] += int(won)
            if int(won) > 0:
                points['near' if int(won) == 1 else 'far'] += int(won)
        every.append(stood)
        wrong = [l for l in said if l.startswith(('rounds', 'stuck'))]
        order = [int(s[1]) for s in stood]
        high, after = max(order), float(ended.group(1))
        return (table == [s[:7] for s in stood] and all(added[s[0]] == int(s[1]) for s in stood) and ended.group(2) + (
                    ' WIN' if ended.group(2) == 'YOU' else ' WINS') in message and int(ended.group(3)) == high and not wrong
                and order == sorted(order, reverse=True) and (abs(after - games[3]['MATCH_LASTS']) < 0.1 if timed_out else high >= wins or abs(after - lasts) < 0.1),
                '%s after %s s, %s; the table is what the hits add up to%s' % (
                    message, ended.group(1), ', '.join('%s %s' % s[:2] for s in stood), '; ' + '; '.join(wrong[:3]) if wrong else ''))
    results = []
    with ThreadPoolExecutor(3) as pool:
        for told in pool.map(lambda n: alone('match %d' % n, lambda game: play_match(game, bool(games[n])), games[n], seed=n, trial=TRIAL_PACE,
                                             deathmatch='true')(args), games):
            results += told
    who = {}
    for name, *counts in (s for stood in every for s in stood):
        who[name] = [a + int(float(b)) for a, b in zip(who.get(name, [0] * 7), counts)]
    share = points['far'] / max(1, sum(points.values()))
    results.append(('round the moon', len(who) == 6 and all(w[1] > 0 and w[4] > 0 for w in who.values()) and 0.2 < share < 0.6,
                    '%.0f %% of the points came from beyond the horizon; hits and catches of each: %s' % (
                        100.0 * share, ', '.join('%s %d and %d' % (n, w[1], w[4]) for n, w in sorted(who.items())))))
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


def touched(since):
    """Whether somebody used this computer's mouse or keys after @since, which the parts
    with the focus hear too: a click on their window is a shot. What this script sends is
    not counted, since it goes to the game and not through Windows."""
    if os.name != 'nt':
        return False
    import ctypes

    class Last(ctypes.Structure):
        _fields_ = [('size', ctypes.c_uint), ('tick', ctypes.c_uint)]
    last = Last(ctypes.sizeof(Last), 0)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(last))
    ago = ((ctypes.windll.kernel32.GetTickCount() - last.tick) & 0xffffffff) / 1000.0
    return clock.time() - ago > since


def told_of(done, what):
    lines = (done.stdout + done.stderr).splitlines()
    told = [l for l in lines if '[failed]' in l] or [l for l in lines if l.startswith('orbcook: %s ' % what)]
    return done.returncode == 0, '; '.join(told) or 'orbcook exited %d' % done.returncode


def export(build, out):
    return told_of(subprocess.run(
        [orbcook(build), '--export', '--build', build, '--content', os.path.join(PROJECT, 'assets'), '--scene', SCENE,
         '--title', NAME, '--width', '1280', '--height', '720', '--out', out], cwd=PROJECT, capture_output=True, text=True),
        'export')


def smoke(args):
    limits = ['--frames', '60', '--timeout', '600'] if args.software else ['--frames', '300']
    return [('smoke',) + told_of(subprocess.run([orbcook(args.build), '--smoke-test', args.package, *limits],
                                                env=dict(os.environ, **UNSEEN), capture_output=True, text=True), 'smoke-test')]


PARTS = {
    'soak': soak,
    'match': match,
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
    'hole': alone('hole', play_hole, quiet='true'),
    'wall': rules_only('wall', WALL, judge_wall),
    'level': rules_only('level', LEVEL, judge_level),
    'feet': rules_only('feet', FEET, judge_feet),
    'sight': rules_only('sight', SIGHT, judge_sight),
    'beyond': alone('beyond', play_beyond, seed=5, deathmatch='true', quiet='true', target=33.0),
    'down': alone('down', play_down, seed=5, deathmatch='true', quiet='true', target=10.0),
    'keys': alone('keys', through('keys'), straight='false', quiet='true'),
    'mouse': alone('mouse', through('mouse'), straight='false', quiet='true'),
    'gamepad': alone('gamepad', through('gamepad'), straight='false', quiet='true'),
    'kept': kept,
    'told': told,
    'stone': alone('stone', play_stone, quiet='true'),
    'night': alone('night', play_night, {'MACHINE_RUN': 0.0, 'SAFE_SECONDS': 1000.0}, quiet='true', target=18.0, wakes='true', hour=200.0),
    # What it fires as you walk there comes back to it, and it has to outlive that.
    'cover': alone('cover', play_cover, {'MACHINE_RUN': 0.0, 'SAFE_SECONDS': 1000.0}, [('body.as', 'int health = 1;', 'int health = 1000;')],
                   quiet='true', target=14.0, wakes='true'),
    'waves': alone('waves', play_waves, seed=7),
    'fast': fast,
    'ears': alone('ears', play_ears, quiet='true'),
    'smoke': smoke,
}


# When the rest have ended: beside four other games `ears` heard 81 moments of 292,
# and `fast` would time them too.
ALONE = ('fast', 'ears')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--build', default=os.path.join(HOME, 'build-windows' if os.name == 'nt' else 'build-linux'))
    parser.add_argument('--package', default=os.path.join(PROJECT, 'packages', NAME))
    parser.add_argument('--no-export', action='store_true')
    parser.add_argument('--only', choices=list(PARTS), action='append')
    parser.add_argument('--pictures', metavar='DIR', help='a picture of the end of each part, there')
    parser.add_argument('--software', action='store_true', help='the processor draws, as Mesa\'s lavapipe does: in slow motion, and small')
    parser.add_argument('--jobs', type=int, default=3, help='how many parts to run behind the one with the focus')
    args = parser.parse_args(argv)
    time.slower = SLOWER if args.software else 1.0
    started, results = clock.time(), []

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
    if 'fast' in parts and args.software:
        parts.remove('fast')
        print('SKIP fast: it needs a GPU', flush=True)
    if args.software:
        parts.sort(key=lambda p: p != 'waves')      # the longest, by far
    with ThreadPoolExecutor(args.jobs) as behind, ThreadPoolExecutor(1) as front:
        for run in as_completed([(behind if p in BEHIND or args.software else front).submit(PARTS[p], args) for p in parts if p not in ALONE]):
            for told in run.result():
                tell(*told)
    for part in ALONE:
        if part in parts:
            for told in PARTS[part](args):
                tell(*told)
    failed = [r[0] for r in results if not r[1]]
    print('%d of %d passed in %.0f s%s' % (len(results) - len(failed), len(results), clock.time() - started,
                                           '; failed: ' + ', '.join(failed) if failed else ''))
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())

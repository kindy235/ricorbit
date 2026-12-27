"""What can be told of a round with the screen hidden: from the sound alone.

`Tape` records what one running game plays, and nothing else that is playing.
`told` listens to it, and says for each tenth of a second which side the round is
on, how loud it is and whether it sounds ahead or behind. It is given the
recording and nothing else, so what it says can be held against where the round
was. Windows only, and it needs g++.
"""
import array
import math
import os
import shutil
import subprocess

from orbitus import PROJECT

HERE = os.path.dirname(os.path.abspath(__file__))
RECORDER = os.path.join(PROJECT, 'packages', 'record.exe')
SOURCE = os.path.join(HERE, 'record.cpp')
RATE = 48000
WINDOW = RATE // 10
BRIGHT_ABOVE = 850.0        # hertz: the dull voice has nothing there
BRIGHT = 0.05               # as much of a sound as has to be, for it to be the clear one


def can():
    return os.name == 'nt' and shutil.which('g++') is not None


class Tape(object):
    def __init__(self, pid, seconds, path):
        if not os.path.exists(RECORDER) or os.path.getmtime(RECORDER) < os.path.getmtime(SOURCE):
            os.makedirs(os.path.dirname(RECORDER), exist_ok=True)
            subprocess.run(['g++', '-std=c++20', '-O1', '-static', SOURCE, '-o', RECORDER, '-lole32'], check=True, capture_output=True)
        self.path = path
        self.process = subprocess.Popen([RECORDER, str(pid), str(seconds), path], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        text=True)

    def finish(self):
        """(when it began, left, right)"""
        out, err = self.process.communicate(timeout=60)
        if self.process.returncode:
            raise RuntimeError(err.strip() or 'the recorder failed')
        samples = array.array('f')
        with open(self.path, 'rb') as f:
            samples.frombytes(f.read())
        return float(out), samples[0::2], samples[1::2]


def onset(samples, since):
    """How long after `since` seconds the first loud thing is heard, or None."""
    start = max(0, int(since * RATE))
    for i in range(start, min(len(samples), start + RATE)):
        if abs(samples[i]) > 0.05:
            return (i - start) / RATE
    return None


def told(left, right):
    """For each tenth of a second: (its middle, how many dB more on the right
    than on the left, how loud in dB, how much of it is bright)."""
    keep = math.exp(-2.0 * math.pi * BRIGHT_ABOVE / RATE)
    out, state = [], [0.0] * 4
    for start in range(0, len(left) - WINDOW, WINDOW):
        l2 = r2 = m2 = b2 = 0.0
        p, q, u, v = state
        for l, r in zip(left[start:start + WINDOW], right[start:start + WINDOW]):
            l2 += l * l
            r2 += r * r
            m = l + r
            p = m + (p - m) * keep          # what is low, twice, so little of it is left
            q = p + (q - p) * keep
            u = m - p
            v = u + (v - u) * keep
            u -= v
            m2 += m * m
            b2 += u * u
        state = [p, q, u, v]
        if l2 + r2 < 1e-9:
            continue
        out.append(((start + WINDOW / 2) / RATE, 10.0 * math.log10((r2 + 1e-12) / (l2 + 1e-12)),
                    10.0 * math.log10((l2 + r2) / WINDOW), b2 / (m2 + 1e-12)))
    return out


def ranked(values):
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    for place, i in enumerate(order):
        ranks[i] = float(place)
    return ranks


def agreement(a, b):
    """From -1 to 1: how far `a` and `b` go up and down together, in rank."""
    a, b = ranked(a), ranked(b)
    middle = (len(a) - 1) / 2.0
    top = sum((x - middle) * (y - middle) for x, y in zip(a, b))
    return top / (sum((x - middle) ** 2 for x in a) or 1.0)

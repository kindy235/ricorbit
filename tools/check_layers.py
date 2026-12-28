#!/usr/bin/env python3
"""The rules name nothing a player sees, hears or presses.

    python tools/check_layers.py

tuning, globe, map, moon, events, body, kinds, rounds, match, survival, deathmatch, rival,
duellist and the machines' half of brains are what a machine with no screen would run. This fails when one of them names an
entity, a sound, a sprite or an input, or logs anything but a line. brains.as is
read without its Person, which is where the keys are.
"""
import os
import re
import sys

SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'scripts')
RULES = ('tuning', 'globe', 'map', 'moon', 'events', 'body', 'kinds', 'rounds', 'brains', 'match', 'survival', 'deathmatch', 'rival',
         'duellist')
FORBIDDEN = re.compile(r'\b(input|scene|physics|random|audio|screen|time)::|\b(Entity|Transform|Prefab|Sprite|Text|AudioSource|'
                       r'ParticleEmitter|InputAction|Behaviour|View|Game)\b')


def main():
    found = []
    for name in RULES:
        with open(os.path.join(SCRIPTS, name + '.as'), encoding='utf-8') as f:
            text = f.read()
        if name == 'brains':
            text = re.sub(r'class Person\n\{.*?\n\}', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S)
        for number, line in enumerate(text.split('\n'), 1):
            code = re.sub(r'"[^"]*"', '""', line.split('//')[0])
            found += ['%s.as:%d: %s' % (name, number, m.group(0)) for m in FORBIDDEN.finditer(code)]
    print('\n'.join(found) or 'PASS: %d files of rules name nothing of the screen, the speakers or the keys' % len(RULES))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""One file to give to somebody, of the package tools/play.py left.

    python tools/pack.py            # packages/WhatGoesAround-windows-x64.zip, or -linux-x64.tar.gz

A package is for the system it was made on, so this is run on each. On Linux it is a
tar, which keeps that the game may be run: a copy of the folder by way of Windows does
not. What a playthrough wrote is left out. The archive is unpacked again and the package
in it verified, file by file, before this says it is done. The same package gives the
same bytes.
"""
import argparse
import gzip
import os
import subprocess
import sys
import tarfile
import tempfile
import zipfile

import play
from orbitus import HOME, PROJECT

WINDOWS = os.name == 'nt'
WHEN = (2026, 1, 1, 0, 0, 0)        # of every file, or two of one package would differ


def files_of(package):
    """What is in it, by its path inside, in one order everywhere."""
    found = []
    for folder, inside, names in os.walk(package):
        if folder == package:
            inside[:] = [d for d in inside if d not in ('logs', 'user')]
        found += [os.path.relpath(os.path.join(folder, n), package).replace(os.sep, '/') for n in names]
    return sorted(found)


def write_zip(path, package):
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in files_of(package):
            with open(os.path.join(package, name), 'rb') as f:
                z.writestr(zipfile.ZipInfo(play.NAME + '/' + name, WHEN), f.read(), zipfile.ZIP_DEFLATED, 9)


def write_tar(path, package):
    with open(path, 'wb') as raw, gzip.GzipFile('', 'wb', 9, raw, 0) as packed, tarfile.open(fileobj=packed, mode='w') as t:
        for name in files_of(package):
            entry = tarfile.TarInfo(play.NAME + '/' + name)
            entry.size, entry.mode = os.path.getsize(os.path.join(package, name)), 0o755 if name == play.NAME else 0o644
            with open(os.path.join(package, name), 'rb') as f:
                t.addfile(entry, f)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--build', default=os.path.join(HOME, 'build-windows' if WINDOWS else 'build-linux'))
    parser.add_argument('--package', default=os.path.join(PROJECT, 'packages', play.NAME))
    args = parser.parse_args(argv)
    path = os.path.join(PROJECT, 'packages', play.NAME + ('-windows-x64.zip' if WINDOWS else '-linux-x64.tar.gz'))
    (write_zip if WINDOWS else write_tar)(path, args.package)
    with tempfile.TemporaryDirectory(prefix='goes-around-') as there:
        if WINDOWS:
            zipfile.ZipFile(path).extractall(there)
        else:
            subprocess.run(['tar', '-xzf', path, '-C', there], check=True)      # as whoever has it will
        ok, told = play.told_of(subprocess.run([play.orbcook(args.build), '--verify-package', os.path.join(there, play.NAME), '--build', args.build],
                                               capture_output=True, text=True), 'verify')
    print('%s %s, %.1f MB, unpacked again: %s' % ('PASS' if ok else 'FAIL', path, os.path.getsize(path) / 1048576.0, told))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())

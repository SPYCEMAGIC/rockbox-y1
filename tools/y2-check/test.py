# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the host Rockbox DB tool with generated silent WAV files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from struct import pack
import subprocess
import tempfile
from time import monotonic

HERE = Path(__file__).resolve().parent


def chunk(tag, data):
    return tag + pack('<I', len(data)) + data + bytes(len(data) % 2)


def metadata(i):
    return f'Track {i:05d}', f'Artist {i % 41:02d}', f'Album {i // 50:04d}'


def wave(i):
    tags = b'INFO' + b''.join(chunk(k, v.encode()+b'\0') for k, v in
                              zip([b'INAM', b'IART', b'IPRD'], metadata(i)))
    fmt = pack('<HHIIHH', 1, 1, 8000, 8000, 1, 8)
    return chunk(b'RIFF', b'WAVE'+chunk(b'fmt ', fmt)+chunk(b'LIST', tags)
                 +chunk(b'data', b'\x80'*1600))


def checksum(db):
    digest = hashlib.sha256()
    for path in sorted(db.rglob("*")):
        if not path.is_file(): continue
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def exercise(exe, root, count, depth, update=False):
    db = root/'.rockbox'
    db.mkdir()
    (root/'.y2-host-fixture').touch()
    media = root/'Music'
    for _ in range(depth):
        media /= 'd'
    media.mkdir(parents=True)
    expected = set()

    def write(i, key):
        path = media/f'file {i:05d}.wav'
        path.write_bytes(wave(key))
        row = '\t'.join(('/'+path.relative_to(root).as_posix(), *metadata(key)))
        expected.add(row)
        return path, row

    for i in range(count):
        write(i, i)
    (media/'broken.wav').write_bytes(b'RIFF')
    (media/'notes.txt').write_text('Not audio.')
    hidden = root/'hidden'
    hidden.mkdir()
    (hidden/'database.ignore').touch()
    (hidden/'ignore.wav').write_bytes(wave(66666))
    steps = []

    def invoke(action):
        before = checksum(db)
        start = monotonic()
        proc = subprocess.run([exe, action], cwd=root,
                              capture_output=True, text=True, timeout=180)
        elapsed = monotonic() - start
        if proc.returncode:
            raise RuntimeError((action, proc.returncode, proc.stderr[-1800:]))
        rss = re.search(r'(\d+)\s+maximum resident set size', proc.stderr)
        slot = (db/'database.y2').read_bytes()
        assert slot in (b'Y2:A',b'Y2:B')
        active=db/('.y2-'+chr(slot[-1]).lower())
        files = sorted(p.name for p in active.iterdir())
        if 'database_idx.tcd' not in files or len(files) != 11:
            raise RuntimeError(('incomplete database', files))
        after = checksum(db)
        step = {'action':action, 'seconds':round(elapsed, 3),
                'peak_rss_bytes':int(rss[1]) if rss else None, 'database_sha256':after,
                'database_bytes':sum(p.stat().st_size for p in active.iterdir())}
        if action == 'browse':
            rows = proc.stdout.splitlines()
            actual = set(rows)
            if len(rows) != len(expected) or actual != expected or before != after:
                raise RuntimeError(('browse mismatch',len(rows), len(expected),
                                    sorted(actual-expected)[:2], sorted(expected-actual)[:2],
                                    'index changed',before != after))
            step['rows_verified'] = len(rows)
        steps.append(step)
        print(json.dumps(step), flush=True)

    invoke('scan')
    invoke('browse')
    invoke('scan')
    invoke('browse')
    if update:
        write(count, count)
        p, old = write(0, 0)
        expected.remove(old)
        write(0, count+1)
        os.utime(p, (1800000000, 1800000000))
        invoke('scan')
        invoke('browse')
    return steps


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--count',type=int,default=11000)
    parser.add_argument('--exe',type=Path,default=HERE/'db')
    options=parser.parse_args()
    for n,d in [(3,0),(options.count,0),(options.count,60)]:
        print('case',n,d,flush=True)
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            exercise(options.exe.resolve(),Path(tmp),n,d,n==3)

# SPDX-License-Identifier: GPL-2.0-or-later
"""Deterministic packaging for trusted local Y2 unsigned builds, before alignment."""
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

from compare_payloads import NESTED, manifest


def normalize(data, depth=0):
    out = BytesIO()
    with ZipFile(BytesIO(data)) as source, ZipFile(out, 'w') as target:
        names = source.namelist()
        if not names or len(names) != len(set(names)):
            raise ValueError('empty archive or duplicate member')
        if depth == 0:
            if b'APK Sig Block 42' in data or any(
                    n.upper().startswith('META-INF/') for n in names):
                raise ValueError('only unsigned build outputs are allowed')
            if not {'classes.dex', 'AndroidManifest.xml', 'lib/armeabi/librockbox.so'} <= set(names):
                raise ValueError('missing Y2 application code')
        if depth < len(NESTED) and NESTED[depth] not in names:
            raise ValueError('incomplete nested resources')
        for name in sorted(names):
            old = source.getinfo(name)
            if (old.flag_bits & 1 or old.compress_type not in (ZIP_DEFLATED, ZIP_STORED)
                    or name.startswith('/') or '\\' in name or '..' in name.split('/')):
                raise ValueError('unsupported archive entry')
            body = source.read(old)
            if depth < len(NESTED) and name == NESTED[depth]:
                body = normalize(body, depth + 1)
            entry = ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            entry.external_attr = old.external_attr
            entry.create_system = old.create_system
            entry.compress_type = old.compress_type
            target.writestr(entry, body)
    return out.getvalue()


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Expected a fresh unsigned build and new output path')
    original = Path(sys.argv[1]).read_bytes()
    stable = normalize(original)
    if manifest(original) != manifest(stable):
        raise SystemExit('Payload, compression or permissions changed')
    with Path(sys.argv[2]).open('xb') as output:
        output.write(stable)

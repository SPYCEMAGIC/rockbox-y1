# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare trusted unsigned developer APKs, including nested ZIP member bytes."""
from io import BytesIO
from pathlib import Path
import hashlib
import sys
from zipfile import ZipFile

NESTED = ('lib/armeabi/libmisc.so', '.rockbox/langs/voicestrings.zip')


def manifest(data, depth=0):
    entries = {}
    with ZipFile(BytesIO(data)) as z:
        names = z.namelist()
        if len(set(names)) != len(names):
            raise ValueError('duplicate member')
        if depth == 0 and ('AndroidManifest.xml' not in names or 'classes.dex' not in names):
            raise ValueError('not an APK')
        if depth < len(NESTED) and NESTED[depth] not in names:
            raise ValueError('required archive missing')
        for info in z.infolist():
            name = info.filename
            content = z.read(info)
            if depth < len(NESTED) and name == NESTED[depth]:
                value = manifest(content, depth + 1)
            else:
                value = hashlib.sha256(content).hexdigest()
            entries[name] = (info.compress_type, info.external_attr, value)
    return entries


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Expected two local unsigned APKs')
    a, b = (Path(p).read_bytes() for p in sys.argv[1:])
    if manifest(a) != manifest(b):
        raise SystemExit('Nested payloads differ')
    print('All member bytes, compression methods and external attributes agree')
    print('Exact archive bytes equal:', a == b)

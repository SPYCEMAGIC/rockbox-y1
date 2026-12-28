# SPDX-License-Identifier: GPL-2.0-or-later
"""Check a locally built Y2 APK or two. Read only, with no extraction or signing."""
import hashlib
import io
from pathlib import Path
import re
import sys
from zipfile import ZipFile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def entries(archive):
    with ZipFile(archive) as z:
        names = z.namelist()
        if len(set(names)) != len(names):
            raise ValueError('duplicate members')
        return {n: z.read(n) for n in names if not n.endswith('/')}


def inspect(apk):
    service = Path(__file__).resolve().parents[2] / 'android/src/org/rockbox/RockboxService.java'
    java = service.read_text().split('Y2_REQUIRED_RESOURCE_FILES = {', 1)[1].split('};', 1)[0]
    required = re.findall(r'"([^"]+)"', java)
    if not required:
        raise ValueError('empty resource contract')
    outer = entries(apk)
    for name in ('AndroidManifest.xml', 'classes.dex', 'lib/armeabi/librockbox.so'):
        if not outer.get(name):
            raise ValueError(name)
    resource = 'lib/armeabi/libmisc.so'
    inner = entries(io.BytesIO(outer.pop(resource)))
    required.extend(['rocks/viewers/pitch_screen.rock', 'rocks/viewers/db_folder_select.rock',
                     'docs/COPYING.txt', 'docs/LICENSES.txt'])
    missing = [n for n in required if not inner.get('.rockbox/' + n)]
    if missing:
        raise ValueError('missing or empty resources ' + repr(missing))
    for name in required:
        if name.endswith('.rock') and inner['.rockbox/' + name][:4] != b'\x7fELF':
            raise ValueError('invalid plugin ' + name)
    result = {n: digest(v) for n, v in outer.items()}
    result.update({resource + '/' + n: digest(v) for n, v in inner.items()})
    print(apk.name, digest(apk.read_bytes()), len(required), 'required entries present')
    return result


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        raise SystemExit('Pass one or two trusted local APK paths')
    first = Path(sys.argv[1])
    before = inspect(first)
    if len(sys.argv) == 3:
        second = Path(sys.argv[2])
        after = inspect(second)
        changes = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        if changes:
            raise SystemExit('Different payload entries ' + repr(changes))
        if first.read_bytes() != second.read_bytes():
            raise SystemExit('File payloads agree. Archive bytes differ.')
        print('Identical APK bytes')

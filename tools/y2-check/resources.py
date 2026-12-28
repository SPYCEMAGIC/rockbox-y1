# SPDX-License-Identifier: GPL-2.0-or-later
"""Check a locally built Y2 APK or two. Read only, with no extraction or signing."""
import hashlib
import io
import json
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


ROOT = Path(__file__).resolve().parents[2]
NOTICES = {'docs/COPYING.txt':'docs/COPYING','docs/LICENSES.txt':'docs/LICENSES',
           'docs/Y2-ASSETS.txt':'docs/Y2-ASSETS.txt','fonts/COPYING-fonts.txt':'fonts/COPYING'}


def check_notices(inner, dex):
    if b'Leu/chainfire/libsuperuser/' in dex:
        raise ValueError('Unexpected unused superuser classes')
    for dst, src in NOTICES.items():
        if inner.get('.rockbox/' + dst) != (ROOT / src).read_bytes():
            raise ValueError('Missing or altered notice ' + dst)
    for name in ('MacClassic', 'MacClassic-Dark'):
        config = inner.get('.rockbox/themes/' + name + '.cfg', b'')
        for credit in (b'Billy Blair', b'P Poorten', b'rockbox-y1'):
            if credit not in config or credit not in inner['.rockbox/docs/Y2-ASSETS.txt']:
                raise ValueError('Missing conversion credit ' + name)
        skin = inner.get('.rockbox/wps/' + name + '.wps', b'')
        if b'Billy Blair' not in skin or b'CC-BY-SA 3.0' not in skin:
            raise ValueError('Missing attribution ' + name)
    notice = inner['.rockbox/docs/Y2-ASSETS.txt']
    if b'https://creativecommons.org/licenses/by-sa/3.0/' not in notice:
        raise ValueError('Missing theme licence URI')
    if b'SIL OPEN FONT LICENSE Version 1.1' not in inner['.rockbox/fonts/COPYING-fonts.txt']:
        raise ValueError('Missing font licence text')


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
    check_notices(inner, outer['classes.dex'])
    required.extend(['rocks/viewers/pitch_screen.rock', 'rocks/viewers/db_folder_select.rock',
                     *NOTICES])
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
    if len(sys.argv) == 4 and sys.argv[1] == '--inventory':
        apk = Path(sys.argv[2])
        files = inspect(apk)
        report = {'bomFormat': 'CycloneDX', 'specVersion': '1.5', 'version': 1,
                  'metadata': {'component': {'type':'application', 'name':'Rockbox Y2',
                       'hashes':[{'alg':'SHA-256','content':digest(apk.read_bytes())}]}},
                  'components': [{'type':'file', 'name':name,
                       'hashes':[{'alg':'SHA-256','content':value}]}
                       for name,value in sorted(files.items())]}
        with Path(sys.argv[3]).open('x') as out:
            json.dump(report, out, indent=2)
        sys.exit(0)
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

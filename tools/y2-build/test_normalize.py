# SPDX-License-Identifier: GPL-2.0-or-later
from io import BytesIO
import unittest
from zipfile import ZipFile, ZipInfo
from normalize_unsigned import normalize, manifest, NESTED


def pack(files, year):
    buf = BytesIO()
    with ZipFile(buf, 'w') as z:
        for name, data in sorted(files.items(), reverse=year == 2026):
            z.writestr(ZipInfo(name, (year, 1, 1, 0, 0, 0)), data)
    return buf.getvalue()


def apk(year, voice=b'hello', **extra):
    inner = pack({'sample': voice, 'second': b'2'}, year)
    return pack({'classes.dex': b'dex', 'AndroidManifest.xml': b'm',
                 'lib/armeabi/librockbox.so': b'elf',
                 NESTED[0]: pack({NESTED[1]: inner, 'skin': b's'}, year), **extra}, year)


class Packaging(unittest.TestCase):
    def test_stable(self):
        a, b = apk(2025), apk(2026)
        self.assertNotEqual(a, b)
        clean = normalize(a)
        self.assertEqual(clean, normalize(b))
        self.assertEqual(clean, normalize(clean))
        self.assertEqual(manifest(a), manifest(clean))
        self.assertNotEqual(clean, normalize(apk(2025, b'different')))

    def test_refuse(self):
        for data in (apk(2025, **{'META-INF/CERT.SF': b'x'}),
                     apk(2025) + b'APK Sig Block 42', apk(2025, **{'../x': b''}),
                     pack({'classes.dex': b'bad'}, 2026)):
            with self.assertRaises(ValueError):
                normalize(data)


if __name__ == '__main__':
    unittest.main()

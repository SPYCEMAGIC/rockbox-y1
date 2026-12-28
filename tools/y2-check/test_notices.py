# SPDX-License-Identifier: GPL-2.0-or-later
import unittest
from resources import ROOT, NOTICES, check_notices


class Licensing(unittest.TestCase):
    def test_notices(self):
        files = {'.rockbox/'+k:(ROOT/v).read_bytes() for k,v in NOTICES.items()}
        for name in ('MacClassic','MacClassic-Dark'):
            files['.rockbox/themes/'+name+'.cfg'] = b'Billy Blair, P Poorten, rockbox-y1'
            path = 'wps/'+name+'.wps'
            files['.rockbox/'+path] = (ROOT/path).read_bytes()
        check_notices(files,b'')
        for path in files:
            with self.assertRaises(ValueError):
                check_notices({k:v for k,v in files.items() if k != path},b'')
        with self.assertRaises(ValueError):
            check_notices(files,b'Leu/chainfire/libsuperuser/Shell;')


if __name__ == '__main__':
    unittest.main()

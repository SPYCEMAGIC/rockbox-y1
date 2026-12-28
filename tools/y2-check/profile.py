# SPDX-License-Identifier: GPL-2.0-or-later
"""Check source identity and the marker compatibility API. No device access."""
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

android = Path(os.environ['CHECK_ROOT']) / 'android'
doc = ET.parse(android / 'AndroidManifest.xml').getroot()
ns = '{http://schemas.android.com/apk/res/android}'
assert doc.get('package') == 'org.rockbox'
assert doc.get(ns + 'versionName') == 'y2-development-' + doc.attrib[ns + 'versionCode']
assert doc.find('application').get(ns + 'debuggable') == 'false'
marker = (android / 'src/org/rockbox/Y2Marker.java').read_text()
assert sorted(re.findall(r'public static void (\w+)\([^)]*\)\s*\{\s*\}', marker)) == [
    'installUncaughtExceptionHandler', 'write', 'write', 'writeDebugSnapshot']
for forbidden in ('java.io', 'FileWriter', 'setDefaultUncaughtExceptionHandler',
                  'android.os.Environment', 'android.util.Log'):
    assert forbidden not in marker
print('Y2 source profile and disabled marker callbacks checked')

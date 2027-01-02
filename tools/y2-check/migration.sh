#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
set -euo pipefail
out=$(mktemp -d)
trap 'rm -rf -- "$out"' EXIT
if [[ $# == 1 ]]; then
    unzip -p "$1" lib/armeabi/libmisc.so > "$out/libmisc.zip"
else
    python3 - "$out/libmisc.zip" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], 'w') as z:
    for path in ('themes/MacClassic.cfg', 'rocks/demos/pictureflow.rock',
                 'fonts/24-Terminus-Bold.fnt', 'docs/extra.txt'):
        z.writestr('.rockbox/'+path, path.encode())
    z.writestr('.rockbox/backdrops/MacClassic480.bmp',
               b'BM'+(9000).to_bytes(4,'little')+bytes(8994))
PY
fi
cd "$(dirname "$0")/../.."
javac --release 7 -proc:none -d "$out" tools/y2-check/migration/*.java android/src/org/rockbox/Y2Resources.java
java -ea -cp "$out" org.rockbox.TestResources "$out" "$out/libmisc.zip"

#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Compile one committed snapshot. No keys, USB, network or checkout mounts.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# != 2 || "$1" != /* || -e "$1" || -L "$1" ]]; then
    echo "Supply a new absolute output directory and a local Docker image ID" >&2
    exit 2
fi
out=$1
image=$2
[[ "$image" =~ ^sha256:[a-f0-9]{64}$ ]] || exit 2
[[ "$(docker image inspect --format '{{.Id}}' "$image")" == "$image" ]]
commit=$(git rev-parse --verify HEAD)
git diff --quiet "$commit" -- || { echo "Commit tracked changes first" >&2; exit 1; }
mkdir -m 700 "$out"
printf '%s\n' "$commit" > "$out/source.commit"
printf '%s\n' "$image" > "$out/toolchain.id"
git archive "$commit" | docker run --rm -i --pull never --platform linux/amd64 \
    --network none --cap-drop ALL --security-opt no-new-privileges --cpus=4 --memory=4g \
    --mount "type=bind,source=$out,target=/export" --env "VERSION=y2-${commit:0:12}" \
    --entrypoint /bin/bash "$image" -ec '
    export TZ=UTC LC_ALL=C
    mkdir /tmp/src /tmp/build
    tar --no-same-owner -xf - -C /tmp/src
    cd /tmp/build
    sed -i s/windows-x86_64/linux-x86_64/g /tmp/src/tools/configure
    printf "201\n480\n360\n" | /tmp/src/tools/configure
    grep -q "^#define LCD_WIDTH 480$" autoconf.h
    grep -q "^#define LCD_HEIGHT 360$" autoconf.h
    make -j4 unsigned-apk
    mv rockbox_unsigned.apk original.apk
    python3 -B /tmp/src/tools/y2-build/normalize_unsigned.py original.apk stable.apk
    zipalign 4 stable.apk rockbox_unsigned.apk
    zipalign -c 4 rockbox_unsigned.apk
    python3 -B /tmp/src/tools/y2-build/compare_payloads.py original.apk rockbox_unsigned.apk
    unzip -tq rockbox_unsigned.apk
    aapt dump xmltree rockbox_unsigned.apk AndroidManifest.xml > manifest.txt
    grep -q "android:debuggable.*)0x0$" manifest.txt
    grep -q "y2-development-" manifest.txt
    cp rockbox_unsigned.apk manifest.txt /export/
    cd /export
    sha256sum rockbox_unsigned.apk > SHA256SUMS
'
git show "$commit:tools/y2-check/resources.py" >/dev/null
[[ "$(git rev-parse HEAD)" == "$commit" ]]
git diff --quiet "$commit" -- android/src/org/rockbox/RockboxService.java tools/y2-check/resources.py
python3 -B tools/y2-check/resources.py --inventory "$out/rockbox_unsigned.apk" "$out/player.cdx.json"

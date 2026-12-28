#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
set -euo pipefail
cd "$(dirname "$0")/../.."
out=$(mktemp -d)
trap 'rm -rf -- "$out"' EXIT
javac --release 7 -proc:none -d "$out" tools/y2-check/TestViewers.java android/src/org/rockbox/Y2ViewerInstaller.java
java -ea -cp "$out" org.rockbox.TestViewers "$out"

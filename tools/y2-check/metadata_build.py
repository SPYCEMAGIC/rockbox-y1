# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the headless program from database.make's source set on macOS or Linux."""
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path(os.environ['CHECK_ROOT'])
INCLUDES = """
apps/gui firmware/kernel/include firmware/export firmware/include apps
apps/recorder lib/rbcodec lib/rbcodec/metadata lib/rbcodec/dsp tools/database
firmware/target/hosted firmware/target/hosted/android firmware lib/fixedpoint
lib/rbcodec/codecs firmware/asm
""".split()
SOURCES = """
apps/misc.c apps/tagcache.c firmware/common/itoa_buf.c firmware/common/crc32.c
firmware/common/pathfuncs.c firmware/common/strmemccpy.c firmware/common/strlcpy.c
firmware/common/strcasestr.c firmware/common/unicode.c firmware/target/hosted/debug-hosted.c
firmware/logf.c firmware/target/hosted/filesystem-unix.c firmware/target/hosted/filesystem-app.c
""".split()

# SPDX-License-Identifier: GPL-2.0-or-later
import os
from pathlib import Path
import subprocess,sys
e=Path(__file__).resolve().parent
r = Path(os.environ['CHECK_ROOT'])
includes=['apps/gui','firmware/kernel/include','firmware/export','firmware/include','apps','apps/recorder','lib/rbcodec','lib/rbcodec/metadata','lib/rbcodec/dsp','tools/database','firmware/target/hosted','firmware/target/hosted/android','firmware','lib/fixedpoint','lib/rbcodec/codecs','firmware/asm']
cc=['clang','-include',e/'host.h','-O2','-g','-ffunction-sections','-fdata-sections','-fno-strict-aliasing','-std=gnu11','-D__PCTOOL__','-DDBTOOL','-DROCKBOX','-DAPPLICATION=1','-DDEBUG','-I'+str(e)]+['-I'+i for i in includes]
sources=[e/'probe.c','apps/misc.c',e/'injected.c','firmware/common/itoa_buf.c','firmware/common/crc32.c','firmware/common/pathfuncs.c','firmware/common/strmemccpy.c','firmware/common/strlcpy.c','firmware/common/strcasestr.c','firmware/common/unicode.c','firmware/target/hosted/debug-hosted.c','firmware/logf.c','firmware/target/hosted/filesystem-unix.c','firmware/target/hosted/filesystem-app.c']+sorted(Path('lib/rbcodec/metadata').glob('*.c'))+sorted(Path('lib/fixedpoint').glob('*.c'))
subprocess.run(cc+(['-fsyntax-only']+sys.argv[1:] if len(sys.argv)>1 else sources+[('-Wl,-dead_strip' if sys.platform == 'darwin' else '-Wl,--gc-sections'),'-o',e/'db']),cwd=r,check=True)

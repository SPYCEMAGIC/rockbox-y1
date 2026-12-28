# SPDX-License-Identifier: GPL-2.0-or-later
import re,subprocess,shutil,sys
from test import HERE,wave,Path,tempfile,os
src = Path(os.environ['CHECK_ROOT'])
c=(src/'apps/tagcache.c').read_text().replace('#include "y2_generation.h"',(src/'apps/y2_generation.h').read_text())
a=c.index('static ssize_t read_tagfile_entry(')
hooks="""
static bool inject_fault(const char *name)
{
    static int n;
    const char *s = getenv(name);
    if (!s || ++n != atoi(s)) return false;
    fprintf(stderr,"Y2 TEST TRIGGERED\\n");
    errno = EIO;
    return true;
}
#define test_read(...) (inject_fault("BAD_READ") ? (ssize_t)-1 : read(__VA_ARGS__))
#define test_open(...) (inject_fault("BAD_OPEN") ? -1 : open(__VA_ARGS__))
#define test_open_pathfmt(...) (inject_fault("BAD_OPEN") ? -1 : open_pathfmt(__VA_ARGS__))
#define test_lseek(...) (inject_fault("BAD_SEEK") ? (off_t)-1 : lseek(__VA_ARGS__))
"""
(HERE/'injected.c').write_text(c[:a]+hooks+re.sub(r'\b(read|open|open_pathfmt|lseek)\(', r'test_\1(',c[a:]))
subprocess.run([sys.executable,'-B',HERE/'build.py'],cwd=src,check=True)
def run(d,op,**e):
 return subprocess.run([HERE/'db',op],cwd=d,capture_output=True,timeout=10,env={**os.environ,**e})
with tempfile.TemporaryDirectory(dir=HERE) as tmp:
 root=Path(tmp)/'seed'
 (root/'.rockbox').mkdir(parents=True)
 (root/'.y2-host-fixture').touch()
 (root/'a.wav').write_bytes(wave(1))
 assert run(root,'scan').returncode==0
 old=run(root,'browse')
 assert not old.returncode and b'Track 00001' in old.stdout
 (root/'b.wav').write_bytes(wave(2))
 dest=Path(tmp)/'trial'
 for failure in ['BAD_OPEN','BAD_READ','BAD_SEEK']:
  broken=[]
  for i in range(1,1201):
   shutil.copytree(root,dest)
   try:
    scan=run(dest,'scan',**{failure:str(i)})
    if b'Y2 TEST TRIGGERED' not in scan.stderr:break
    read=run(dest,'browse')
    if scan.returncode or read.returncode or (read.stdout!=old.stdout and not (len(read.stdout.splitlines())==2 and b'Track 00002' in read.stdout and old.stdout in read.stdout)):
     broken.append(i)
   finally:shutil.rmtree(dest)
  print(failure,i-1,broken,flush=True)
  assert 1<i<1200 and not broken, (failure,i,broken)

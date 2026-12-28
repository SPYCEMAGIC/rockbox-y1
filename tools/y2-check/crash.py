# SPDX-License-Identifier: GPL-2.0-or-later
from test import HERE,wave,Path,tempfile,os,subprocess
import shutil,sys
def call(folder,cmd,**env):
 return subprocess.run([HERE/'db',cmd],cwd=folder,env={**os.environ,**env},capture_output=True,timeout=12)
with tempfile.TemporaryDirectory(dir=HERE) as tmp:
 root=Path(tmp)/'seed'
 (root/'.rockbox').mkdir(parents=True)
 (root/'.y2-host-fixture').touch()
 (root/'a.wav').write_bytes(wave(1))
 assert call(root,'scan').returncode==0
 old=call(root,'browse')
 assert old.returncode==0 and b'Track 00001' in old.stdout,old
 replace=bool(os.getenv('REPLACE'))
 if replace:
  (root/'a.wav').write_bytes(wave(2))
  os.utime(root/'a.wav',(1800000000,1800000000))
 else:
  (root/'b.wav').write_bytes(wave(2))
 for mode in ['crash','space','short']:
  for i in range(1,401):
   dest=Path(tmp)/'tmp'
   shutil.copytree(root,dest)
   scan=call(dest,'scan',FAIL_WRITE=str(i),**({'CRASH':'1'} if mode=='crash' else {'SHORT':'1'} if mode=='short' else {}))
   read=call(dest,'browse')
   complete=read.returncode==0 and len(read.stdout.splitlines())==2 and b'Track 00002' in read.stdout and old.stdout in read.stdout
   if replace:
    complete=read.returncode==0 and read.stdout==b'/a.wav\tTrack 00002\tArtist 02\tAlbum 0000\n'
   if not (complete or (read.returncode==0 and read.stdout==old.stdout)):
    print('FAIL',mode,i,scan.returncode,read.returncode,read.stdout[:120]);sys.exit(1)
   if mode!='crash' and i < limit:
    assert not complete,(mode,i)
   shutil.rmtree(dest)
   if mode=='crash' and scan.returncode==0:
    assert complete
    limit=i
    break
   if mode!='crash' and i==limit:break
  assert 1<i<400, (mode,i)
  print(mode,'tested through',i)

 if replace: sys.exit(0)
 for case in ['ignore','pending','selector','truncated','rename','invalid_changed','legacy','lost','alias','nondirectory']+list(range(1,16)):
  dest=Path(tmp)/'tmp'
  shutil.copytree(root,dest)
  db=dest/'.rockbox'
  active=db/'.y2-a'
  env={}
  if case=='lost': (db/'database.y2').unlink()
  if case=='alias': (db/'.y2-b').symlink_to(active)
  if case=='nondirectory': (db/'.y2-b').write_bytes(b'other')
  if case=='ignore': (db/'database_commit.ignore').touch()
  if case=='pending': (active/'database_tmp.tcd').write_bytes(b'corrupt')
  if case=='selector': (db/'database.y2').write_bytes(b'Y2:C')
  if case=='truncated':
   f=active/'database_0.tcd'
   f.write_bytes(f.read_bytes()[:-1])
  if case=='rename': env['FAIL_RENAME']='1'
  if case=='invalid_changed':
   (dest/'a.wav').write_bytes(b'RIFF')
   os.utime(dest/'a.wav',(1800000000,1800000000))
  if case=='legacy':
   (db/'database.y2').unlink()
   for f in active.iterdir(): f.rename(db/f.name)
   active.rmdir()
  if isinstance(case,int):env['FAIL_SYNC']=str(case)
  scan=call(dest,'scan',**env)
  read=call(dest,'browse')
  if case in ['selector','truncated','lost']: assert read.returncode==3,(case,read)
  elif case in ['legacy',15] or (case=='pending' and os.getenv('REBUILD')): assert b'Track 00002' in read.stdout,(case,read)
  else: assert read.stdout==old.stdout and not read.returncode,(case,read)
  if case=='pending': assert (active/'database_tmp.tcd').read_bytes()==b'corrupt'
  shutil.rmtree(dest)
 print('guard, pending, malformed selector, corruption, rename, metadata, legacy, 15 sync checks passed')

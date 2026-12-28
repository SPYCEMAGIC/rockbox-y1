# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the MP4 metadata path plus extracted production CUE functions."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DB = HERE
sys.path.insert(0, str(DB))
from metadata_build import INCLUDES, SOURCES

ROOT = Path(os.environ['CHECK_ROOT'])
if len(sys.argv) == 2:
    ROOT = Path(sys.argv[1]).resolve()


def section(file, start, stop):
    text = (ROOT / file).read_text()
    a = text.index(start)
    return text[a:text.index(stop, a)]


def build(work):
    c = r"""
#define main unused_db_main
#include "database.c"
#undef main
#include <ctype.h>
#include <assert.h>
#include "misc.h"
#include "logf.h"
#include "settings.h"
#include "rbunicode.h"
#include "metadata.h"
#include "string-extra.h"
#include <stdlib.h>
#undef assert
#define assert(c) do { if (!(c)) { fprintf(stderr,"check failed: %s", #c); abort(); } } while(0)
struct user_settings global_settings;
"""
    c += section('apps/cuesheet.h', '#define MAX_NAME', '/* looks if')
    c += section('apps/cuesheet.c', '#define CUE_DIR', '/* takes care of seeking')
    c += section('apps/cuesheet.c', 'int cue_find_current_track(', '/* callback that gives')
    c += r"""
static struct cuesheet cue;
int main(int argc, char **argv) {
    struct mp3entry id3;
    struct cuesheet_file file;
    assert(argc == 3 && get_metadata_ex(&id3, -1, argv[1], 0));
    assert(id3.length==120000 && !id3.lead_trim);
    assert(id3.codectype == (!strcmp(argv[2],"aac") ? AFMT_MP4_AAC :
            !strcmp(argv[2],"he") ? AFMT_MP4_AAC_HE : AFMT_MP4_ALAC));
    if (!look_for_cuesheet_file(&id3,&file) || !parse_cuesheet(&file,&cue))
        return 0;
    assert(cue.curr_track == cue.tracks);
    if (file.pos)
        assert(!strcmp(cue.path,id3.path) && !strcmp(cue.file,id3.path));
    for (int i=0;i<cue.track_count;i++) {
        unsigned long t=cue.tracks[i].offset;
        if(i>0) assert(cue_find_current_track(&cue,t-1)==i-1);
        assert(cue_find_current_track(&cue,t)==i);
        printf("%lu\t%s\n",t,cue.tracks[i].title);
    }
}
"""
    src = work/'chapters.c'
    src.write_text(c)
    flags = ['-include',DB/'host.h','-O1','-std=gnu11','-D__PCTOOL__','-DDBTOOL',
             '-DROCKBOX','-DAPPLICATION=1','-DDEBUG','-ffunction-sections','-fdata-sections','-fno-strict-aliasing',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all']
    includes = ['-I'+str(DB)] + ['-I'+i for i in INCLUDES]
    sources = [src, *SOURCES, 'apps/qt_chapters.c']
    for folder in ['lib/rbcodec/metadata', 'lib/fixedpoint']:
        sources.extend(sorted((ROOT/folder).glob('*.c')))
    exe=work/'chapters'
    cmd=['clang',*flags,*includes,*sources,('-Wl,-dead_strip' if sys.platform == 'darwin' else '-Wl,--gc-sections'),'-o',exe]
    p=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
    if p.returncode:
        print('\n'.join(l for l in p.stderr.splitlines() if 'error:' in l or 'referenced from' in l))
        sys.exit(p.returncode)
    return exe


def box(name,payload):
    return struct.pack('>I4s',8+len(payload),name)+payload


def container(chapters):
    # Metadata-only ALAC stub. No encoded or playable media.
    alac=box(b'alac',bytes(28)+box(b'alac',bytes(24)+struct.pack('>I',44100)))
    stts=box(b'stts',struct.pack('>IIII',0,1,120,44100))
    return box(b'ftyp',b'M4A ')+box(b'moov',alac+stts+box(b'udta',chapters))+box(b'mdat',bytes(64))


def chpl(entries,version=1):
    header=bytes([version])+bytes(7 if version else 3)+bytes([len(entries)])
    return header+b''.join(struct.pack('>QB',ticks,len(name))+name for ticks,name in entries)


def words(*values):
    return struct.pack('>'+'I'*len(values),*values)


def quicktime(*, ref=2, enabled=True, wide=False, mode=b'text', reverse=False,
              invalid=None, nero=False, codec='alac', tags=(b'one',b'two',b'six'), fixed=False):
    def track(tid,active,kind,body,extra=b''):
        header=box(b'tkhd',words(int(active),0,0,tid)+bytes(68))
        handler=box(b'hdlr',bytes(8)+kind+bytes(12))
        timescale=0 if invalid=='scale' else 1000
        timing=box(b'mdhd',words(0,0,0,timescale,120000,0))
        media=timing+handler+box(b'minf',box(b'stbl',body))
        return box(b'trak',header+extra+box(b'mdia',media))
    ftyp=box(b'ftyp',b'M4B ')
    data=b''
    sizes=[]
    for title in tags:
        n=len(title) if invalid!='length' else 65535
        sample=struct.pack('>H',n)+title+box(b'encd',b'\0\0\x01\x00')
        data+=sample
        sizes.append(len(sample))
    alac=box(b'alac',bytes(28)+box(b'alac',bytes(24)+words(44100)))
    if codec!='alac':
        # AudioSpecificConfig for 44.1 kHz stereo AAC-LC or explicit HE-AAC.
        bits=(2<<27)|(4<<23)|(2<<19) if codec=='aac' else (5<<27)|(7<<23)|(2<<19)|(4<<15)|(2<<10)
        esds=bytes(4)+bytes([3,24,0,1,0,4,19])+bytes(13)+bytes([5,4])+words(bits)
        alac=box(b'mp4a',bytes(28)+box(b'esds',esds))
    audio=track(1,enabled,b'soun',box(b'stsd',words(0,1)+alac)+box(b'stts',words(0,1,120,44100)),
                box(b'tref',box(b'chap',words(ref))))
    def movie(base):
        desc=box(b'stsd',words(0,1)+box(mode,bytes(6)+b'\0\1'))
        runs=words(0,2,2,5000,1,110000)
        if invalid=='delta': runs=words(0,1,3,0)
        if invalid=='past': runs=words(0,1,3,120000)
        if invalid=='count': runs=words(0,1,4,5000)
        times=box(b'stts',runs)
        mapping=box(b'stsc',words(0,2,1,2,1,2 if invalid!='chunk' else 1,1,1))
        sizes_table=box(b'stsz',words(0,sizes[0],3) if fixed else words(0,0,3,*sizes))
        pos=0 if invalid=='offset' else base
        high=1 if invalid=='high' else 0
        offsets=box(b'co64',words(0,2,high,pos,0,base+sum(sizes[:2]))) if wide else box(b'stco',words(0,2,pos,base+sum(sizes[:2])))
        extra=box(b'edts',box(b'elst',words(0,1,120000,int(invalid=='edit'),65536)))
        body=desc+times+mapping+sizes_table+offsets
        if invalid=='ctts': body+=box(b'ctts',words(0,0))
        if invalid=='budget': body+=box(b'free',b'')*2100
        text=track(2,False,b'text',body,extra)
        tracks=(text+audio) if reverse else (audio+text)
        if nero: tracks+=box(b'udta',box(b'chpl',chpl([(0,b'Nero')])))
        return box(b'moov',tracks)
    return ftyp+movie(len(ftyp)+len(movie(0))+8)+box(b'mdat',data)


def exercise(work):
    exe=build(work)
    passed=0
    def check(payload,expected='',ext='m4b',sidecar=False,raw=False,qt=False,codec='alac'):
        nonlocal passed
        filename='Book.'+ext
        (work/filename).write_bytes(payload if qt else container(payload if raw else box(b'chpl',payload)))
        if sidecar:
            (work/'Book.cue').write_text('FILE "Book.m4b" WAVE\nTRACK 01 AUDIO\nTITLE "Manual"\nINDEX 01 00:00:00\n')
        p=subprocess.run([exe,'/'+filename,codec],cwd=work,capture_output=True,text=True,timeout=8)
        if p.returncode or p.stdout!=expected:
            raise AssertionError((passed,p.returncode,p.stdout[:200],expected[:200],p.stderr[-1500:]))
        passed+=1

    normal=[(0,b'One'),(123456789,'二'.encode())]
    check(chpl(normal),'0\tOne\n12345\t二\n')
    check(chpl(normal,0),'0\tOne\n12345\t二\n','M4A')
    check(chpl([(15000000,b'Part')]),'0\tBook.m4b\n1500\tPart\n')
    check(chpl([(0,b'')]),'0\t#1\n')
    check(chpl([(0,b'a'*239+'二'.encode())]),'0\t'+'a'*239+'\n')
    check(chpl([(i*10000,b'x') for i in range(99)]),''.join(f'{i}\tx\n' for i in range(99)))
    check(chpl([(i*10000,b'x') for i in range(100)]))
    check(chpl([(i*10000+10000,b'x') for i in range(99)]))
    for p in [b'',chpl([]),chpl(normal,2),chpl(normal)[:-1],chpl(normal)+b'x',
              chpl([(0,b'a'),(9999,b'b')]),chpl([(123456789,b'a'),(1,b'b')]),
              chpl([(1200000000,b'x')]),chpl([(2**64-1,b'x')])]:
        check(p)
    for invalid in [b'\0',b'\x80',b'\xc0\x81',b'\xed\xa0\x80',b'\xf4\x90\x80\x80',b'\xf0\x90']:
        check(chpl([(0,invalid)]))
    check(box(b'chap',b'\x00\x00\x00\x01'),raw=True)
    check(chpl(normal),ext='mp4')
    expected='0\tone\n5000\ttwo\n10000\tsix\n'
    check(quicktime(),expected,qt=True)
    for codec in ('aac','he'):
        check(quicktime(codec=codec),expected,qt=True,codec=codec)
        check(quicktime(codec=codec,nero=True),'0\tNero\n',qt=True,codec=codec)
    check(quicktime(mode=b'tx3g',reverse=True,wide=True,fixed=True),expected,ext='m4a',qt=True)
    check(quicktime(nero=True),'0\tNero\n',qt=True)
    for args in [dict(ref=8),dict(enabled=False),dict(mode=b'avc1'),dict(invalid='high',wide=True),
                 dict(tags=(b'\xff',b'two',b'six'))]:
        check(quicktime(**args),qt=True)
    for bad in ['offset','scale','length','edit','count','chunk','ctts','delta','past','budget']:
        check(quicktime(invalid=bad),qt=True)
    check(words(1000)+b'chpl'+chpl(normal),raw=True)
    check(words(4)+b'chpl'+chpl(normal),raw=True)
    check(quicktime(),'0\tManual\n',qt=True,sidecar=True)
    check(chpl(normal),'0\tManual\n',sidecar=True)
    print(f'{passed} cases passed')

with tempfile.TemporaryDirectory(dir=HERE) as tmp:
    exercise(Path(tmp))

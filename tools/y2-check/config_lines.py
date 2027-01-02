# SPDX-License-Identifier: GPL-2.0-or-later
"""Regression tests for complete-line parsing and UTF-8 startup reads."""
from pathlib import Path
import subprocess
import tempfile

apps = Path(__file__).resolve().parents[2] / 'apps'
misc = (apps / 'misc.c').read_text()
settings = (apps / 'settings.c').read_text()
src = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <stdlib.h>
#include <ctype.h>
#include <fcntl.h>
#include <unistd.h>
#define BOM_UTF_8_SIZE 3
#define BOM_UTF_8 "\xef\xbb\xbf"
#define logf(...) ((void)0)
#define settings_save() ((void)0)
#define settings_apply(x) ((void)0)
#define settings_apply_skins() ((void)0)
static int mode;
static ssize_t probe_read(int fd, void *p, size_t n) {
    return read(fd,p,mode==1 ? 1 : n);
}
static off_t probe_seek(int fd, off_t off, int where) {
    if(mode==2 && where==SEEK_SET) {errno=EIO; return -1;}
    return lseek(fd,off,where);
}
#define lseek probe_seek
#define read probe_read
static void string_to_cfg(char *key,char *value,bool *changed) {
    printf("%s=%s\n",key,value);
}
'''
src += misc[misc.index('int open_utf8('):misc.index('#ifdef HAVE_LCD_COLOR',misc.index('int open_utf8('))]
src += misc[misc.index('int read_line('):misc.index('#if !defined(CHECKWPS) && !defined(DBTOOL)',misc.index('int read_line('))]
src += misc[misc.index('bool settings_parseline('):misc.index('static void system_flush',misc.index('bool settings_parseline('))]
src += settings[settings.index('bool settings_load_config('):settings.index('/** Writing to a config file')]
src += r'''
int main(int argc,char **argv) {
    mode=atoi(argv[1]);
    if(mode==3) {
        int fd=open_utf8("test.cfg",O_RDONLY);
        assert(fd>=0 && lseek(fd,0,SEEK_CUR)==0);
        return close(fd);
    }
    return settings_load_config("test.cfg",false) ? 0 : 1;
}
'''
with tempfile.TemporaryDirectory() as d:
    p = Path(d)
    (p/'test.c').write_text(src)
    subprocess.run(['clang','-std=gnu11','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','test.c','-o','test'],cwd=p,check=True)
    def check(data, expected=b'', mode=0, code=0):
        (p/'test.cfg').write_bytes(data)
        r = subprocess.run(['./test',str(mode)],cwd=p,stdout=subprocess.PIPE)
        assert (r.returncode,r.stdout)==(code,expected),(r.returncode,r.stdout)
    for n in (127,254,1270):
        check(b'#'*n+b'resume index: 99\nvolume: 5\n',b'volume=5\n')
    check(b'volume: 7\x00junk\nvolume: 4',b'volume=4\n')
    check(b'x: '+b'A'*124+b'\r\n',b'x='+b'A'*124+b'\n')
    check(b'x: '+b'A'*125+b'\n')
    check(b'volume: 3\n',mode=2,code=1)
    for n in range(3):
        check(b'x'*n,mode=3)
    for bom in (b'',b'\xef\xbb\xbf'):
        for mode in (0,1):
            paths = ('/'+'音'*26+'x').encode()
            check(bom+b'database scan paths: '+paths+b'\r\nvolume: 1',
                  b'database scan paths='+paths+b'\nvolume=1\n',mode)
    print('PASS 14 line, boundary, UTF-8, short read and failed rewind cases')
    # Model the Android target menu, with tagcache and the external FM app.
    import re
    menu = (apps/'root_menu.c').read_text()
    table = menu.split('static struct menu_table menu_table[] = {',1)[1].split('};',1)[0]
    active = subprocess.check_output(
        ['clang','-E','-P','-x','c','-DHAVE_TAGCACHE','-DPLATFORM_ANDROID=1',
         '-DCONFIG_PLATFORM=1','-'],input=table.encode())
    order = b''.join(item+b', ' for item in re.findall(rb'\{\s*"([^"]+)"',active))
    assert b'fm_radio_app, ' in order and b'database, ' in order
    record = b'root menu order: '+order
    check(record+b'\r\n',b'root menu order='+order.rstrip()+b'\n')
    service = (apps.parent/'android/src/org/rockbox/RockboxService.java').read_text()
    body = service.split('private void writeDefaultConfig(',1)[1].split('Y2Resources.publishSettings',1)[0]
    defaults = re.findall(r'strm.write\("([^"\\]+)\\n"\);',body)
    pairs = [line.split(': ',1) for line in defaults if not line.startswith('#')]
    assert any(key=='database scan paths' for key,value in pairs)
    check(''.join(line+'\n' for line in defaults).encode(),
          ''.join(key+'='+value+'\n' for key,value in pairs).encode())
    print('PASS full Android menu bytes',len(record),'and literal service settings',
          len(pairs),'longest literal bytes',max(len(line.encode()) for line in defaults))

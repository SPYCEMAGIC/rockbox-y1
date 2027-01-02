# SPDX-License-Identifier: GPL-2.0-or-later
"""Transfer real files across Java extraction, C saves and fresh processes."""
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile
from settings import compile_host, service
from native_save import source, misc, shim, loader, reader, promote, writer

# Keep a single native settings entry. Use production UTF-8 open, parsing,
# path copying, staging and promotion. Stub the full registry and CRC.
c = shim[:shim.index('static char loaded')]
c += shim[shim.index('#define settings_save()'):].replace('#define read test_read','')
c += r'''
#include <ctype.h>
#define BOM_UTF_8_SIZE 3
#define BOM_UTF_8 "\xef\xbb\xbf"
struct filename_setting { const char *prefix,*suffix; int max_len; };
static char paths[81]="/sdcard";
#undef is_changed
#undef cfg_to_string
#define is_changed(s) (!(s)->flags && strcmp(paths,"/sdcard"))
#define cfg_to_string(s,v,n) strlcpy(v,paths,n)
'''
def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end,i)]

c += part(misc,'int open_utf8(', '#ifdef HAVE_LCD_COLOR')
c += part(misc,'char* skip_whitespace(', '#if !defined(CHECKWPS) && !defined(DBTOOL)')
c += part(misc,'bool settings_parseline(', 'static void system_flush')
c += part(source,'bool copy_filename_setting(', 'void string_to_cfg(')
c += r'''
static void string_to_cfg(char *name,char *value,bool *theme) {
    struct filename_setting spec={NULL,NULL,sizeof(paths)};
    if (!strcmp(name,settings[0].cfg_name))
        assert(copy_filename_setting(paths,sizeof(paths),value,&spec));
}
'''
c += reader+promote+loader+writer+r'''
int main(int argc,char **argv) {
    fault=atoi(argv[1]);
    settings_load();
    assert(!strcmp(paths,argv[2]));
    if(argc==4) {
        assert(strlcpy(paths,argv[3],sizeof(paths))<sizeof(paths));
        assert(settings_write_config(CONFIGFILE_TEMP,SETTINGS_SAVE_CHANGED));
    }
}
'''
java = '''
package org.rockbox;
import java.io.File;
class Reload {
''' + part(service,'private static final String Y2_RESOURCE_VERSION','};') + '''};
    public static void main(String[] args) throws Exception {
        File root=new File(".rockbox"), zip=new File(args[0]);
        final int cut=Integer.parseInt(args[1]);
        Y2Resources.install(zip,root,args[0].equals("old.zip") ? "y2-player-151"
                : Y2_RESOURCE_VERSION,Y2_REQUIRED_RESOURCE_FILES,
                new Y2Resources.Progress() {
                    public void update(int n,int total) {
                        if(n==cut) Runtime.getRuntime().halt(73);
                    }
                });
        assert Y2Resources.ready(zip,root,Y2_REQUIRED_RESOURCE_FILES);
        SettingsHost.main(new String[]{"config.cfg"});
    }
}
'''
if len(sys.argv)!=3:
    raise SystemExit('Pass previous and current unsigned APKs')
with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)
    folder=work/'.rockbox'
    folder.mkdir()
    compile_host(work)
    for apk,name in zip(sys.argv[1:],('old.zip','new.zip')):
        with ZipFile(apk) as z:
            (work/name).write_bytes(z.read('lib/armeabi/libmisc.so'))
    with ZipFile(work/'new.zip') as z:
        count=len(z.namelist())
    (work/'Reload.java').write_text(java)
    (work/'reload.c').write_text(c)
    def run(*cmd,cwd=work,status=0):
        result=subprocess.run(cmd,cwd=cwd)
        assert result.returncode==status,(cmd,result.returncode)
    run('javac','--release','7','-proc:none','-d','.','Reload.java')
    run('clang','-std=gnu11','-DCONFIG_PLATFORM=1','-fsanitize=address,undefined',
        '-fno-sanitize-recover=all','reload.c','-o','reload')
    run('java','-ea','org.rockbox.Reload','old.zip','0')
    live=folder/'config.cfg'
    pending=folder/'config.cfg.new'
    original=live.read_bytes()
    initial=next(s.split(': ',1)[1] for s in original.decode().splitlines()
                 if s.startswith('database scan paths: '))
    custom='/Music:/'+'音'*24
    assert len(custom.encode())==80
    run('../reload','0',initial,custom,cwd=folder)
    complete=pending.read_bytes()
    assert custom.encode() in complete
    for cut in (1,count//2,count):
        run('java','-ea','org.rockbox.Reload','new.zip',str(cut),status=73)
        assert not (folder/'y2_resource_version.txt').exists()
        assert live.read_bytes()==original and pending.read_bytes()==complete
    run('java','-ea','org.rockbox.Reload','new.zip','0')
    assert (folder/'y2_resource_version.txt').read_bytes()==b'y2-player-156\n'
    run('../reload','8',custom,cwd=folder)  # blocked backup, read pending
    assert live.read_bytes()==original and pending.read_bytes()==complete
    run('../reload','10',custom,cwd=folder,status=80)  # cut before promotion
    run('java','org.rockbox.SettingsHost','config.cfg')
    run('../reload','0',custom,cwd=folder)
    assert live.read_bytes()==complete and not pending.exists()
    assert (folder/'config.cfg.old').read_bytes()==original
    run('java','org.rockbox.SettingsHost','config.cfg')
    run('../reload','0',custom,'/sdcard',cwd=folder)
    run('java','org.rockbox.SettingsHost','config.cfg')
    run('../reload','0','/sdcard',cwd=folder)
    assert (folder/'config.cfg.old').read_bytes()==complete
    print('PASS Java defaults, 80-byte UTF-8 roots, three extraction exits, pending fallback, interrupted promotion, backup and default reset')

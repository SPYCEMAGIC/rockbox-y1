# SPDX-License-Identifier: GPL-2.0-or-later
"""Compile the live settings writer against disposable host file descriptors."""
from pathlib import Path
import subprocess
import tempfile
from settings import compile_host

source = (Path(__file__).resolve().parents[2]/"apps/settings.c").read_text()
writer = source[source.index("/* Android promotes .new"):source.index("static void flush_global_status_callback(void)\n{")]
promote = source[source.index("#if (CONFIG_PLATFORM & PLATFORM_ANDROID)\n/* Keep the current pathname live"):source.index("#endif /* ndef ROCKBOX_NO_TEMP_SETTINGS_FILE */")]
reader = source[source.index("bool settings_load_config("):source.index("/** Writing to a config file")]
misc = (Path(__file__).resolve().parents[2]/"apps/misc.c").read_text()
line_reader = misc[misc.index("int read_line("):misc.index("char* skip_whitespace(")]
loader = source[source.index("void settings_load(void)"):source.index("bool cfg_string_to_int(")]
shim = r'''
#include <assert.h>
#include <errno.h>
#define CONFIGFILE "config.cfg"
#define RESUMEFILE ".resume.cfg"
#define FIXEDSETTINGSFILE "fixed.cfg"
#define debug_available_settings() ((void)0)
#define settings_crc_changed() ((void)0)
#include <stdbool.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdarg.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#define PLATFORM_ANDROID 1
#define CONFIGFILE_TEMP "config.cfg.new"
#define RESUMEFILE_TEMP ".resume.cfg.new"
#define MAX_PATH 260
#define logf(...) ((void)0)
enum { SETTINGS_SAVE_CHANGED, SETTINGS_SAVE_SOUND, SETTINGS_SAVE_THEME,
       SETTINGS_SAVE_EQPRESET, SETTINGS_SAVE_RESUMEINFO, SETTINGS_SAVE_ALL };
enum { F_DEPRECATED=1, F_SOUNDSETTING=2, F_THEMESETTING=4,
       F_EQSETTING=8, F_RESUMESETTING=16 };
static const char rbversion[] = "Y2-test";
struct settings_list {const char *cfg_name; unsigned flags;};
static const struct settings_list settings[] = {
    {"database scan paths",0},{"resume index",F_RESUMESETTING}
};
static const int nb_settings=2;
#define is_changed(s) (!(s)->flags)
#define cfg_to_string(s,v,n) snprintf(v,n,"%s",(s)->flags ? "42" : "/Music")
static int fault, calls;
static int fdprintf(int fd, const char *fmt, ...) {
    char buf[512];
    va_list ap;
    va_start(ap,fmt);
    int n=vsnprintf(buf,sizeof(buf),fmt,ap);
    va_end(ap);
    assert(n>0 && n<(int)sizeof(buf));
    calls++;
    if (fault==calls) n--;
    int result=(int)write(fd,buf,n);
    if (fault==6) _exit(76);
    return result;
}
static int test_sync(int fd) {return (fault==3 || fault==12) ? -1 : fsync(fd);}
static int test_close(int fd) {int r=close(fd);return fault==4 ? -1 : r;}
static int test_rename(const char *a,const char *b) {
    if ((fault==8 || fault==15 || fault==16 || fault==17) && strstr(b,".old")) return -1;
    if (fault==9 && !strstr(a,".writing")) return -1;
    if (fault==10 && !strstr(a,".writing")) _exit(80);
    if (fault==7) _exit(77);
    return fault==5 ? -1 : rename(a,b);
}
static ssize_t test_write(int fd,const void *buf,size_t n) {
    if (fault==13) return write(fd,buf,n-1);
    if (fault==14) _exit(84);
    return write(fd,buf,n);
}
static char loaded[2][100];
static int channel, read_calls, failed_channel;
static int open_utf8(const char *name,int flags) {
    channel=name[0]=='.';
    read_calls=0;
    if (fault==16 && strstr(name,".new")) return -1;
    if (fault==18 && !strcmp(name,getenv("FAIL_LIVE"))) {errno=EIO;return -1;}
    return open(name,flags);
}
static ssize_t test_read(int fd,void *buf,size_t size) {
    if (fault==17 && failed_channel==channel && size==32 && ++read_calls==2) return -1;
    return read(fd,buf,size);
}
static bool settings_parseline(char *line,char **name,char **value) {
    snprintf(loaded[channel],sizeof(loaded[channel]),"%s",line);
    return false;
}
#define string_to_cfg(n,v,t) ((void)0)
#define settings_save() ((void)0)
#define settings_apply(x) ((void)0)
#define settings_apply_skins() ((void)0)
#define read test_read
#define write test_write
#define fsync test_sync
#define file_exists(f) (access(f,F_OK)==0)
#define close test_close
#define rename test_rename
'''
main = r'''
int main(int argc,char **argv) {
    assert(argc==3);
    fault=atoi(argv[2]);
    if (fault>=15) {
        int resume=argv[1][0]=='.';
        failed_channel=resume;
        if (fault==18) setenv("FAIL_LIVE",resume ? RESUMEFILE : CONFIGFILE,1);
        settings_load();
        bool unreadable=fault>=16;
        fault=0;
        bool saved=settings_write_config(argv[1],resume ? SETTINGS_SAVE_RESUMEINFO : SETTINGS_SAVE_CHANGED);
        if (!unreadable) assert(!strcmp(loaded[resume],"pending"));
        assert(saved==!unreadable);
        assert(settings_write_config(resume ? CONFIGFILE_TEMP : RESUMEFILE_TEMP,
            resume ? SETTINGS_SAVE_CHANGED : SETTINGS_SAVE_RESUMEINFO));
        return 0;
    }
    if (fault>=8) {
        bool resume=argv[1][0]=='.';
        rename_temp_file(argv[1],resume?".resume.cfg":"config.cfg",
                         resume?".resume.cfg.old":"config.cfg.old");
        return 0;
    }
    return settings_write_config(argv[1], argv[1][0]=='.' ?
        SETTINGS_SAVE_RESUMEINFO : SETTINGS_SAVE_CHANGED) ? 0 : 1;
}
'''
def run_tests(tmp):
    work=Path(tmp)
    compile_host(work)
    base=work/'.rockbox'
    base.mkdir()
    c=base/'save.c'
    c.write_text(shim+line_reader+reader+promote+loader+writer+main)
    exe=base/'save'
    for android in (0,1):
        subprocess.run(['clang','-std=gnu11','-Wall','-Werror','-Wno-unused-function',
                        '-DCONFIG_PLATFORM='+str(android),str(c),'-o',str(exe)],check=True)
        def run(name, fault=0, code=0):
            result=subprocess.run([str(exe),name,str(fault)],cwd=base)
            assert result.returncode==code,(name,fault,result.returncode)
        run('export.cfg')
        assert (base/'export.cfg').read_bytes().endswith(b'database scan paths: /Music\r\n')
    for name in ('config.cfg.new','.resume.cfg.new'):
        live=base/name[:-4]
        pending=base/name
        scratch=base/(name+'.writing')
        live.write_bytes(b'live')
        for fault in (1,2,3,4,5,6,7):
            if fault==2 and name.startswith('.'):
                continue
            pending.write_bytes(b'previous')
            run(name,fault,70+fault if fault>=6 else 1)
            assert pending.read_bytes()==b'previous' and live.read_bytes()==b'live'
            assert scratch.exists()==(fault>=6)
            run(name)
            expected=(b'resume index: 42\r\n' if name.startswith('.') else
                      b'# .cfg file created by rockbox Y2-test - http://www.rockbox.org\r\n\r\ndatabase scan paths: /Music\r\n')
            assert not scratch.exists() and pending.read_bytes()==expected
        scratch.symlink_to(live)
        run(name)
        assert live.read_bytes()==b'live'
        print('PASS',name,'short output, sync, close, rename, two process exits, retries and scratch link')

        old=base/(live.name+'.old')
        for broken in (b'',b'volume: -',b'one: ok\nsecond: partial'):
            pending.write_bytes(broken)
            run(name,11)
            assert live.read_bytes()==b'live' and pending.read_bytes()==broken
        run(name)
        old.write_bytes(b'prior backup')
        for fault in (8,12,13,14):
            run(name,fault,84 if fault==14 else 0)
            assert old.read_bytes()==b'prior backup'
            assert live.read_bytes()==b'live' and pending.read_bytes()==expected
        live.write_bytes(b'custom'*400)
        run(name,9)
        assert live.read_bytes()==b'custom'*400 and pending.read_bytes()==expected
        run(name,10,80)
        assert old.read_bytes()==b'custom'*400 and pending.read_bytes()==expected
        assert live.read_bytes()==b'custom'*400
        if name == 'config.cfg.new':
            subprocess.run(['java','org.rockbox.SettingsHost','config.cfg'],cwd=work,check=True)
        run(name,11)
        assert live.read_bytes()==expected and old.read_bytes()==b'custom'*400 and not pending.exists()
        print('PASS',name,'legacy torn tails, backup failure, promote failure, multi-buffer snapshot and restart')

    for name in ('config.cfg.new','.resume.cfg.new'):
        for fault in (15,16,17,18):
            for other in base.glob('*.new'):
                other.unlink()
            pending=base/name
            live=base/name[:-4]
            live.write_bytes(b'stale\n')
            pending.write_bytes(b'pending\n')
            run(name,fault)
            if fault==18:
                assert live.read_bytes()==b'pending\n' and not pending.exists()
                continue
            assert live.read_bytes()==b'stale\n'
            if fault>=16:
                assert pending.read_bytes()==b'pending\n'
        print('PASS',name,'pending fallback, unreadable protection, independent saves')


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run_tests(tmp)

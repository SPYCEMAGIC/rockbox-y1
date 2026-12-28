# SPDX-License-Identifier: GPL-2.0-or-later
"""Run the integrated Android root selector with simulated canonicalization errors."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
d=Path(__file__).resolve().parent
s=(Path(os.environ['CHECK_ROOT'])/'apps/tagcache.c').read_text()
a=s.index('static bool prepare_android_roots(')
impl=s[a:s.index('\n#endif',a)]
stub=r'''
#include <stdbool.h>
#include <errno.h>
#include <limits.h>
#include <string.h>
#include <stdio.h>
#include <assert.h>
#define MAX_STATIC_ROOTS 8
#define MAX_PATH 260
static char *resolve_test(char *p, char *out) {
    if (!strcmp(p,"/storage/sdcard1/Music") || !strcmp(p,"/sdcard/Music") || !strcmp(p,"custom")) {
        errno=ENOENT; return NULL;
    }
    if (!strcmp(p,"denied")) {errno=EACCES;return NULL;}
    if (!strcmp(p,"io")) {errno=EIO;return NULL;}
    if (!strcmp(p,"alias")) p="/storage/sdcard0/Music";
    if (!strcmp(p,"/sdcard")) p="/storage/sdcard0";
    if (!strcmp(p,"long")) {memset(out,'L',260);out[260]=0;return out;}
    return strcpy(out,p);
}
#define realpath(a,b) resolve_test((char *)(a),(b))
'''
checks=r'''
int main(void) {
    char *v[9]={"/storage/sdcard1/Music","/storage/sdcard0/Music","/sdcard/Music","/sdcard"};
    bool missing=false;
    assert(prepare_android_roots(v,4,&missing) && missing && !v[1] && !strcmp(v[0],"/storage/sdcard0"));
    char *w[9]={"alias","/storage/sdcard0/Music","/storage/sdcard0/Music2"};
    missing=false;
    assert(prepare_android_roots(w,3,&missing) && !missing && w[1] && !w[2]);
    char *x[9]={"/sdcard/Music","/storage/sdcard1/Music"};
    assert(!prepare_android_roots(x,2,&missing));
    char *fail[]={"custom","denied","io","long"};
    for(int i=0;i<4;i++){
        char *y[9]={"alias",fail[i]};
        assert(!prepare_android_roots(y,2,&missing));
    }
    char *z[9]={"/a","/a/b","/"};
    assert(prepare_android_roots(z,3,&missing)&&!strcmp(z[0],"/")&&!z[1]);
    puts("8 root selection checks passed");
}'''
with TemporaryDirectory(dir=d) as t:
 exe=Path(t)/'roots'
 run(['clang','-x','c','-std=gnu11','-O1','-Wall','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-','-o',exe],input=stub+impl+checks,text=True,check=True)
 run([exe],check=True)

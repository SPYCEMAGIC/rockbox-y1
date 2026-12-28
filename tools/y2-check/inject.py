# SPDX-License-Identifier: GPL-2.0-or-later
import os
from pathlib import Path
import re
base=Path(__file__).resolve().parent
app = Path(os.environ['CHECK_ROOT']) / 'apps'
s=(app/'tagcache.c').read_text()
s=s.replace('#include "y2_generation.h"',(app/'y2_generation.h').read_text() if (app/'y2_generation.h').exists() else '')
pos=s.index('static ssize_t db_write')
hook='''
static int injected_sync(int fd) {
    static int count;
    const char *fail = getenv("FAIL_SYNC");
    if (fail && ++count == atoi(fail)) {errno=EIO;return -1;}
    return fsync(fd);
}
static int injected_rename(const char *a, const char *b) {
    if (getenv("FAIL_RENAME")) {errno=EIO;return -1;}
    return rename(a,b);
}
static ssize_t injected_write(int fd, const void *p, size_t n) {
    static int count;
    const char *fail = getenv("FAIL_WRITE");
    if (fail && ++count == atoi(fail)) {
        if (getenv("CRASH")) _exit(88);
        if (getenv("SHORT")) return write(fd,p,n/2);
        errno = ENOSPC;
        return -1;
    }
    return write(fd,p,n);
}
'''
(base/'injected.c').write_text(s[:pos]+hook+re.sub(r'\bwrite\(', 'injected_write(', s[pos:].replace('fsync(', 'injected_sync(').replace('rename(', 'injected_rename(').replace('y2_transaction(path, false);','y2_transaction(path, getenv("REBUILD") != NULL);')))

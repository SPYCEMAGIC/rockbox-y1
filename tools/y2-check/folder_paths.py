# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the real picker with synthetic UI events, then parse saved paths."""
from pathlib import Path
import subprocess, tempfile

apps = Path(__file__).resolve().parents[2]/"apps"
picker = (apps/"plugins/db_folder_select.c").read_text()
misc = (apps/"misc.c").read_text()
settings = (apps/"settings.c").read_text()
header = (apps/"settings.h").read_text()
assert 'tagcache_scan_paths[MAX_PATHNAME+1]' in header
def part(s, start, end):
    a = s.index(start)
    return s[a:s.index(end,a)]
src = r'''
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <unistd.h>
#include <errno.h>
#define logf(...) ((void)0)
#define HZ 100
#define ID2P(x) 0
#define folder_get_name NULL
#define folder_action_callback NULL
#define folder_get_icon NULL
struct simplelist_info {void *get_name,*action_callback,*get_icon,*data;};
static struct {bool show_icons;} globals;
static int saves,warnings,accept;
static char space[512];
static char *names[2];
static void *getbuf(size_t *n) {*n=sizeof(space);return space;}
static void save(void) {saves++;}
static void warn(int a,int b) {warnings++;}
static int yes(int unused) {return accept;}
static void init(struct simplelist_info *i,char *s,int n,void *p) {i->data=p;}
static void show(struct simplelist_info *i);
static uint32_t hash(const char *s,int n,uint32_t h) {while(n--) h=h*33+*s++;return h;}
static struct api {
    typeof(globals) *global_settings;
    typeof(getbuf) *plugin_get_buffer;
    typeof(show) *simplelist_show_list;
    typeof(init) *simplelist_info_init;
    typeof(save) *settings_save;
    typeof(yes) *yesno_pop;
    typeof(warn) *splash;
    typeof(hash) *crc_32;
    typeof(strncasecmp) *strncasecmp;
    typeof(strlen) *strlen;
    typeof(strchr) *strchr;
    typeof(strlcpy) *strlcpy;
    typeof(strlcat) *strlcat;
    typeof(strcmp) *strcmp;
    typeof(snprintf) *snprintf;
} api={&globals,getbuf,show,init,save,yes,warn,hash,strncasecmp,strlen,strchr,strlcpy,strlcat,strcmp,snprintf}, *rb=&api;
''' + next(l for l in header.splitlines() if l.startswith('#define MAX_PATHNAME '))+'\n'
src += part(picker,'enum child_state {','static char* folder_alloc')
src += part(picker,'static size_t get_full_path(', '/* support function for rb->qsort')
src += next(l for l in (apps/'tagcache.h').read_text().splitlines()
            if l.startswith('#define TAGCACHE_MAX_SCAN_ROOTS ')) + '\n'
shared = src
src += r'''
static struct folder root, parent;
static struct child children[2];
static struct folder *load_root(void) {
    parent=(struct folder){.name=""};
    root=(struct folder){.name="/",.previous=&parent,.children=children,.children_count=0};
    return &root;
}
static void show(struct simplelist_info *i) {
    for(int j=0;j<2 && names[j];j++) {
        children[j]=(struct child){.name=names[j],.state=SELECTED};
        root.children_count++;
    }
}
#define count_items(r) 0
#define select_paths(r,s) 0
'''
src += picker[picker.index('\n}',picker.index('static int select_paths('))+2:picker.index('/* plugin entry point */')]
src += part(misc,'int read_line(', '#if !defined(CHECKWPS) && !defined(DBTOOL)')
src += part(misc,'bool settings_parseline(', 'static void system_flush')
src += 'struct filename_setting {const char *prefix,*suffix; int max_len;};\n'
src += part(settings,'bool copy_filename_setting(', 'void string_to_cfg(')
src += r'''
int main(int argc,char **argv) {
    char setting[MAX_PATHNAME+1]="/Previous", restored[MAX_PATHNAME+1]="";
    names[0]=argv[1];
    names[1]=argc==5 ? argv[4] : NULL;
    accept=atoi(argv[2]);
    bool changed=folder_select("Folders",setting,sizeof(setting),true);
    printf("%s %d %d %d\n",setting,changed,saves,warnings);
    fflush(stdout);
    assert(!strcmp(setting,argv[3]));
    assert(changed==!!strcmp(setting,"/Previous") && saves==changed);
    assert(warnings==(accept && !changed));
    FILE *f=tmpfile();
    assert(f);
    fprintf(f,"database scan paths: %s\r\n",setting);
    rewind(f);
    char line[128],*key,*value;
    assert(read_line(fileno(f),line,sizeof(line))>0);
    assert(settings_parseline(line,&key,&value));
    struct filename_setting spec={NULL,NULL,sizeof(restored)};
    assert(copy_filename_setting(restored,sizeof(restored),value,&spec));
    assert(!strcmp(setting,restored));
    fclose(f);
}
'''
with tempfile.TemporaryDirectory() as t:
    c=Path(t)/'picker.c'
    c.write_text(src)
    exe=c.with_suffix('')
    subprocess.run(['clang','-std=gnu11','-fsanitize=address,undefined','-fno-sanitize-recover=all',str(c),'-o',str(exe)],check=True)
    for name,second,yes,expected in [
        ('Music','B'*74,1,'/Previous'),('a'*79,None,1,'/'+'a'*79),
        ('a'*80,None,1,'/Previous'),('Music','B'*72,1,'/Music:/'+'B'*72),
        ('音'*26+'x',None,1,'/'+'音'*26+'x'),('音'*27,None,1,'/Previous'),
        ('Music','Books',0,'/Previous'),('Music','Books',1,'/Music:/Books'),
        ('Music','Bad:Name',1,'/Previous'),('Music','Trailing ',1,'/Previous'),
        ('a'*600,None,1,'/Previous')]:
        subprocess.run([str(exe),name,str(yes),expected]+([second] if second else []),cwd=t,check=True)
    print('PASS 11 picker cases and settings round trips')

# Exercise the real lookup, browser callback and serializer with a missing
# card, an empty mountpoint and a similarly named directory.
tree = shared + r'''
#undef folder_action_callback
#define MAX_PATH 260
#define ACTION_STD_OK 1
#define ACTION_STD_CONTEXT 2
#define ACTION_REDRAW 3
struct gui_synclist {void *data; int selected_item, nb_items;};
static struct child dirs[]={{"Music",NULL,COLLAPSED},{"Card2",NULL,COLLAPSED},
                            {"Empty",NULL,COLLAPSED},{"Books",NULL,COLLAPSED}};
static struct folder *load_folder(struct folder *parent,char *name) {
    static struct folder top,empty,music;
    static struct child album={"Live",NULL,COLLAPSED};
    if(!strcmp(name,"Music")) {
        music=(struct folder){name,&album,parent,1,2};
        return &music;
    }
    if(!strcmp(name,"/")) {
        top=(struct folder){name,dirs,parent,4,1};
        return &top;
    }
    if(!strcmp(name,"Empty") || !strcmp(name,"Books")) {
        empty=(struct folder){name,NULL,parent,0,2};
        return &empty;
    }
    return NULL;
}
'''
tree += part(picker,'struct folder* load_root(void)','static const char * folder_get_name')
tree += part(picker,'static int child_set_state_expand(', '/* plugin entry point */')
tree += r'''
static int toggles;
static void show(struct simplelist_info *info) {
    struct folder *root=info->data;
    struct gui_synclist list={root,4,count_items(root)};
    assert(dirs[0].state==SELECTED);
    assert(dirs[1].state==COLLAPSED && dirs[2].state!=SELECTED);
    folder_action_callback(ACTION_STD_OK,&list);
    while(toggles-->0) {
        assert(root->children_count==2);
        list.selected_item=list.nb_items-1;
        folder_action_callback(ACTION_STD_OK,&list);
    }
}
int main(int argc,char **argv) {
    struct folder *root=load_root();
    char many[MAX_PATHNAME+1]="";
    for(int i=0;i<40;i++) strlcat(many,i ? ":x" : "x",sizeof(many));
    assert(select_paths(root,many)==0 && root->children_count==41);
    assert(load_root()->children_count==1);
    char setting[MAX_PATHNAME+1];
    strlcpy(setting,argv[1],sizeof(setting));
    toggles=atoi(argv[2]);
    accept=atoi(argv[3]);
    bool changed=folder_select("Library",setting,sizeof(setting),
                               argc==5 || !strcmp(argv[5],"database"));
    printf("%s\n",setting);
    assert(changed==!!strcmp(argv[1],argv[4]) && saves==changed);
    assert(!strcmp(setting,argv[4]));
}
'''
with tempfile.TemporaryDirectory() as t:
    c=Path(t)/'tree.c'
    c.write_text(tree)
    exe=c.with_suffix('')
    subprocess.run(['clang','-std=gnu11','-fsanitize=address,undefined','-fno-sanitize-recover=all',str(c),'-o',str(exe)],check=True)
    for missing in ('/Card/Music','/Empty/Music','/storage/sdcard1/Music','/音楽','/'+'x'*69):
        old='/Music:'+missing
        for toggles,yes in [(0,1),(1,1),(2,1),(0,0)]:
            expected='/Music:/Books'+(':'+missing if toggles!=1 else '')
            if not yes or len(expected.encode())>80:
                expected=old
            subprocess.run([str(exe),old,str(toggles),str(yes),expected],cwd=t,check=True)
    print('PASS 20 missing-root edits, removal, reselection, cancellation and capacity cases')
    for count in (12,13):
        extra = ''.join(':/'+chr(97+i) for i in range(count-2))
        old = '/Music'+extra
        for kind in ('database','autoresume'):
            expected = old if count>12 and kind=='database' else '/Music:/Books'+extra
            subprocess.run([str(exe),old,'0','1',expected,kind],cwd=t,check=True)
    print('PASS 12 and 13 roots in database and autoresume')
    for parent in ('/Music', '/Music/','//Music//'):
        for child in ('/Music/Live','/Music/Missing'):
            for old in (child+':'+parent,parent+':'+child):
                for toggles in (0,1):
                    expected='/Music:/Books'+(':'+child if not toggles else '')
                    subprocess.run([str(exe),old,str(toggles),'1',expected],cwd=t,check=True)
    print('PASS 24 overlapping selection edits in both orders')

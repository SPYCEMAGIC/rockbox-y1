# SPDX-License-Identifier: GPL-2.0-or-later
"""Host checks for the Y2 LCD menu and Android settings boundary."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
menu = (root/'apps/menus/display_menu.c').read_text()
java = (root/'android/src/org/rockbox/RockboxService.java').read_text()
method = java[java.index('    public int displayTimeout('):java.index('    /* Android external apps')]
code = menu[menu.index('static int choose_display_timeout'):menu.index('MENUITEM_FUNCTION(display_timeout_item')]
c = r'''
#include <stdio.h>
#include <assert.h>
#include <stdbool.h>
#define ARRAYLEN(a) (sizeof(a)/sizeof(a[0]))
#define MENUITEM_STRINGLIST(n,title,cb,...) static const char *n[]={__VA_ARGS__}
#define MENU_ATTACHED_USB -10
#define HZ 100
static int current,observed,answer,requested,alerts,deny;
static int android_display_timeout(int old,int value){
    if(!value)return current;
    assert(old==current);
    requested=value;
    return deny ? -1 : value;
}
#define splash(t,s) (++alerts)
#define do_menu(m,index,p,b) (assert(ARRAYLEN(*(m))==8),observed=*(index),answer)
''' + code + r'''
int main(void){
    int ms[]={0,15000,30000,60000,120000,300000,600000,1800000};
    for(int i=0;i<8;i++){
        current=i ? ms[i] : 45000;
        for(answer=-10;answer<=8;answer++){
            requested=0;
            assert(choose_display_timeout()==(answer==-10 ? -10 : 0));
            assert(observed==i && alerts==0);
            assert(requested==(answer>0 && answer<8 && answer!=i ? ms[answer] : 0));
        }
    }
    current=-1;answer=1;requested=0;choose_display_timeout();
    assert(alerts==1 && !requested);
    current=60000;deny=1;choose_display_timeout();assert(alerts==2);
    puts("PASS 152 menu cases, read and write failures");
}
'''
j = '''
class Check {
    static class android {
        static class content {static class ContentResolver {}}
        static class provider {static class Settings {static class System {
            static String SCREEN_OFF_TIMEOUT="screen_off_timeout";
            static int value=45000, writes, fault;
            static int getInt(content.ContentResolver r,String key,int d){
                if(fault==1) throw new SecurityException();
                return value;
            }
            static boolean putInt(content.ContentResolver r,String key,int ms){
                writes++;
                if(fault==2) return false;
                if(fault==3) throw new SecurityException();
                if(fault!=4)value=ms;
                return true;
            }
        }}}
    }
    android.content.ContentResolver getContentResolver(){return new android.content.ContentResolver();}
''' + method + '''
    public static void main(String[] args){
        Check c=new Check();
        assert c.displayTimeout(0,0)==45000;
        assert c.displayTimeout(60000,15000)==-1;
        assert c.displayTimeout(45000,Integer.MAX_VALUE)==-1;
        assert android.provider.Settings.System.writes==0;
        for(int i=1;i<=4;i++){
            android.provider.Settings.System.fault=i;
            assert c.displayTimeout(45000,15000)!=15000;
        }
        android.provider.Settings.System.fault=0;
        int previous=45000;
        for(int ms:new int[]{15000,30000,60000,120000,300000,600000,1800000}){
            assert c.displayTimeout(previous,ms)==ms;
            assert c.displayTimeout(0,0)==ms;
            previous=ms;
        }
        System.out.println("PASS Android readback, stale selection, denied writes and all durations");
    }
}
'''
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    (d/'test.c').write_text(c)
    (d/'Check.java').write_text(j)
    for command in (['clang','-std=gnu11','-fsanitize=address,undefined','test.c','-o','test'],
                    ['./test'],['javac','--release','7','-proc:none','Check.java'],
                    ['java','-ea','Check']):
        subprocess.run(command,cwd=d,check=True)

# Check the actual LCD menu under Y2 and ordinary backlight configurations.
block = menu[menu.index('MAKE_MENU(lcd_settings'):menu.index('/*    LCD MENU',menu.index('MAKE_MENU(lcd_settings'))]
for defines,android in ((['-DCONFIG_PLATFORM=1'],True),
                        (['-DCONFIG_PLATFORM=0','-DHAVE_BACKLIGHT'],False)):
    result=subprocess.check_output(['clang','-E','-P','-x','c','-DPLATFORM_ANDROID=1',
                                    *defines,'-'],input=block,text=True)
    assert ('&android_brightness_slider_item' in result)==android
    assert ('&display_timeout_item' in result)==android
    assert ('&backlight_timeout' in result)!=android
print('PASS Android menu and native backlight menu isolation')

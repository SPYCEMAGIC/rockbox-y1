#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compile the Android book menu callbacks against a fake playback engine.

Checks UI dispatch and the generic stretch core on a synthetic stereo signal.
"""

import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(os.environ['CHECK_ROOT'])
SOURCE = (ROOT / "apps/onplay.c").read_text()
CALLBACKS = SOURCE[SOURCE.index("static bool book_can_navigate"):
                   SOURCE.index("MENUITEM_FUNCTION(book_speed_item")]
PRELUDE = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <limits.h>
#include <string.h>
#include <stdio.h>
#define INIT_ATTR
#define PITCH_SPEED_PRECISION 100L
#define PITCH_SPEED_100 (100L * PITCH_SPEED_PRECISION)
struct dsp_config;
#include "tdspeed.h"

#define ARRAYLEN(a) (sizeof(a) / sizeof((a)[0]))
#define ID2P(x) x
#define MENUITEM_STRINGLIST(name,title,cb,...) const char *name[]={__VA_ARGS__}
enum { HZ=100, LANG_FAILED, LANG_BOOK_BOUNDARY, ACTION_EXIT_MENUITEM, AUDIO_STATUS_PLAY };
struct cuesheet { int track_count; struct {unsigned long offset;} tracks[4]; };
struct mp3entry { struct cuesheet *cuesheet; unsigned long elapsed, length, frequency; };
struct menu_item_ex;
struct gui_synclist;
static struct { bool party_mode, prevent_skip, timestretch_enabled, cuesheet; } global_settings;
static struct cuesheet cue = {3, {{0},{3000},{9000}}};
static struct mp3entry track = { &cue, 0, 12000, 44100 };
static int status = AUDIO_STATUS_PLAY, msg, nav, armed, browse, saved, choice, initial;
static int32_t pitch = 10000, factor = 10000;
static bool enabled, alloc_ok=true, accepted=true, adjacent=true, has_track=true, cue_enabled;
static int audio_status(void) { return status; }
static struct mp3entry *audio_current_track(void) { return has_track ? &track : NULL; }
static bool confirm;
static bool yesno_pop(const char *text) { assert(text && *text); return confirm; }
static void report(int ticks, intptr_t text) {
    if (ticks==3*HZ) { assert(strstr((const char *)text,"Cuesheet")); msg=-1; }
    else { assert(ticks==HZ); msg=(int)text; }
}
#define splash(t,v) report(t,(intptr_t)(v))
static void browse_cuesheet(struct cuesheet *c) { assert(c==&cue); browse=1; }
static int wps_view_cur_playlist(void) { browse=2; return 0; }
static bool playlist_check(int d) { assert(d==1 || d==-1); return adjacent; }
static void audio_next(void) { nav=1; }
static void audio_prev(void) { nav=-1; }
static void audio_pre_ff_rewind(void) { assert(!armed); armed=1; }
static void audio_ff_rewind(long pos) { assert(armed); armed=0; nav=100+pos; }
static int32_t sound_get_pitch(void) { return pitch; }
int32_t dsp_get_timestretch(void) { return factor; }
bool dsp_timestretch_available(void) { return enabled; }
void dsp_timestretch_enable(bool on) { enabled=on && alloc_ok; }
void dsp_set_timestretch(int32_t v) { assert(enabled); if (accepted) factor=v; }
static void settings_save(void) { saved++; }
static void audio_set_cuesheet(bool on) { cue_enabled=on; }
static int do_menu(const char *(*rates)[7], int *selected, void *unused, bool hide)
{
    assert(!unused && !hide);
    initial=*selected;
    if (choice>=0 && choice<7)
    {
        static const char *expected[]={"0.75x","1.00x","1.10x","1.25x","1.50x","1.75x","2.00x"};
        assert(!strcmp((*rates)[choice], expected[choice]));
    }
    return choice;
}
"""
TEST = r"""
int main(void)
{
    book_chapters(); assert(browse==1);
    book_previous(); assert(msg==LANG_BOOK_BOUNDARY && nav==0);
    book_next(); assert(nav==3100);
    track.elapsed=3000; book_next(); assert(nav==9100);
    book_previous(); assert(nav==100);
    nav=msg=0; track.elapsed=11999; book_next();
    assert(msg==LANG_BOOK_BOUNDARY && nav==0);
    book_previous(); assert(nav==3100);
    nav=msg=0; track.length=3000; track.elapsed=0;
    book_next(); assert(msg==LANG_FAILED && nav==0 && !armed);
    track.cuesheet=NULL; browse=0; book_chapters(); book_next();
    assert(msg==-1 && !browse && !nav);
    global_settings.cuesheet=true;
    book_chapters(); book_next(); book_previous(); assert(!browse && !nav);
    confirm=true; book_chapters(); assert(browse==2);
    book_next(); assert(nav==1); book_previous(); assert(nav==-1);
    nav=msg=0; adjacent=false; book_next(); assert(nav==0 && msg==LANG_BOOK_BOUNDARY);
    adjacent=true; global_settings.party_mode=true; browse=0;
    book_next(); book_chapters(); assert(!nav && !browse);
    global_settings.party_mode=false; global_settings.prevent_skip=true;
    book_previous(); assert(!nav);
    global_settings.prevent_skip=false; has_track=false;
    book_next(); assert(!nav); has_track=true;
    global_settings.cuesheet=true;
    book_cue_callback(0,NULL,NULL); assert(!cue_enabled);
    book_cue_callback(ACTION_EXIT_MENUITEM,NULL,NULL); assert(cue_enabled);

    choice=-2; book_speed(); assert(!saved && !enabled && initial==1);
    choice=7; book_speed(); assert(!saved && !enabled);
    choice=3; status=0; book_speed(); assert(!saved && !enabled);
    status=AUDIO_STATUS_PLAY;
    track.frequency=96000; book_speed(); assert(!saved && !enabled);
    track.frequency=44100; alloc_ok=false; book_speed(); assert(!saved && !enabled);
    alloc_ok=true; accepted=false; book_speed(); assert(!saved && factor==10000);
    accepted=true;
    const int expected[]={7500,10000,11000,12500,15000,17500,20000};
    for (choice=0;choice<7;choice++)
    {
        book_speed(); assert(factor==expected[choice] && pitch==10000 && saved==choice+1);
        assert(global_settings.timestretch_enabled);
    }
    pitch=12500; choice=4; book_speed(); assert(factor==12000 && pitch==12500);
    choice=-2; book_speed(); assert(initial==4);
    pitch=5000; choice=6; book_speed(); assert(factor==12000 && saved==8);
    puts("Book controls: chapter, file, CUE setting and speed dispatch checked");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "books"
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-I",
                    ROOT / "lib/rbcodec/dsp", "-x", "c", "-", "-o", exe],
                   input=PRELUDE + CALLBACKS + TEST, text=True, check=True)
    subprocess.run([exe], check=True)

# Exercise the actual generic stretch core, independently of the UI stubs.
# Measure the duration and rising zero crossings of a synthetic test signal.
SOURCE_DSP = (ROOT / "lib/rbcodec/dsp/tdspeed.c").read_text()
CORE = SOURCE_DSP[SOURCE_DSP.index("#define MIN_RATE"):SOURCE_DSP.index("/** DSP interface")]
DSP_HEADER = r"""
#include <math.h>
struct dsp_buffer { int remcount; };
static int64_t ad_s32(int32_t a, int32_t b) { return llabs((int64_t)a-b); }
"""
DSP_TEST = r"""
int main(void)
{
    const int sample_rates[] = {8000, 22050, 44100, 48000};
    const int settings[] = {7500, 10000, 11000, 12500, 15000, 17500, 20000};
    for (int i=0; i<4; i++) buffers[i]=calloc(1,buffer_sizes[i]);
    int32_t left[MAX_INPUTCOUNT], right[MAX_INPUTCOUNT], *src[2]={left,right};
    for (int r=0; r<4; r++)
    {
        const int hz=sample_rates[r];
        tdspeed_state.channels=2;
        for (int k=0; k<7; k++)
        {
            const double target=settings[k]/10000.0;
            tdspeed_flush();
            bool active=tdspeed_update(hz, settings[k]);
            if (target==1.0) { assert(!active); continue; }
            assert(active);
            int crossed=0, total=0, last=0, input=0;
            while (input < hz*5)
            {
                for (int n=0; n<MAX_INPUTCOUNT; n++)
                    left[n]=right[n]=(int32_t)(1000000*sin((input+n)*6.283185307179586*373/hz));
                int used=0;
                int count=tdspeed_apply(outbuf,src,MAX_INPUTCOUNT,TDSOP_PROCESS,&used);
                assert(used>0 && used<=MAX_INPUTCOUNT);
                input+=used;
                for (int n=0; n<count; n++)
                {
                    assert(outbuf[0][n]==outbuf[1][n]);
                    if (last<=0 && outbuf[0][n]>0) crossed++;
                    last=outbuf[0][n];
                }
                total+=count;
            }
            double speed=(double)input/total, tone=(double)crossed*hz/total;
            printf("%d Hz %.2fx -> %.4fx %.2f Hz\n",hz,target,speed,tone);
            assert(fabs(speed/target-1)<0.02 && fabs(tone/373-1)<0.02);
        }
    }
    for (int i=0;i<4;i++) free(buffers[i]);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "stretch"
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-I",
                    ROOT / "lib/rbcodec/dsp", "-x", "c", "-", "-lm", "-o", exe],
                   input=PRELUDE.split("#define ARRAYLEN")[0] + DSP_HEADER + CORE + DSP_TEST,
                   text=True, check=True)
    subprocess.run([exe], check=True)

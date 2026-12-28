# Y2 developer map

Start with [the current branch](../README.md) and [contribution instructions](../CONTRIBUTING.md). Target Android 4.4.2, API 19, ARM, a 480 × 360 landscape display and physical controls. Test the desktop parts independently before proposing a hardware change.

| User action | Start here | Check |
|---|---|---|
| Launch or upgrade | [Activity](../android/src/org/rockbox/RockboxActivity.java), [service](../android/src/org/rockbox/RockboxService.java), [viewer installer](../android/src/org/rockbox/Y2ViewerInstaller.java) | Missing and corrupt viewers, existing settings, clean and upgraded profiles |
| Scan a library | [tagcache](../apps/tagcache.c), [generation management](../apps/y2_generation.h), [browser](../apps/tagtree.c) | Select roots, stage an inactive index, reopen after interruption, check row identity |
| Navigate books | [context menu](../apps/onplay.c), [CUE](../apps/cuesheet.c), [QuickTime](../apps/qt_chapters.c), [MP4](../lib/rbcodec/metadata/mp4.c) | First and last chapter, disabled CUE, sidecar priority, missing chapter tracks, file fallback and cancellation |
| Change speed or use the wheel | [keymap](../apps/keymaps/keymap-android.c), [stretch engine](../lib/rbcodec/dsp/tdspeed.c) | Press, repeat and release separately. Check pitch and speed independently |
| Package a viewer | [plugin selection](../apps/plugins/SOURCES.app_build), [Android build](../android/android.make) | Compile and verify the APK, then verify private viewer extraction with the Java fixture |
| Test skins | [skin sources](../wps), [skin generator](../wps/wpsbuild.pl) | Complete paths, long titles, no artwork, battery display, paused state and a chaptered book |

Run the quick checks first. Full mode adds synthetic WAV libraries, 60-level directories, process restarts, short writes and injected I/O failures. For a first contribution, add one failing synthetic case in [chapters.py](../tools/y2-check/chapters.py) or [roots.py](../tools/y2-check/roots.py), document the expected behaviour and then make it pass. Never use a mounted player as a fixture. The host tests exercise portions of the production code with stubs. Passing does not establish real storage durability, Bluetooth behaviour, FM reception, power consumption, cold startup, optical continuity or Android permission handling.

## Themes and translations

Rockbox themes use .cfg, .wps, .sbs and optional .fms files with matching fonts, images and backdrops. Stock JSON themes belong to another engine. Preserve user-installed themes. Provide source, licence, attribution, target dimensions, font dependencies and synthetic screenshots. Avoid personal metadata and commercial artwork. New UI strings belong in [the language source](../apps/lang/english.lang). Preserve string IDs and test long translations before submitting.

## Boundaries

The Android app uses the firmware's routing contract. This source build does not supply the proprietary Stock base, diagnostic FM service, boot images, protected calibration data or release signing keys. Developer build 151 is distinct from the V2.5 prerelease. The app's debug flag does not configure USB debugging in firmware. No physical testing is requested by these instructions.

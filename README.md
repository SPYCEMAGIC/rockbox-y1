# Rockbox for the Innioasis Y2 · player development

**Source only.** This branch extends the [V2.5 player](https://github.com/SPYCEMAGIC/rockbox-y1/commit/573485e9903ee01d0039558c355bb259cb509e1e). It is under development and has no associated firmware download. For support, visit [Y2-Rockbox](https://github.com/SPYCEMAGIC/Y2-Rockbox). The [upstream Y1 history](https://github.com/SPYCEMAGIC/rockbox-y1/tree/y1) credits the Rockbox team and the Android fork contributors, including [Chainfire/libsuperuser](https://github.com/Chainfire/libsuperuser). Y1 installation instructions do not apply to Y2.

[Start contributing](CONTRIBUTING.md) · [Architecture and test map](docs/Y2-DEVELOPMENT.md) · [Build an unsigned APK](tools/y2-build/README.md) · [Report privately](SECURITY.md)

## Player 156 · source review

[Issue 52](https://github.com/SPYCEMAGIC/Y2-Rockbox/issues/52) reported an empty LCD menu. Thanks to adamj02090830 for the report and proposed controls. This implementation reuses the brightness slider and offers a device-wide Android screen timeout from 15 seconds to 30 minutes. Back cancels timeout selection. Boot brightness is tracked separately.

Database and autoresume selections retain unavailable and nested paths. Rows marked ? can be deselected. An edit that exceeds storage or scan capacity leaves the previous selection intact. The [restart and migration checks](tools/y2-check/migration/README.md) cover interrupted saves, stale viewers and recovery. Physical testing remains open.

## What changed on 28 December 2026

* Development builds use their own version identity. Android application debugging is disabled. Legacy Y2 marker callbacks no longer install a crash handler or write snapshots to shared storage. Firmware USB debugging is controlled separately.

* The Android database worker builds an inactive index and switches generations after validation. Legacy data remains in place. Tests cover interrupted writes and absent storage roots. Hardware still needs power-loss, card-removal and concurrent playback tests.
* Audiobook work covers speed, chapter navigation, CUE and supported MP4 chapter metadata. QuickTime support requires a referenced chapter track with an unshifted timeline. File fallback asks before leaving the book.
* The Android plugin list includes the folder selector and pitch viewer. The installer checks both in app-private storage on startup. Test installation and launch on a clean device profile before claiming a fix. The complete APK, private diagnostic services, boot images and theme pack are outside this branch.

## Run the offline checks

Use macOS with Apple Clang or Ubuntu 24.04 with Clang, its sanitizer runtime and the C development headers. Use Python 3.11 or later. The runner uses temporary files and generated fixtures. No SDK, device, real library, vendor image or signing key is required.

```sh
python3 -B tools/y2-check/run.py
python3 -B tools/y2-check/run.py --full
```

The second command adds two 11,000-track layouts and fault injection. Run only the entry point above. Internal probes assume a disposable working directory. These checks exercise host code and extracted callbacks. They cannot verify Android memory limits, installation, playback quality or persistence after physical power loss. Legacy compiler warnings are visible.

## Contributing

Base player changes on `development/y2-player` in this repository. Use a fork and a small pull request with a synthetic reproduction and the test result. Keep firmware, keys, user media, identifiers, logs and private dumps out of submissions. Preserve attribution and [Rockbox licensing](docs/COPYING) including [third-party notices](docs/LICENSES). New test harness files are GPL-2.0-or-later. SPYCEMAGIC maintains the official branch and approves releases. Contributors retain rights in their own contributions.

## Android packaging checks for developers

The Y2 service checks the resources shipped in the stock source build, including MacClassic and its dark variant. Extra themes remain optional. The pitch and folder viewers are copied from packaged resources to private app storage. To test the installer on a host with JDK 17 and check a trusted local Android build, run these commands from this branch.

```sh
bash tools/y2-check/viewers.sh
python3 -B tools/y2-check/resources.py /path/to/rockbox_unsigned.apk
```

Pass a second local APK to compare nested payloads and exact archive bytes. A failure on differing archive bytes means build reproducibility remains open. These checks do not establish device compatibility or permission to release.

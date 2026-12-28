# Build an unsigned Y2 player APK

Use the [Y2 branch](https://github.com/SPYCEMAGIC/rockbox-y1/tree/development/y2-player). This guide compiles one committed snapshot in an offline Linux AMD64 container. It does not build a ROM, bootloader, installer or production signature. Never install this output on a player. The [host checks](../../README.md#run-the-offline-checks) need no Android tools.

## Prerequisites

Use Bash, Git, Python 3.11+, Docker with Linux AMD64 support, and a local toolchain image you trust. ARM Macs need x86-64 emulation. Allow at least 4 CPUs and 4 GiB for the container. Build only reviewed commits. The script mounts a fresh output directory and sends a Git archive over stdin. There is no home directory, keystore, USB, Docker socket or source checkout mount.

The verified toolchain uses Ubuntu 22.04, Java 8 for legacy compilation, SDK platform 19, build-tools 19.1.0 and NDK r10e. Java 17 runs the SDK manager. These old components are for compatibility. Isolate them from production services.

## Prepare a local image if needed

The [Dockerfile](Dockerfile) describes a bootstrap environment. This reconstruction path has not been independently verified from a blank machine. Package indexes and old SDK availability can change. The original build environment is not redistributed. Use only licensed copies from [Google’s SDK tools](https://developer.android.com/studio#command-line-tools-only) and the [Android NDK archive](https://github.com/android/ndk/wiki/Unsupported-Downloads). Do not substitute an unverified mirror or silently skip checks when an archive is unavailable.

| Linux archive | Required SHA-256 |
|---|---|
| android-ndk-r10e-linux-x86_64.zip | ee5f405f3b57c4f5c3b3b8b5d495ae12b660e03d2112e4ed5c728d349f1e520c |
| commandlinetools-linux-11076708_latest.zip | 2d2d50857e4eb553af5a6dc3ad507a17adf43d115264b1afc116f95c92e5e258 |

From the player checkout, copy the two archives from your own local directory. The example uses a temporary build context. Keep it and the resulting image private. The Dockerfile verifies both hashes. Image preparation requires networking and downloads packages. Read and accept the SDK terms yourself only if authorised.

```bash
context=$(mktemp -d)
cp tools/y2-build/{Dockerfile,.dockerignore} "$context/"
cp "$HOME/Downloads/android-ndk-r10e-linux-x86_64.zip" "$context/"
cp "$HOME/Downloads/commandlinetools-linux-11076708_latest.zip" "$context/"
docker build --platform linux/amd64 -t y2-sdk-base "$context"
docker run --name y2-sdk-setup --platform linux/amd64 -it \
  -e JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 y2-sdk-base \
  /opt/android/android-sdk/cmdline-tools/latest/bin/sdkmanager \
  --sdk_root=/opt/android/android-sdk 'platforms;android-19' 'build-tools;19.1.0'
```

Check that setup exited successfully before saving it. The SDK container name must be unused. Never put credentials into that container.

```bash
test "$(docker inspect --format '{{.State.ExitCode}}' y2-sdk-setup)" = 0 && \
docker commit --change 'ENV JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64' \
  --change 'CMD ["bash"]' y2-sdk-setup y2-sdk-local
```

## Compile locally

Use a clean checkout. The script excludes untracked files and refuses tracked edits. Commit intended edits on a private branch first. The reference local image ID for the maintainer's tests was `sha256:dfe9af045e53960c39d5db6d8ba2b873a095c3a4365f6a16a85882703f37d2c7`. It is a reference identifier, not a public registry address. A freshly prepared image will have its own ID.

```bash
image=$(docker image inspect --format '{{.Id}}' y2-sdk-local)
out=$(mktemp -d)
bash tools/y2-build/unsigned.sh "$out/one" "$image"
bash tools/y2-build/unsigned.sh "$out/two" "$image"
python3 -B tools/y2-check/resources.py "$out/one/rockbox_unsigned.apk" "$out/two/rockbox_unsigned.apk"
```

Each run records the source commit, toolchain ID, manifest inspection, APK SHA-256 and unsigned APK. The resource check requires 14 files including both viewers. The build normalises ordering and timestamps in the unsigned APK, resource ZIP and voice archive before four-byte alignment. It checks all member payloads and permissions against the original. Never apply this step to signed files. Repeat with the same commit and image, then require identical APK bytes. Treat any mismatch as unresolved. Report only the changed member names, tool versions and public commit ID.

If configuration fails, check the SDK paths, compiler version, available AMD64 support and whether build-tools 19.1.0 includes aapt. If resources fail, compare RockboxService.java with the ZIP inside libmisc.so. Do not copy a device's .rockbox folder into the build. The legacy install, signing and toolchain-download scripts are outside this procedure.

To isolate packaging differences, run this additional comparison. It checks each member’s bytes, compression method and external attributes, including voice files inside the nested language archive. It ignores ZIP order, timestamps and extra fields. It prints the separate exact-byte result. A successful payload comparison alone cannot establish reproducible archive bytes.

```bash
python3 -B tools/y2-build/compare_payloads.py "$out/one/rockbox_unsigned.apk" "$out/two/rockbox_unsigned.apk"
```

## Licence checks and inventory

The unsigned build also produces `player.cdx.json`, a CycloneDX 1.5 inventory of files and SHA-256 digests from the APK and its nested resource pack. It does not determine the licences of linked code, establish rights to assets or inventory a complete ROM. Pair it with the project rights register and the exact source commit. The build checks the original font and software licence files, theme credits and attribution link, and rejects the unused superuser classes. Run `python3 -B tools/y2-check/test_notices.py` for offline negative tests.

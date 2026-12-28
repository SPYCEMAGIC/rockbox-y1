# SPDX-License-Identifier: GPL-2.0-or-later
# Adapted for isolated Y2 builds on 2026-12-28.
FROM ubuntu:22.04@sha256:0e0a0fc6d18feda9db1590da249ac93e8d5abfea8f4c3c0c849ce512b5ef8982

ARG DEBIAN_FRONTEND=noninteractive

RUN dpkg --add-architecture i386 \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        android-sdk-libsparse-utils \
        build-essential \
        ca-certificates \
        curl \
        dos2unix \
        e2fsprogs \
        file \
        git \
        lib32stdc++6 \
        lib32z1 \
        openjdk-8-jdk \
        openjdk-17-jdk \
        python3 \
        rsync \
        unzip \
        zip \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

ENV ANDROID_ROOT=/opt/android \
    ANDROID_SDK_PATH=/opt/android/android-sdk \
    ANDROID_SDK_ROOT=/opt/android/android-sdk \
    ANDROID_NDK_PATH=/opt/android/android-ndk-r10e

# Local archives are supplied by the developer under the Android SDK terms.
COPY commandlinetools-linux-11076708_latest.zip android-ndk-r10e-linux-x86_64.zip /tmp/
RUN cd /tmp \
    && echo '2d2d50857e4eb553af5a6dc3ad507a17adf43d115264b1afc116f95c92e5e258  commandlinetools-linux-11076708_latest.zip' | sha256sum -c - \
    && echo 'ee5f405f3b57c4f5c3b3b8b5d495ae12b660e03d2112e4ed5c728d349f1e520c  android-ndk-r10e-linux-x86_64.zip' | sha256sum -c - \
    && mkdir -p "$ANDROID_SDK_PATH/cmdline-tools" \
    && unzip -q commandlinetools-linux-11076708_latest.zip -d "$ANDROID_SDK_PATH/cmdline-tools" \
    && mv "$ANDROID_SDK_PATH/cmdline-tools/cmdline-tools" "$ANDROID_SDK_PATH/cmdline-tools/latest" \
    && unzip -q android-ndk-r10e-linux-x86_64.zip -d "$ANDROID_ROOT" \
    && rm commandlinetools-linux-11076708_latest.zip android-ndk-r10e-linux-x86_64.zip

ENV JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 \
    PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/opt/android/android-sdk/platform-tools:/opt/android/android-sdk/build-tools/19.1.0:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

WORKDIR /workspace/y2-rbox

CMD ["bash"]

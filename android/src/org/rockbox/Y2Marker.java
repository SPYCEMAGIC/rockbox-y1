/* SPDX-License-Identifier: GPL-2.0-or-later
 * Y2 public player profile, modified 2026-12-28.
 */
package org.rockbox;

import android.content.Context;

/**
 * Compatibility surface for legacy diagnostic calls. The public player
 * leaves Android's exception handler intact and writes no marker files.
 * Boot route acknowledgement and resource versioning are separate APIs.
 */
public final class Y2Marker {
    private Y2Marker() {}

    public static void installUncaughtExceptionHandler() {}
    public static void write(Context context, String event) {}
    public static void write(Context context, String event, Throwable throwable) {}
    public static void writeDebugSnapshot(Context context, String event) {}
}

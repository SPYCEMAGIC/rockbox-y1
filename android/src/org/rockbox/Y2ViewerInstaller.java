/* Y2 viewer installation and resource validation, modified 2026-12-28. */
/* SPDX-License-Identifier: GPL-2.0-or-later */
package org.rockbox;

import java.io.File;
import java.io.FileOutputStream;
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.IOException;
import java.util.Enumeration;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.CRC32;

/** Synchronize viewer binaries from the bundled resources before JNI startup. */
final class Y2ViewerInstaller {
    private static final String PREFIX = ".rockbox/rocks/viewers/";

    static void sync(File resources, File dir) throws IOException {
        if (!dir.isDirectory() && !dir.mkdirs())
            throw new IOException("Cannot create private viewers directory");
        try (ZipFile zip = new ZipFile(resources)) {
            for (String name : new String[]{"pitch_screen.rock", "db_folder_select.rock"}) {
                ZipEntry entry = zip.getEntry(PREFIX + name);
                if (entry == null || entry.getSize() <= 0)
                    throw new IOException("Missing viewer " + name);
            }
            byte[] buffer = new byte[8192];
            Enumeration<? extends ZipEntry> entries = zip.entries();
            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                if (!entry.getName().startsWith(PREFIX))
                    continue;
                String name = entry.getName().substring(PREFIX.length());
                if (!name.matches("[A-Za-z0-9_.-]+[.]rock"))
                    continue;
                File dest = new File(dir.getCanonicalFile(), name);
                if (!dest.getCanonicalPath().startsWith(dir.getCanonicalPath() + File.separator)
                        || !dest.getCanonicalFile().equals(dest))
                    throw new IOException("Unexpected viewer destination");
                if (dest.isFile() && dest.length() == entry.getSize()
                        && matches(dest, zip, entry, buffer))
                    continue;
                File temp = File.createTempFile("viewer-", ".tmp", dir);
                try {
                    CRC32 crc = new CRC32();
                    try (InputStream in = zip.getInputStream(entry);
                         FileOutputStream out = new FileOutputStream(temp)) {
                        int count;
                        while ((count = in.read(buffer)) != -1) {
                            crc.update(buffer, 0, count);
                            out.write(buffer, 0, count);
                        }
                        out.getFD().sync();
                    }
                    if (temp.length() != entry.getSize() || crc.getValue() != entry.getCrc()
                            || !temp.renameTo(dest))
                        throw new IOException("Cannot install " + name);
                } finally {
                    if (temp.exists())
                        temp.delete();
                }
            }
        }
    }

    private static boolean matches(File dest, ZipFile zip, ZipEntry entry, byte[] buffer)
            throws IOException {
        try (java.io.DataInputStream actual = new java.io.DataInputStream(new FileInputStream(dest));
             InputStream expected = zip.getInputStream(entry)) {
            byte[] other = new byte[buffer.length];
            int count;
            while ((count = expected.read(buffer)) != -1) {
                actual.readFully(other, 0, count);
                for (int i = 0; i < count; ++i)
                    if (buffer[i] != other[i])
                        return false;
            }
            return actual.read() == -1;
        }
    }
}

/* Y2 resource migration, 2026-12-28. SPDX-License-Identifier: GPL-2.0-or-later */
package org.rockbox;

import java.io.*;
import java.util.Enumeration;
import java.util.zip.*;

/** Only bundled input. Individual replacements are staged. The marker commits last. */
final class Y2Resources {
    static final String MARKER = "y2_resource_version.txt";
    interface Progress { void update(int current, int total); }

    // A previous marker alone cannot establish that shared storage is intact.
    static boolean ready(File archive, File folder, String[] required) {
        try (ZipFile zip = new ZipFile(archive)) {
            File root = checkedRoot(folder);
            byte[] buf = new byte[16384];
            for (String name : required) {
                File file = target(root, name);
                ZipEntry entry = zip.getEntry(".rockbox/" + name);
                if (!file.isFile() || file.length() == 0 || entry == null || entry.getSize() <= 0)
                    return false;
                if (name.startsWith("rocks/")) {
                    if (file.length() != entry.getSize()) return false;
                    CRC32 crc = new CRC32();
                    try (InputStream in = new FileInputStream(file)) {
                        int n;
                        while ((n = in.read(buf)) != -1) crc.update(buf, 0, n);
                    }
                    if (crc.getValue() != entry.getCrc()) return false;
                } else if (truncatedBackdrop(name, file, zip, entry)) {
                    return false;
                }
            }
            return true;
        } catch (IOException e) {
            return false;
        }
    }

    private static File checkedRoot(File folder) throws IOException {
        File root = folder.getCanonicalFile();
        if (!root.equals(new File(folder.getAbsoluteFile().getParentFile().getCanonicalFile(),
                                 folder.getName())))
            throw new IOException("Resource root redirected");
        return root;
    }

    // A valid smaller custom BMP must survive. Only repair an exact prefix of
    // a bundled BMP whose own header declares the full, larger file size.
    private static boolean truncatedBackdrop(String name, File file, ZipFile zip,
                                             ZipEntry entry) throws IOException {
        long size = file.length();
        if (!name.startsWith("backdrops/") || !name.endsWith(".bmp")
                || size <= 0 || size >= entry.getSize() || entry.getSize() < 6) return false;
        try (DataInputStream original = new DataInputStream(zip.getInputStream(entry));
             DataInputStream local = new DataInputStream(new FileInputStream(file))) {
            byte[] a = new byte[8192], b = new byte[8192];
            original.readFully(a, 0, 6);
            if (a[0] != 'B' || a[1] != 'M') return false;
            long declared = 0;
            for (int i = 5; i >= 2; i--) declared = declared * 256 + (a[i] & 255);
            if (declared != entry.getSize()) return false;
            int chunk = (int)Math.min(size, 6);
            while (true) {
                local.readFully(b, 0, chunk);
                for (int j = 0; j < chunk; j++) if (a[j] != b[j]) return false;
                size -= chunk;
                if (size == 0) return local.read() == -1;
                chunk = (int)Math.min(size, a.length);
                original.readFully(a, 0, chunk);
            }
        }
    }

    static void install(File archive, File folder, String version, String[] required,
                        Progress progress) throws IOException {
        File root = checkedRoot(folder);
        if (!root.isDirectory() && !root.mkdirs()) throw new IOException("Resource directory");
        File marker = target(root, MARKER);
        byte[] buf = new byte[32768];
        try (ZipFile zip = new ZipFile(archive)) {
            for (String name : required) {
                ZipEntry e = zip.getEntry(".rockbox/" + name);
                if (e == null || e.getSize() <= 0) throw new IOException("Incomplete resources");
            }
            if (marker.exists() && (!marker.isFile() || !marker.delete()))
                throw new IOException("Cannot invalidate old marker");
            Enumeration<? extends ZipEntry> entries = zip.entries();
            int i = 0;
            while (entries.hasMoreElements()) {
                ZipEntry e = entries.nextElement();
                String path = e.getName();
                if (!path.startsWith(".rockbox/")) throw new IOException("Resource prefix");
                if (!e.isDirectory()) {
                    String name = path.substring(9);
                    File dest = target(root, name);
                    boolean editable = name.startsWith("themes/") || name.startsWith("wps/")
                        || name.startsWith("backdrops/") || name.startsWith("fonts/")
                        || name.startsWith("icons/") || name.startsWith("eqs/")
                        || name.endsWith(".config") || name.endsWith(".cfg");
                    if (dest.equals(marker)) throw new IOException("Reserved name");
                    boolean preserve = editable && dest.isFile() && dest.length() > 0;
                    boolean repair = preserve && truncatedBackdrop(name, dest, zip, e);
                    if (!preserve || repair) {
                        try (InputStream in = zip.getInputStream(e)) {
                            replace(dest, in, e.getSize(), e.getCrc(), buf, repair);
                        }
                    }
                }
                progress.update(++i, zip.size());
            }
        }
        if (!ready(archive, root, required)) throw new IOException("Resource verification failed");
        byte[] bytes = (version + "\n").getBytes("UTF-8");
        CRC32 crc = new CRC32();
        crc.update(bytes);
        replace(marker, new ByteArrayInputStream(bytes), bytes.length, crc.getValue(), buf);
    }

    private static File target(File root, String path) throws IOException {
        File f = new File(root, path);
        if (path.length() == 0 || path.startsWith("/") || path.indexOf('\\') >= 0
                || !f.getCanonicalFile().equals(f) || f.equals(root))
            throw new IOException("Invalid resource path");
        return f;
    }

    // Compare bytes without normalising newlines or replacing malformed UTF-8.
    private static String settingsPrefix(File file, int limit) throws IOException {
        int size = (int)Math.min(file.length(), limit);
        byte[] bytes = new byte[size];
        try (DataInputStream in = new DataInputStream(new FileInputStream(file))) {
            in.readFully(bytes);
        }
        return new String(bytes, "ISO-8859-1");
    }

    // Only render defaults for a missing file, a partial header or a possible
    // prior template. Recheck the complete contents before replacing anything.
    static boolean needsDefaults(File dest, String kind, String version) throws IOException {
        if (!dest.exists()) return true;
        String first = "# " + kind + " generated by RockboxService\n";
        String prefix = first + "# y2 " + kind + " version: ";
        String header = prefix + version + "\n";
        if (!dest.isFile() || dest.length() < first.length() || dest.length() > 16384)
            return false;
        String actual = settingsPrefix(dest, header.length() + 1);
        return header.startsWith(actual)
                || ("27".equals(version) && actual.startsWith(prefix + "26\n"));
    }

    private static boolean matchesTemplate(File file, byte[] bytes) throws IOException {
        if (!file.exists()) return true;
        if (!file.isFile() || file.length() > bytes.length) return false;
        String rendered = new String(bytes, "ISO-8859-1");
        int first = rendered.indexOf('\n') + 1;
        int header = rendered.indexOf('\n', first) + 1;
        if (first == 0 || header <= first) return false;
        String actual = settingsPrefix(file, bytes.length + 1);
        if (actual.length() != file.length()) return false;
        if (actual.length() >= first && rendered.substring(0, header).startsWith(actual))
            return true;
        String version = rendered.substring(first, header);
        return version.endsWith(" version: 27\n")
                && actual.equals(rendered.substring(0, header - 3) + "26\n"
                                 + rendered.substring(header));
    }

    // Never truncate the live defaults before rendering and syncing a replacement.
    static boolean publishSettings(File dest, byte[] bytes) throws IOException {
        String name = dest.getName();
        if (!("config.cfg".equals(name) || "shortcuts.txt".equals(name))
                || bytes.length == 0 || bytes[bytes.length - 1] != '\n')
            throw new IOException("Incomplete settings");
        File root = checkedRoot(dest.getAbsoluteFile().getParentFile());
        File file = target(root, name);
        if (!matchesTemplate(file, bytes)) return false;
        CRC32 crc = new CRC32();
        crc.update(bytes);
        replace(file, new ByteArrayInputStream(bytes), bytes.length, crc.getValue(),
                new byte[8192]);
        return true;
    }

    static void replace(File dest, InputStream in, long size, long expected, byte[] buf)
            throws IOException {
        replace(dest, in, size, expected, buf, false);
    }

    private static void replace(File dest, InputStream in, long size, long expected,
                                byte[] buf, boolean repair) throws IOException {
        File parent = dest.getParentFile();
        if (!parent.isDirectory() && !parent.mkdirs()) throw new IOException("Resource parent");
        File tmp = File.createTempFile(".y2-", ".tmp", parent);
        try {
            CRC32 crc = new CRC32();
            long total = 0;
            try (FileOutputStream out = new FileOutputStream(tmp)) {
                int n;
                while ((n = in.read(buf)) != -1) {
                    out.write(buf, 0, n);
                    crc.update(buf, 0, n);
                    total += n;
                }
                if (total != size || crc.getValue() != expected)
                    throw new IOException("Incomplete resource");
                out.getFD().sync();
            }
            // Don't move the original until the replacement is durable. If the
            // process dies between renames the backup remains and retry installs
            // the missing file. Never reuse a user-selected backup filename.
            File backup = null;
            if (repair) {
                backup = File.createTempFile(".y2-recovered-", ".bak", parent);
                if (!dest.renameTo(backup)) {
                    backup.delete();
                    throw new IOException("Resource backup");
                }
            }
            if (!tmp.renameTo(dest)) {
                if (backup != null && !dest.exists()) backup.renameTo(dest);
                throw new IOException("Resource commit");
            }
        } finally {
            if (tmp.exists()) tmp.delete();
        }
    }
}

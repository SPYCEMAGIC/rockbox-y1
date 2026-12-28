// SPDX-License-Identifier: GPL-2.0-or-later
package org.rockbox;
import java.io.*;
import java.nio.file.*;
import java.util.zip.*;

public final class TestResources {
    static final String[] needed = {"themes/MacClassic.cfg", "rocks/demos/pictureflow.rock",
        "backdrops/MacClassic480.bmp", "fonts/24-Terminus-Bold.fnt"};
    static final Y2Resources.Progress ok = new Y2Resources.Progress() {
        public void update(int n, int total) { assert n <= total; }
    };
    public static void main(final String[] args) throws Exception {
        if (args.length == 3) {
            Y2Resources.install(new File(args[1]),new File(args[0]),"interrupted",needed,
                new Y2Resources.Progress() {
                    public void update(int n,int total) {
                        if (n == Integer.parseInt(args[2])) Runtime.getRuntime().halt(73);
                    }
                });
            throw new AssertionError("Did not interrupt");
        }
        Path folder = Files.createTempDirectory(Paths.get(args[0]), "migration");
        File root = folder.toFile();
        Path marker = folder.resolve("y2_resource_version.txt");
        Path theme = folder.resolve(needed[0]);
        Path config = folder.resolve("config.cfg");
        Path plugin = folder.resolve(needed[1]);
        byte[] user = "custom settings".getBytes("UTF-8");
        File zip = new File(args[1]);
        Y2Resources.install(zip,root,"a",needed,ok);
        assert Files.size(theme) > 0 && Files.size(plugin) > 0;
        Files.write(theme,user);
        Files.write(config,user);
        try {
            Y2Resources.install(zip,root,"b",needed,new Y2Resources.Progress() {
                public void update(int n,int total) { if(n == total) throw new IllegalStateException(); }
            });
            throw new AssertionError();
        } catch(IllegalStateException expected) { assert !Files.exists(marker); }
        byte[] before = Files.readAllBytes(plugin);
        for(int i=0;i<3;i++) {
            InputStream in = i == 0 ? new InputStream() {
                public int read() throws IOException { throw new IOException("read fault"); }
            } : new ByteArrayInputStream(user);
            try {
                Y2Resources.replace(plugin.toFile(),in,i == 1 ? 999 : user.length,0,new byte[16]);
                throw new AssertionError();
            } catch(IOException expected) {
                assert java.util.Arrays.equals(before,Files.readAllBytes(plugin));
            }
        }
        Files.write(plugin,user);
        Y2Resources.install(zip,root,"b",needed,ok);
        assert java.util.Arrays.equals(before,Files.readAllBytes(plugin));
        assert java.util.Arrays.equals(user,Files.readAllBytes(theme));
        assert java.util.Arrays.equals(user,Files.readAllBytes(config));
        assert "b\n".equals(new String(Files.readAllBytes(marker),"UTF-8"));
        assert Y2Resources.ready(zip,root,needed);
        Path image = folder.resolve(needed[2]);
        byte[] bmp = Files.readAllBytes(image);
        // Valid single-pixel 24-bit BMP with its own shorter length.
        byte[] custom = new byte[58];
        custom[0] = 'B';
        custom[1] = 'M';
        custom[2] = 58;
        custom[10] = 54;
        custom[14] = 40;
        custom[18] = custom[22] = custom[26] = 1;
        custom[28] = 24;
        custom[34] = 4;
        Files.write(image,custom);
        assert Y2Resources.ready(zip,root,needed);
        Y2Resources.install(zip,root,"new",needed,ok);
        assert java.util.Arrays.equals(custom,Files.readAllBytes(image));
        byte[] modified = java.util.Arrays.copyOf(bmp,8200);
        modified[8199] ^= 1;
        Files.write(image,modified);
        assert Y2Resources.ready(zip,root,needed);
        Y2Resources.install(zip,root,"new",needed,ok);
        assert java.util.Arrays.equals(modified,Files.readAllBytes(image));
        for (int len : new int[]{1,5,6,8198,bmp.length-1}) {
            byte[] partial = java.util.Arrays.copyOf(bmp,len);
            Files.write(image,partial);
            assert !Y2Resources.ready(zip,root,needed);
            Y2Resources.install(zip,root,"new",needed,ok);
            assert java.util.Arrays.equals(bmp,Files.readAllBytes(image));
            int found = 0;
            for (File f : image.getParent().toFile().listFiles())
                if (f.getName().endsWith(".bak") &&
                    java.util.Arrays.equals(partial,Files.readAllBytes(f.toPath()))) found++;
            assert found == 1;
        }
        // Emulate a crash between moving a partial file and installing the new one.
        Path saved = image.resolveSibling(".y2-recovered-existing.bak");
        Files.move(image,saved);
        assert !Y2Resources.ready(zip,root,needed);
        Y2Resources.install(zip,root,"new",needed,ok);
        assert java.util.Arrays.equals(bmp,Files.readAllBytes(saved));
        assert java.util.Arrays.equals(bmp,Files.readAllBytes(image));
        byte[] bad = before.clone();
        bad[bad.length-1] ^= 1;
        Files.write(plugin,bad);
        assert !Y2Resources.ready(zip,root,needed);
        final Path changed = plugin;
        final byte[] corrupt = bad;
        try {
            Y2Resources.install(zip,root,"new",needed,new Y2Resources.Progress() {
                public void update(int n,int total) {
                    if (n == total) try { Files.write(changed,corrupt); }
                    catch (IOException e) { throw new AssertionError(e); }
                }
            });
            throw new AssertionError("Bad CRC committed");
        } catch(IOException expected) { assert !Files.exists(marker); }
        int count;
        try (ZipFile source = new ZipFile(zip)) { count = source.size(); }
        for (int cut : new int[]{1,count/2,count}) {
            Files.write(marker,"prior".getBytes("UTF-8"));
            Process proc = new ProcessBuilder(System.getProperty("java.home")+"/bin/java",
                "-ea","-cp",System.getProperty("java.class.path"),TestResources.class.getName(),
                root.toString(),zip.toString(),Integer.toString(cut)).inheritIO().start();
            assert proc.waitFor() == 73;
            assert !Files.exists(marker);
            Y2Resources.install(zip,root,"retry",needed,ok);
            assert Y2Resources.ready(zip,root,needed);
            assert java.util.Arrays.equals(before,Files.readAllBytes(plugin));
            assert java.util.Arrays.equals(user,Files.readAllBytes(theme));
            assert java.util.Arrays.equals(user,Files.readAllBytes(config));
            assert "retry\n".equals(new String(Files.readAllBytes(marker),"UTF-8"));
        }
        Path alias = folder.resolveSibling("root-alias");
        Files.createSymbolicLink(alias,folder);
        assert !Y2Resources.ready(zip,alias.toFile(),needed);
        System.out.println("PASS 5 truncated BMP boundaries, retained backups, changed BMP, same-size CRC, marker veto, 3 abrupt process exits and retries");
        Files.delete(plugin);
        Files.createSymbolicLink(plugin,config);
        try {
            Y2Resources.install(zip,root,"c",needed,ok);
            throw new AssertionError();
        } catch(IOException expected) {
            assert !Files.exists(marker) && java.util.Arrays.equals(user,Files.readAllBytes(config));
        }
        System.out.println("PASS archive resources, interruption, short file, input failure, CRC, retry, custom settings, symlink");
    }
}

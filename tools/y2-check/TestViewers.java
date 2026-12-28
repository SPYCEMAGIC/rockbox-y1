/* Y2 viewer installation and resource validation, modified 2026-12-28. */
package org.rockbox;
import java.nio.file.*;
import java.io.*;
import java.util.zip.*;
import java.util.*;
class TestViewers {
    public static void main(String[] args) throws Exception {
        File base = new File(args[0]);
        File dir = new File(base, "app_rockbox/rockbox/rocks/viewers");
        File zip = new File(base, "resources.zip");
        for (int variant=0; variant<3; variant++) {
            try (ZipOutputStream z = new ZipOutputStream(new FileOutputStream(zip))) {
                for (String n : new String[]{"pitch_screen.rock","db_folder_select.rock","credits.rock","../escape.rock","unknown.txt"}) {
                    if (variant==2 && n.startsWith("db_")) continue;
                    z.putNextEntry(new ZipEntry(".rockbox/rocks/viewers/"+n));
                    z.write(new byte[]{(byte)variant,1,2,3});
                    z.closeEntry();
                }
            }
            File pitch = new File(dir,"pitch_screen.rock");
            if (variant==2) {
                try { Y2ViewerInstaller.sync(zip,dir); throw new AssertionError(); }
                catch (IOException expected) {}
                assert Files.readAllBytes(pitch.toPath())[0]==1;
                continue;
            }
            Y2ViewerInstaller.sync(zip,dir);
            assert dir.list().length==3;
            assert !new File(dir.getParentFile(),"escape.rock").exists();
            assert Files.readAllBytes(pitch.toPath())[0]==variant;
            assert pitch.setLastModified(1234567800000L);
            Y2ViewerInstaller.sync(zip,dir);
            assert pitch.lastModified()==1234567800000L;
            Files.write(pitch.toPath(),new byte[]{9,1,2,3});
            Y2ViewerInstaller.sync(zip,dir);
            assert Files.readAllBytes(pitch.toPath())[0]==variant;
        }
        System.out.println("PASS first boot, same-size upgrade, no rewrite, corruption repair, missing required file, unsafe name");
    }
}

# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the service's required assets against two trusted private APKs."""
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
java = root / 'android/src/org/rockbox'
service = (java/'RockboxService.java').read_text()
start = service.index('private static final String Y2_RESOURCE_VERSION')
end = service.index('};', service.index('Y2_REQUIRED_RESOURCE_FILES',start))+2
test = '''
package org.rockbox;
import java.io.*;
import java.nio.file.*;
import java.util.*;
public class Upgrade {
''' + service[start:end] + '''
    public static void main(String[] args) throws Exception {
        File old = new File("old.zip"), current = new File("current.zip");
        Path dir = Files.createDirectory(Paths.get("root"));
        File root = dir.toFile();
        String[] required = Y2_REQUIRED_RESOURCE_FILES;
        Y2Resources.Progress progress = new Y2Resources.Progress() {
            public void update(int n,int total) {}
        };
        Y2Resources.install(old,root,"y2-player-151",required,progress);
        Path config = dir.resolve("config.cfg");
        byte[] user = "database scan paths: /Music:/Books\\n".getBytes("UTF-8");
        Files.write(config,user);
        Path picker = dir.resolve("rocks/viewers/db_folder_select.rock");
        byte[] previous = Files.readAllBytes(picker);
        System.out.println("old tree passes new readiness: "+Y2Resources.ready(current,root,required));
        assert !Y2Resources.ready(current,root,required);
        Y2Resources.install(current,root,Y2_RESOURCE_VERSION,required,progress);
        assert Y2Resources.ready(current,root,required);
        assert Arrays.equals(user,Files.readAllBytes(config));
        assert !Arrays.equals(previous,Files.readAllBytes(picker));
        for (String name : new String[]{"db_folder_select","pitch_screen"}) {
            Path plugin = dir.resolve("rocks/viewers/"+name+".rock");
            byte[] bytes = Files.readAllBytes(plugin);
            bytes[bytes.length-1] ^= 1;
            Files.write(plugin,bytes);
            if (Y2Resources.ready(current,root,required))
                throw new AssertionError("Stale plugin accepted: "+name);
            Y2Resources.install(current,root,Y2_RESOURCE_VERSION,required,progress);
            assert Y2Resources.ready(current,root,required);
            assert Arrays.equals(user,Files.readAllBytes(config));
        }
        assert !Y2_RESOURCE_VERSION.equals("y2-player-151");
        System.out.println("PASS upgraded picker, CRC repair of both viewers and user config retention");
    }
}
'''
if len(sys.argv)!=3:
    raise SystemExit("Pass baseline and updated unsigned APK paths")
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    for apk,name in zip(sys.argv[1:],('old.zip','current.zip')):
        with ZipFile(apk) as z:
            (work/name).write_bytes(z.read('lib/armeabi/libmisc.so'))
    (work/'Upgrade.java').write_text(test)
    subprocess.run(['javac','--release','7','-proc:none','-d',tmp,
                    str(java/'Y2Resources.java'),'Upgrade.java'],cwd=tmp,check=True)
    subprocess.run(['java','-ea','org.rockbox.Upgrade'],cwd=tmp,check=True)
